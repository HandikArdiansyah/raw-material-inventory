from flask import Blueprint, abort, flash, redirect, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.forms.transaction import IssueForm
from app.menu import ADM, MGR, WH
from app.models import Department, GoodsIssue, GoodsIssueDetail
from app.services.inventory_service import InventoryError, cancel_issue, confirm_issue
from app.services.log_service import log_activity
from app.services.numbering_service import create_document
from app.utils.decorators import roles_required
from app.utils.timeutil import fmt_dt
from ._crud import paginate, render_list
from ._transactions import (apply_common_filters, apply_lines, badge, lines_from_details, material_options,
                            parse_lines, render_detail, render_txn_form)

bp = Blueprint("outgoing", __name__, url_prefix="/outgoing")
VIEWERS = (ADM, WH, MGR)


def _perms(i):
    role, draft = current_user.role.role_name, i.status == "DRAFT"
    mine = i.created_by == current_user.id
    return {"view": role in VIEWERS, "edit": role == WH and draft and mine, "delete": role == WH and draft and mine,
            "confirm": role == WH and draft, "cancel": role == ADM and i.status == "CONFIRMED"}


def _get(id, need=None):
    i = db.get_or_404(GoodsIssue, id)
    p = _perms(i)
    if not p["view"] or (need and not p[need]):
        abort(403)
    return i, p


@bp.route("/")
@roles_required(*VIEWERS)
def index():
    stmt = db.select(GoodsIssue).options(joinedload(GoodsIssue.department), selectinload(GoodsIssue.details))
    stmt, filters = apply_common_filters(stmt.order_by(GoodsIssue.issue_date.desc(), GoodsIssue.id.desc()),
                                         GoodsIssue.issue_number, GoodsIssue.issue_date, GoodsIssue.status)
    pag = paginate(stmt)
    rows = [{"id": i.id, "active": None, "confirm": "", "extra": [("Detail", url_for("outgoing.detail", id=i.id))],
             "cells": [i.issue_number, fmt_dt(i.issue_date), i.department.department_name, i.purpose or "-",
                       len(i.details), badge(i.status)]} for i in pag.items]
    return render_list("Barang Keluar", ["No. transaksi", "Tanggal", "Departemen", "Tujuan", "Item", "Status"],
                       rows, pag, filters=filters, can_edit=current_user.role.role_name == WH, new_endpoint="outgoing.new")


def _form(issue=None):
    form = IssueForm(obj=issue)
    cur = issue.department_id if issue else None
    depts = Department.query.filter((Department.is_active.is_(True)) | (Department.id == cur)).order_by(Department.department_name)
    valid_depts = {d.id for d in depts}
    form.department_id.choices = [(0, "— pilih departemen —")] + [(d.id, d.department_name) for d in depts]
    options = material_options({d.material_id for d in issue.details} if issue else set())
    allowed = {o["id"] for o in options}
    lines, errors = (lines_from_details(issue.details) if issue else []), []
    if request.method == "POST":
        ok = form.validate()
        lines, errors = parse_lines(request.form, allowed)
        if form.department_id.data not in valid_depts:
            form.department_id.errors.append("Departemen wajib dipilih (departemen aktif).")
            ok = False
        if ok and not errors:
            return _save(issue, form, lines)
    return render_txn_form("Ubah Barang Keluar" if issue else "Tambah Barang Keluar", form,
                           ["issue_date", "department_id", "purpose", "notes"], lines, errors, options,
                           url_for("outgoing.index"), show_stock=True)


def _save(issue, form, lines):
    data = dict(issue_date=form.issue_date.data, department_id=form.department_id.data,
                purpose=form.purpose.data or None, notes=form.notes.data or None)
    if issue is None:
        uid = current_user.id

        def build(number):
            i = GoodsIssue(issue_number=number, status="DRAFT", created_by=uid, **data)
            for l in lines:
                i.details.append(GoodsIssueDetail(material_id=l["material_id"], batch_number=l["batch_number"] or None,
                                                  quantity=l["value"]))
            return i
        issue = create_document("GI", GoodsIssue.issue_number, "goods_issue", build, uid)
    else:
        for k, v in data.items():
            setattr(issue, k, v)
        apply_lines(issue, GoodsIssueDetail, lines)
        log_activity("UPDATE", "goods_issue", issue.id, f"Ubah draft {issue.issue_number}")
        db.session.commit()
    iid, number = issue.id, issue.issue_number
    if request.form.get("action") == "confirm":
        try:
            confirm_issue(iid, current_user.id)
            flash(f"{number} dikonfirmasi. Stok diperbarui.", "success")
        except InventoryError as e:
            flash(f"Draft {number} tersimpan, tetapi konfirmasi ditolak: {e}", "danger")
    else:
        flash(f"Draft {number} tersimpan.", "success")
    return redirect(url_for("outgoing.detail", id=iid))


@bp.route("/new", methods=["GET", "POST"])
@roles_required(WH)
def new():
    return _form()


@bp.route("/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit(id):
    i, _ = _get(id, "edit")
    return _form(i)


@bp.route("/<int:id>")
@login_required
def detail(id):
    i, p = _get(id)
    header = [("Tanggal pengeluaran", fmt_dt(i.issue_date)), ("Departemen", i.department.department_name),
              ("Tujuan penggunaan", i.purpose or "-"), ("Catatan", i.notes or "-")]
    audit = [("Dicatat", f"{i.creator.full_name}, {fmt_dt(i.created_at)}")]
    if i.confirmed_at:
        audit.append(("Dikonfirmasi", fmt_dt(i.confirmed_at)))
    if i.cancelled_at:
        audit.append(("Dibatalkan", f"{fmt_dt(i.cancelled_at)} — alasan: {i.cancel_reason}"))
    lines = [(f"{d.material.material_code} — {d.material.material_name}", d.batch_number or "-",
              f"{d.quantity:,.2f}", d.material.unit.unit_symbol) for d in i.details]
    return render_detail(title=f"Barang Keluar {i.issue_number}", status=i.status, header=header, audit=audit,
                         lines=lines, perms=p, back=url_for("outgoing.index"), kind="outgoing", id=i.id)


@bp.route("/<int:id>/confirm", methods=["POST"])
@login_required
def confirm(id):
    i, _ = _get(id, "confirm")
    try:
        confirm_issue(i.id, current_user.id)
        flash("Transaksi dikonfirmasi. Stok diperbarui.", "success")
    except InventoryError as e:
        flash(str(e), "danger")
    return redirect(url_for("outgoing.detail", id=id))


@bp.route("/<int:id>/cancel", methods=["POST"])
@login_required
def cancel(id):
    i, _ = _get(id, "cancel")
    try:
        cancel_issue(i.id, current_user.id, request.form.get("reason"))
        flash("Transaksi dibatalkan. Stok dikembalikan.", "success")
    except InventoryError as e:
        flash(str(e), "danger")
    return redirect(url_for("outgoing.detail", id=id))


@bp.route("/<int:id>/delete", methods=["POST"])
@login_required
def delete(id):
    i, _ = _get(id, "delete")
    log_activity("DELETE", "goods_issue", i.id, f"Hapus draft {i.issue_number}")
    db.session.delete(i)
    db.session.commit()
    flash("Draft dihapus.", "success")
    return redirect(url_for("outgoing.index"))
