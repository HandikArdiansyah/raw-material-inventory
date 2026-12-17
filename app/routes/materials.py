from flask import Blueprint, flash, redirect, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.forms.master import MaterialForm
from app.menu import ADM
from app.models import Category, Material, Unit
from app.services.inventory_service import current_stock, material_has_transactions, stock_levels
from app.utils.decorators import roles_required
from app.utils.format import fmt_qty
from ._crud import paginate, render_form, render_list, row, save_new, save_update, toggle_active

bp = Blueprint("materials", __name__, url_prefix="/materials")


def _set_choices(form, material=None, unit_locked=False):
    """Hanya kategori/satuan aktif yang bisa dipilih (ditambah nilai milik material itu sendiri)."""
    cat_id = material.category_id if material else None
    unit_id = material.unit_id if material else None
    cats = Category.query.filter(or_(Category.is_active.is_(True), Category.id == cat_id)).order_by(Category.category_name)
    unit_q = Unit.query.filter(Unit.id == unit_id) if unit_locked else \
        Unit.query.filter(or_(Unit.is_active.is_(True), Unit.id == unit_id))
    form.category_id.choices = [(c.id, c.category_name) for c in cats]
    form.unit_id.choices = [(u.id, f"{u.unit_name} ({u.unit_symbol})") for u in unit_q.order_by(Unit.unit_name)]


@bp.route("/")
@login_required
def index():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", type=int)
    status = request.args.get("status", "")
    stmt = db.select(Material).options(joinedload(Material.category), joinedload(Material.unit)).order_by(Material.material_code)
    if q:
        stmt = stmt.where(or_(Material.material_code.ilike(f"%{q}%"), Material.material_name.ilike(f"%{q}%")))
    if cat:
        stmt = stmt.where(Material.category_id == cat)
    if status in ("active", "inactive"):
        stmt = stmt.where(Material.is_active.is_(status == "active"))
    pag = paginate(stmt)
    stocks = stock_levels([m.id for m in pag.items])
    rows = []
    for m in pag.items:
        stock = stocks.get(m.id, 0)
        label = f"material {m.material_code}"
        confirm = None
        if m.is_active and stock > 0:
            confirm = (f"Nonaktifkan {label}? Stok masih {fmt_qty(stock)} {m.unit.unit_symbol}. "
                       "Material nonaktif tidak bisa dipilih pada transaksi baru.")
        rows.append(row(m, [m.material_code, m.material_name, m.category.category_name, m.unit.unit_symbol,
                            fmt_qty(m.minimum_stock), fmt_qty(stock)], label, **({"confirm": confirm} if confirm else {})))
    filters = [
        {"name": "q", "type": "text", "label": "Cari kode / nama", "value": q},
        {"name": "category", "type": "select", "label": "Semua kategori", "value": cat,
         "options": [(c.id, c.category_name) for c in Category.query.order_by(Category.category_name)]},
        {"name": "status", "type": "select", "label": "Semua status", "value": status,
         "options": [("active", "Aktif"), ("inactive", "Nonaktif")]},
    ]
    return render_list("Material", ["Kode", "Nama material", "Kategori", "Satuan", "Stok min.", "Stok saat ini"],
                       rows, pag, filters=filters, show_status=True, can_edit=current_user.role.role_name == ADM,
                       new_endpoint="materials.new", edit_endpoint="materials.edit", toggle_endpoint="materials.toggle")


@bp.route("/new", methods=["GET", "POST"])
@roles_required(ADM)
def new():
    form = MaterialForm()
    _set_choices(form)
    if form.validate_on_submit():
        m = Material()
        form.populate_obj(m)
        save_new(m, "material", f"Tambah material {m.material_code}")
        flash("Material berhasil ditambahkan.", "success")
        return redirect(url_for("materials.index"))
    return render_form("Tambah Material", form, url_for("materials.index"))


@bp.route("/<int:id>/edit", methods=["GET", "POST"])
@roles_required(ADM)
def edit(id):
    m = db.get_or_404(Material, id)
    used = material_has_transactions(m.id)
    form = MaterialForm(obj=m, obj_id=id)
    _set_choices(form, m, unit_locked=used)
    if form.validate_on_submit():
        if used and (form.material_code.data != m.material_code or form.unit_id.data != m.unit_id):
            flash("Kode dan satuan tidak dapat diubah karena material sudah memiliki transaksi.", "danger")
        else:
            form.populate_obj(m)
            save_update(m, "material", f"Ubah material {m.material_code}")
            flash("Material berhasil diperbarui.", "success")
            return redirect(url_for("materials.index"))
    return render_form(f"Ubah Material {m.material_code}", form, url_for("materials.index"),
                       readonly=("material_code",) if used else ())


@bp.route("/<int:id>/toggle", methods=["POST"])
@roles_required(ADM)
def toggle(id):
    m = db.get_or_404(Material, id)
    stock = current_stock(m.id)
    was_active = m.is_active
    toggle_active(m, "material", f"material {m.material_code}")
    if was_active and stock > 0:
        flash(f"Peringatan: material {m.material_code} masih memiliki stok {fmt_qty(stock)} {m.unit.unit_symbol}.", "warning")
    return redirect(url_for("materials.index"))
