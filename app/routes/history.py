from flask import Blueprint, request, url_for
from flask_login import current_user, login_required

from app.models import Material
from app.services.history_service import KIND_LABELS, visible_union
from app.utils.timeutil import fmt_dt
from ._crud import paginate_rows, render_list
from ._transactions import STATUS_OPTIONS, badge, date_filters
from datetime import datetime, time

bp = Blueprint("history", __name__, url_prefix="/history")


@bp.route("/")
@login_required
def index():
    role = current_user.role.role_name
    q = request.args.get("q", "").strip()
    kind = request.args.get("kind", "")
    status = request.args.get("status", "")
    material = request.args.get("material", type=int)
    sub = visible_union(role, material)
    stmt = sub.select().order_by(sub.c.date.desc(), sub.c.id.desc())
    if q:
        stmt = stmt.where(sub.c.number.ilike(f"%{q}%"))
    if kind in KIND_LABELS:
        stmt = stmt.where(sub.c.kind == kind)
    if status in ("DRAFT", "CONFIRMED", "CANCELLED"):
        stmt = stmt.where(sub.c.status == status)
    d_from, d_to = date_filters()
    if d_from:
        stmt = stmt.where(sub.c.date >= datetime.combine(d_from, time.min))
    if d_to:
        stmt = stmt.where(sub.c.date <= datetime.combine(d_to, time.max))
    pag = paginate_rows(stmt)
    rows = [{"id": r.id, "active": None, "confirm": "",
             "extra": [("Detail", url_for("incoming.detail" if r.doc == "RECEIPT" else "outgoing.detail", id=r.id))],
             "cells": [r.number, fmt_dt(r.date), KIND_LABELS[r.kind], r.party or "-", badge(r.status), r.creator]}
            for r in pag.items]
    kinds = [(k, v) for k, v in KIND_LABELS.items() if not (role in ("Warehouse Staff", "Procurement Staff") and k == "OPENING")
             and not (role == "Procurement Staff" and k == "ISSUE")]
    filters = [
        {"name": "q", "type": "text", "label": "Cari no. transaksi", "value": q},
        {"name": "kind", "type": "select", "label": "Semua jenis", "value": kind, "options": kinds},
        {"name": "material", "type": "select", "label": "Semua material", "value": material,
         "options": [(m.id, f"{m.material_code} — {m.material_name}") for m in Material.query.order_by(Material.material_code)]},
        {"name": "status", "type": "select", "label": "Semua status", "value": status, "options": STATUS_OPTIONS},
        {"name": "date_from", "type": "date", "label": "Dari tanggal", "value": request.args.get("date_from", "")},
        {"name": "date_to", "type": "date", "label": "Sampai tanggal", "value": request.args.get("date_to", "")}]
    return render_list("Riwayat Transaksi", ["No. transaksi", "Tanggal", "Jenis", "Supplier / Departemen", "Status",
                                              "Pencatat"], rows, pag, filters=filters)
