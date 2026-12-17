from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.forms.transaction import ReceiptForm
from app.menu import ADM, MGR, PRC, WH
from app.models import GoodsReceipt, GoodsReceiptDetail, Supplier
from app.services.inventory_service import InventoryError, cancel_receipt, confirm_receipt
from app.services.log_service import log_activity
from app.services.numbering_service import create_document
from app.utils.decorators import roles_required
from app.utils.timeutil import fmt_dt
from ._crud import paginate, render_list
from ._transactions import (apply_common_filters, apply_lines, badge, lines_from_details, material_options,
                            parse_lines, render_detail, render_txn_form)

bp = Blueprint("incoming", __name__, url_prefix="/incoming")
HEADER_FIELDS = ("receipt_date", "supplier_id", "reference_number", "notes")


def _role():
    return current_user.role.role_name


def _perms(r):
    """Hak akses per dokumen sesuai matriks 2.5."""
    role, draft, confirmed = _role(), r.status == "DRAFT", r.status == "CONFIRMED"
    mine = r.created_by == current_user.id
    if r.receipt_type == "PURCHASE":
        view = role in (ADM, WH, MGR) or (role == PRC and not draft)
        operate = role == WH and draft
    else:  # OPENING
        view = role in (ADM, MGR)
        operate = role == ADM and draft
    return {"view": view, "edit": operate and mine, "delete": operate and mine, "confirm": operate,
            "cancel": role == ADM and confirmed}


def _get(id, need=None):
    r = db.get_or_404(GoodsReceipt, id)
    p = _perms(r)
    if not p["view"] or (need and not p[need]):
        abort(403)
    return r, p


def _supplier_choices(form, current_id=None):
    sups = Supplier.query.filter((Supplier.is_active.is_(True)) | (Supplier.id == current_id)).order_by(Supplier.supplier_name)
    form.supplier_id.choices = [(0, "— pilih supplier —")] + [(s.id, f"{s.supplier_code} — {s.supplier_name}") for s in sups]
    return {s.id for s in sups}


@bp.route("/")
@login_required
def index():
    role = _role()
    stmt = db.select(GoodsReceipt).options(joinedload(GoodsReceipt.supplier), selectinload(GoodsReceipt.details))
    if role in (WH, PRC):
        stmt = stmt.where(GoodsReceipt.receipt_type == "PURCHASE")
    if role == PRC:
        stmt = stmt.where(GoodsReceipt.status != "DRAFT")
    stmt, filters = apply_common_filters(stmt.order_by(GoodsReceipt.receipt_date.desc(), GoodsReceipt.id.desc()),
                                         GoodsReceipt.receipt_number, GoodsReceipt.receipt_date, GoodsReceipt.status)
    pag = paginate(stmt)
    rows = [{"id": r.id, "active": None, "confirm": "", "extra": [("Detail", url_for("incoming.detail", id=r.id))],
             "cells": [r.receipt_number, fmt_dt(r.receipt_date), r.receipt_type, r.supplier.supplier_name if r.supplier else "-",
                       r.reference_number or "-", len(r.details), badge(r.status)]} for r in pag.items]
    return render_list("Barang Masuk", ["No. transaksi", "Tanggal", "Tipe", "Supplier", "Dokumen ref.", "Item", "Status"],
                       rows, pag, filters=filters, can_edit=role in (ADM, WH), new_endpoint="incoming.new")


def _form(receipt=None):
    rtype = receipt.receipt_type if receipt else ("OPENING" if _role() == ADM else "PURCHASE")
    form = ReceiptForm(obj=receipt)
    valid_suppliers = _supplier_choices(form, receipt.supplier_id if receipt else None)
    existing = {d.material_id for d in receipt.details} if receipt else set()
    options = material_options(existing)
    allowed = {o["id"] for o in options}
    lines, errors = (lines_from_details(receipt.details) if receipt else []), []
    if request.method == "POST":
        ok = form.validate()
        lines, errors = parse_lines(request.form, allowed)
        if rtype == "PURCHASE" and form.supplier_id.data not in valid_suppliers:
            form.supplier_id.errors.append("Supplier wajib dipilih (supplier aktif).")
            ok = False
        if ok and not errors:
            return _save(receipt, rtype, form, lines)
    names = [n for n in HEADER_FIELDS if n != "supplier_id" or rtype == "PURCHASE"]
    title = ("Ubah" if receipt else "Tambah") + (" Stok Awal (OPENING)" if rtype == "OPENING" else " Barang Masuk")
    return render_txn_form(title, form, names, lines, errors, options, url_for("incoming.index"), show_stock=False)


def _save(receipt, rtype, form, lines):
    data = dict(receipt_date=form.receipt_date.data, reference_number=form.reference_number.data or None,
                notes=form.notes.data or None, supplier_id=form.supplier_id.data if rtype == "PURCHASE" else None)
    if receipt is None:
        uid = current_user.id

        def build(number):
            r = GoodsReceipt(receipt_number=number, receipt_type=rtype, status="DRAFT", created_by=uid, **data)
            apply_detail_objects(r, lines)
            return r
        receipt = create_document("GR", GoodsReceipt.receipt_number, "goods_receipt", build, uid)
    else:
        for k, v in data.items():
            setattr(receipt, k, v)
        apply_lines(receipt, GoodsReceiptDetail, lines)
        log_activity("UPDATE", "goods_receipt", receipt.id, f"Ubah draft {receipt.receipt_number}")
        db.session.commit()
    rid, number = receipt.id, receipt.receipt_number
    if request.form.get("action") == "confirm":
        try:
            confirm_receipt(rid, current_user.id)
            flash(f"{number} dikonfirmasi. Stok diperbarui.", "success")
        except InventoryError as e:
            flash(f"Draft {number} tersimpan, tetapi konfirmasi gagal: {e}", "danger")
    else:
        flash(f"Draft {number} tersimpan.", "success")
    return redirect(url_for("incoming.detail", id=rid))


def apply_detail_objects(doc, lines):
    for l in lines:
        doc.details.append(GoodsReceiptDetail(material_id=l["material_id"], batch_number=l["batch_number"] or None,
                                              quantity=l["value"]))


@bp.route("/new", methods=["GET", "POST"])
@roles_required(ADM, WH)
def new():
    return _form()


@bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit(id):
    r, _ = _get(id, "edit")
    return _form(r)


@bp.route("/<int:id>")
@login_required
def detail(id):
    r, p = _get(id)
    header = [("Tipe", r.receipt_type), ("Tanggal penerimaan", fmt_dt(r.receipt_date)),
              ("Supplier", r.supplier.supplier_name if r.supplier else "-"),
              ("Dokumen referensi", r.reference_number or "-"), ("Catatan", r.notes or "-")]
    audit = [("Dicatat", f"{r.creator.full_name}, {fmt_dt(r.created_at)}")]
    if r.confirmed_at:
        audit.append(("Dikonfirmasi", fmt_dt(r.confirmed_at)))
    if r.cancelled_at:
        audit.append(("Dibatalkan", f"{fmt_dt(r.cancelled_at)} — alasan: {r.cancel_reason}"))
    lines = [(f"{d.material.material_code} — {d.material.material_name}", d.batch_number or "-",
              f"{d.quantity:,.2f}", d.material.unit.unit_symbol) for d in r.details]
    return render_detail(title=f"Barang Masuk {r.receipt_number}", status=r.status, header=header, audit=audit,
                         lines=lines, perms=p, back=url_for("incoming.index"), kind="incoming", id=r.id)


@bp.route("/<int:id>/confirm", methods=["POST"])
@login_required
def confirm(id):
    r, _ = _get(id, "confirm")
    try:
        confirm_receipt(r.id, current_user.id)
        flash("Transaksi dikonfirmasi. Stok diperbarui.", "success")
    except InventoryError as e:
        flash(str(e), "danger")
    return redirect(url_for("incoming.detail", id=id))


@bp.route("/<int:id>/cancel", methods=["POST"])
@login_required
def cancel(id):
    r, _ = _get(id, "cancel")
    try:
        cancel_receipt(r.id, current_user.id, request.form.get("reason"))
        flash("Transaksi dibatalkan. Movement pembalik telah dibuat.", "success")
    except InventoryError as e:
        flash(str(e), "danger")
    return redirect(url_for("incoming.detail", id=id))


@bp.route("/<int:id>/delete", methods=["POST"])
@login_required
def delete(id):
    r, _ = _get(id, "delete")
    log_activity("DELETE", "goods_receipt", r.id, f"Hapus draft {r.receipt_number}")
    db.session.delete(r)
    db.session.commit()
    flash("Draft dihapus.", "success")
    return redirect(url_for("incoming.index"))
