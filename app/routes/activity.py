from datetime import datetime, time

from flask import Blueprint, request
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.menu import ADM, MGR
from app.models import ActivityLog, User
from app.utils.decorators import roles_required
from app.utils.timeutil import fmt_dt
from ._crud import paginate, render_list
from ._transactions import date_filters

bp = Blueprint("activity", __name__, url_prefix="/activity")


@bp.route("/")
@roles_required(ADM, MGR)  # Manager hanya-baca
def index():
    q = request.args.get("q", "").strip()
    user = request.args.get("user", type=int)
    action = request.args.get("action", "")
    stmt = db.select(ActivityLog).options(joinedload(ActivityLog.user)).order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
    if q:
        stmt = stmt.where(ActivityLog.description.ilike(f"%{q}%"))
    if user:
        stmt = stmt.where(ActivityLog.user_id == user)
    if action:
        stmt = stmt.where(ActivityLog.action == action)
    d_from, d_to = date_filters()
    if d_from:
        stmt = stmt.where(ActivityLog.created_at >= datetime.combine(d_from, time.min))
    if d_to:
        stmt = stmt.where(ActivityLog.created_at <= datetime.combine(d_to, time.max))
    pag = paginate(stmt)
    rows = [{"id": a.id, "active": None, "confirm": "", "cells": [
        fmt_dt(a.created_at), a.user.full_name if a.user else "-", a.action, a.entity_type, a.description, a.ip_address or "-"]}
        for a in pag.items]
    actions = [a for (a,) in db.session.query(ActivityLog.action).distinct().order_by(ActivityLog.action)]
    filters = [
        {"name": "q", "type": "text", "label": "Cari deskripsi", "value": q},
        {"name": "user", "type": "select", "label": "Semua pengguna", "value": user,
         "options": [(u.id, u.full_name) for u in User.query.order_by(User.full_name)]},
        {"name": "action", "type": "select", "label": "Semua aksi", "value": action, "options": [(a, a) for a in actions]},
        {"name": "date_from", "type": "date", "label": "Dari tanggal", "value": request.args.get("date_from", "")},
        {"name": "date_to", "type": "date", "label": "Sampai tanggal", "value": request.args.get("date_to", "")}]
    return render_list("Activity Log", ["Waktu", "Pengguna", "Aksi", "Entitas", "Deskripsi", "IP"], rows, pag, filters=filters)
