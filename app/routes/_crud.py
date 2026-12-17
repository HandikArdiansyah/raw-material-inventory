from flask import current_app, flash, render_template, request
from flask_login import current_user
from flask_sqlalchemy.pagination import Pagination
from markupsafe import Markup

from app.extensions import db
from app.services.log_service import log_activity


def paginate(stmt):
    return db.paginate(stmt, page=request.args.get("page", 1, type=int),
                       per_page=current_app.config["PAGE_SIZE"], error_out=False)


def render_list(title, headers, rows, pagination, **ctx):
    return render_template("crud/list.html", title=title, headers=headers, rows=rows, pagination=pagination, **ctx)


def render_form(title, form, back, readonly=(), extra_link=None):
    return render_template("crud/form.html", title=title, form=form, back=back,
                           readonly=readonly, extra_link=extra_link)


def save_new(obj, entity_type, description):
    db.session.add(obj)
    db.session.flush()
    log_activity("CREATE", entity_type, obj.id, description)
    db.session.commit()


def save_update(obj, entity_type, description):
    log_activity("UPDATE", entity_type, obj.id, description)
    db.session.commit()


def toggle_active(obj, entity_type, label):
    obj.is_active = not obj.is_active
    log_activity("ACTIVATE" if obj.is_active else "DEACTIVATE", entity_type, obj.id,
                 f"{'Aktifkan' if obj.is_active else 'Nonaktifkan'} {label}")
    db.session.commit()
    flash(f"{label} berhasil {'diaktifkan' if obj.is_active else 'dinonaktifkan'}.", "success")


def row(obj, cells, label, **extra):
    """Baris tabel generik; confirm = teks dialog untuk tombol aktif/nonaktif."""
    verb = "Nonaktifkan" if obj.is_active else "Aktifkan"
    return {"id": obj.id, "cells": cells, "active": obj.is_active,
            "confirm": extra.pop("confirm", f"{verb} {label}?"), **extra}


class RowPagination(Pagination):
    """Pagination untuk select multi-kolom / union (db.paginate hanya mengembalikan kolom pertama)."""
    def _query_items(self):
        stmt = self._query_args["stmt"]
        return db.session.execute(stmt.limit(self.per_page).offset((self.page - 1) * self.per_page)).all()

    def _query_count(self):
        stmt = self._query_args["stmt"].order_by(None).subquery()
        return db.session.execute(db.select(db.func.count()).select_from(stmt)).scalar()


class ListPagination(Pagination):
    def _query_items(self):
        return self._query_args["items"][(self.page - 1) * self.per_page: self.page * self.per_page]

    def _query_count(self):
        return len(self._query_args["items"])


def _page_args():
    return dict(page=request.args.get("page", 1, type=int), per_page=current_app.config["PAGE_SIZE"],
                max_per_page=None, error_out=False)


def paginate_rows(stmt):
    return RowPagination(stmt=stmt, **_page_args())


def paginate_list(items):
    return ListPagination(items=items, **_page_args())


STOCK_BADGE = {"Normal": "success", "Low Stock": "warning", "Out of Stock": "danger"}


def stock_badge(status):
    return Markup(f'<span class="badge text-bg-{STOCK_BADGE[status]}">{status}</span>')
