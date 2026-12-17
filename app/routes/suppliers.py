from flask import Blueprint, flash, redirect, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.forms.master import SupplierForm
from app.menu import ADM, PRC
from app.models import GoodsReceipt, Supplier
from app.utils.decorators import roles_required
from ._crud import paginate, render_form, render_list, row, save_new, save_update, toggle_active

bp = Blueprint("suppliers", __name__, url_prefix="/suppliers")
EDITORS = (ADM, PRC)


@bp.route("/")
@login_required
def index():
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    stmt = db.select(Supplier).order_by(Supplier.supplier_code)
    if q:
        stmt = stmt.where(or_(Supplier.supplier_code.ilike(f"%{q}%"), Supplier.supplier_name.ilike(f"%{q}%")))
    if status in ("active", "inactive"):
        stmt = stmt.where(Supplier.is_active.is_(status == "active"))
    pag = paginate(stmt)
    rows = [row(s, [s.supplier_code, s.supplier_name, s.phone or "-", s.email or "-"], f"supplier {s.supplier_code}",
                extra=[("Riwayat", url_for("suppliers.receipts", id=s.id))]) for s in pag.items]
    filters = [{"name": "q", "type": "text", "label": "Cari kode / nama", "value": q},
               {"name": "status", "type": "select", "label": "Semua status", "value": status,
                "options": [("active", "Aktif"), ("inactive", "Nonaktif")]}]
    return render_list("Supplier", ["Kode", "Nama supplier", "Telepon", "Email"], rows, pag, filters=filters,
                       show_status=True, can_edit=current_user.role.role_name in EDITORS,
                       new_endpoint="suppliers.new", edit_endpoint="suppliers.edit", toggle_endpoint="suppliers.toggle")


@bp.route("/new", methods=["GET", "POST"])
@roles_required(*EDITORS)
def new():
    form = SupplierForm()
    if form.validate_on_submit():
        s = Supplier()
        form.populate_obj(s)
        save_new(s, "supplier", f"Tambah supplier {s.supplier_code}")
        flash("Supplier berhasil ditambahkan.", "success")
        return redirect(url_for("suppliers.index"))
    return render_form("Tambah Supplier", form, url_for("suppliers.index"))


@bp.route("/<int:id>/edit", methods=["GET", "POST"])
@roles_required(*EDITORS)
def edit(id):
    s = db.get_or_404(Supplier, id)
    form = SupplierForm(obj=s, obj_id=id)
    if form.validate_on_submit():
        form.populate_obj(s)
        save_update(s, "supplier", f"Ubah supplier {s.supplier_code}")
        flash("Supplier berhasil diperbarui.", "success")
        return redirect(url_for("suppliers.index"))
    return render_form(f"Ubah Supplier {s.supplier_code}", form, url_for("suppliers.index"))


@bp.route("/<int:id>/toggle", methods=["POST"])
@roles_required(*EDITORS)
def toggle(id):
    s = db.get_or_404(Supplier, id)
    toggle_active(s, "supplier", f"supplier {s.supplier_code}")
    return redirect(url_for("suppliers.index"))


@bp.route("/<int:id>/receipts")
@login_required
def receipts(id):
    s = db.get_or_404(Supplier, id)
    pag = paginate(db.select(GoodsReceipt).where(GoodsReceipt.supplier_id == id).order_by(GoodsReceipt.receipt_date.desc()))
    rows = [{"id": r.id, "active": None, "confirm": "", "cells": [
        r.receipt_number, r.receipt_date.strftime("%d/%m/%Y"), r.receipt_type, r.reference_number or "-", r.status]}
        for r in pag.items]
    return render_list(f"Riwayat Penerimaan: {s.supplier_name}", ["No. transaksi", "Tanggal", "Tipe", "Dokumen referensi", "Status"],
                       rows, pag, back_url=url_for("suppliers.index"))
