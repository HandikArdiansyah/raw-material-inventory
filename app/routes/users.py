from flask import Blueprint, flash, redirect, request, url_for
from flask_login import current_user
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.forms.master import UserForm
from app.menu import ADM
from app.models import Role, User
from app.utils.decorators import roles_required
from ._crud import paginate, render_form, render_list, row, save_new, save_update, toggle_active

bp = Blueprint("users", __name__, url_prefix="/users")


def _set_roles(form):
    form.role_id.choices = [(r.id, r.role_name) for r in Role.query.order_by(Role.id)]


@bp.route("/")
@roles_required(ADM)
def index():
    q = request.args.get("q", "").strip()
    role = request.args.get("role", type=int)
    status = request.args.get("status", "")
    stmt = db.select(User).options(joinedload(User.role)).order_by(User.full_name)
    if q:
        stmt = stmt.where(or_(User.full_name.ilike(f"%{q}%"), User.username.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    if role:
        stmt = stmt.where(User.role_id == role)
    if status in ("active", "inactive"):
        stmt = stmt.where(User.is_active.is_(status == "active"))
    pag = paginate(stmt)
    rows = [row(u, [u.full_name, u.username, u.email, u.role.role_name], f"pengguna {u.username}",
                can_toggle=u.id != current_user.id) for u in pag.items]
    filters = [{"name": "q", "type": "text", "label": "Cari nama / username / email", "value": q},
               {"name": "role", "type": "select", "label": "Semua role", "value": role,
                "options": [(r.id, r.role_name) for r in Role.query.order_by(Role.id)]},
               {"name": "status", "type": "select", "label": "Semua status", "value": status,
                "options": [("active", "Aktif"), ("inactive", "Nonaktif")]}]
    return render_list("Pengguna", ["Nama", "Username", "Email", "Role"], rows, pag, filters=filters, show_status=True,
                       can_edit=True, new_endpoint="users.new", edit_endpoint="users.edit", toggle_endpoint="users.toggle")


@bp.route("/new", methods=["GET", "POST"])
@roles_required(ADM)
def new():
    form = UserForm()
    _set_roles(form)
    if form.validate_on_submit():
        u = User()
        password = form.password.data
        del form.password  # jangan salin teks password ke model
        form.populate_obj(u)
        u.set_password(password)
        save_new(u, "user", f"Tambah pengguna {u.username}")
        flash("Pengguna berhasil ditambahkan.", "success")
        return redirect(url_for("users.index"))
    return render_form("Tambah Pengguna", form, url_for("users.index"))


@bp.route("/<int:id>/edit", methods=["GET", "POST"])
@roles_required(ADM)
def edit(id):
    u = db.get_or_404(User, id)
    form = UserForm(obj=u, obj_id=id)
    _set_roles(form)
    if form.validate_on_submit():
        if u.id == current_user.id and form.role_id.data != u.role_id:
            flash("Anda tidak dapat mengubah role akun Anda sendiri.", "danger")
        else:
            new_password = form.password.data
            del form.password
            form.populate_obj(u)
            if new_password:
                u.set_password(new_password)
            save_update(u, "user", f"Ubah pengguna {u.username}")
            flash("Pengguna berhasil diperbarui.", "success")
            return redirect(url_for("users.index"))
    return render_form(f"Ubah Pengguna {u.username}", form, url_for("users.index"))


@bp.route("/<int:id>/toggle", methods=["POST"])
@roles_required(ADM)
def toggle(id):
    u = db.get_or_404(User, id)
    if u.id == current_user.id:
        flash("Anda tidak dapat menonaktifkan akun Anda sendiri.", "danger")
    else:
        toggle_active(u, "user", f"pengguna {u.username}")
    return redirect(url_for("users.index"))
