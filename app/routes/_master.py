from flask import Blueprint, flash, redirect, url_for
from flask_login import login_required

from app.extensions import db
from app.menu import ADM
from app.utils.decorators import roles_required
from ._crud import render_form, render_list, row, save_new, save_update, toggle_active


def make_master(name, model, form_cls, title, singular, label_attr, columns):
    """Blueprint CRUD sederhana (tanpa hapus; hanya aktif/nonaktif). columns = [(header, atribut)]."""
    bp = Blueprint(name, __name__, url_prefix=f"/{name}")
    first = columns[0][1]
    entity = "category" if name == "categories" else name[:-1]

    @bp.route("/")
    @login_required
    def index():
        from ._crud import paginate
        pag = paginate(db.select(model).order_by(getattr(model, first)))
        rows = [row(o, [getattr(o, a) or "-" for _, a in columns], f"{singular} {getattr(o, label_attr)}")
                for o in pag.items]
        return render_list(title, [h for h, _ in columns], rows, pag, show_status=True,
                           can_edit=_can_edit(), new_endpoint=f"{name}.new", edit_endpoint=f"{name}.edit",
                           toggle_endpoint=f"{name}.toggle")

    def _can_edit():
        from flask_login import current_user
        return current_user.role.role_name == ADM

    @bp.route("/new", methods=["GET", "POST"])
    @roles_required(ADM)
    def new():
        form = form_cls()
        if form.validate_on_submit():
            obj = model()
            form.populate_obj(obj)
            save_new(obj, entity,
                     f"Tambah {singular} {getattr(obj, label_attr)}")
            flash(f"{singular} berhasil ditambahkan.", "success")
            return redirect(url_for(f"{name}.index"))
        return render_form(f"Tambah {singular}", form, url_for(f"{name}.index"))

    @bp.route("/<int:id>/edit", methods=["GET", "POST"])
    @roles_required(ADM)
    def edit(id):
        obj = db.get_or_404(model, id)
        form = form_cls(obj=obj, obj_id=id)
        if form.validate_on_submit():
            form.populate_obj(obj)
            save_update(obj, entity,
                        f"Ubah {singular} {getattr(obj, label_attr)}")
            flash(f"{singular} berhasil diperbarui.", "success")
            return redirect(url_for(f"{name}.index"))
        return render_form(f"Ubah {singular}", form, url_for(f"{name}.index"))

    @bp.route("/<int:id>/toggle", methods=["POST"])
    @roles_required(ADM)
    def toggle(id):
        obj = db.get_or_404(model, id)
        toggle_active(obj, entity,
                      f"{singular} {getattr(obj, label_attr)}")
        return redirect(url_for(f"{name}.index"))

    return bp
