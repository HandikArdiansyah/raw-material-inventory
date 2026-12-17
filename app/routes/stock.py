from datetime import datetime, time
from decimal import Decimal

from flask import Blueprint, request, url_for
from flask_login import current_user, login_required
from markupsafe import Markup
from sqlalchemy import and_, case, func
from sqlalchemy.orm import contains_eager

from app.extensions import db
from app.menu import ADM, MGR, PRC, WH
from app.models import Category, GoodsIssue, GoodsReceipt, Material, StockMovement, Unit, User
from app.services.inventory_service import stock_status
from app.utils.format import fmt_qty
from app.utils.timeutil import fmt_dt
from ._crud import paginate_list, paginate_rows, render_list, stock_badge
from ._transactions import date_filters

bp = Blueprint("stock", __name__, url_prefix="/stock")

REF_LABELS = {"GOODS_RECEIPT": "Barang masuk", "GOODS_ISSUE": "Barang keluar",
              "RECEIPT_CANCEL": "Pembatalan barang masuk", "ISSUE_CANCEL": "Pembatalan barang keluar"}
STATUS_FILTER = [("normal", "Normal"), ("low", "Low Stock"), ("out", "Out of Stock")]


@bp.route("/")
@login_required
def index():
    q = request.args.get("q", "").strip()
    cat = request.args.get("category", type=int)
    status = request.args.get("status", "")
    signed = case((StockMovement.movement_type == "IN", StockMovement.quantity), else_=-StockMovement.quantity)
    sq = (db.select(StockMovement.material_id.label("mid"), func.sum(signed).label("total"))
          .group_by(StockMovement.material_id).subquery())
    stock = func.coalesce(sq.c.total, 0)
    stmt = (db.select(Material, stock.label("stock")).join(Category, Category.id == Material.category_id)
            .join(Unit, Unit.id == Material.unit_id).outerjoin(sq, sq.c.mid == Material.id)
            .options(contains_eager(Material.category), contains_eager(Material.unit))
            .order_by(Material.material_code))
    if q:
        stmt = stmt.where(Material.material_code.ilike(f"%{q}%") | Material.material_name.ilike(f"%{q}%"))
    if cat:
        stmt = stmt.where(Material.category_id == cat)
    if status == "out":
        stmt = stmt.where(stock <= 0)
    elif status == "low":
        stmt = stmt.where(and_(stock > 0, stock <= Material.minimum_stock))
    elif status == "normal":
        stmt = stmt.where(stock > Material.minimum_stock)
    pag = paginate_rows(stmt)
    rows = []
    for m, s in pag.items:
        s = Decimal(s)
        name = Markup("{} <span class='badge text-bg-light border'>Nonaktif</span>").format(m.material_name) \
            if not m.is_active else m.material_name
        rows.append({"id": m.id, "active": None, "confirm": "",
                     "extra": [("Kartu stok", url_for("stock.card", material_id=m.id))],
                     "cells": [m.material_code, name, m.category.category_name, m.unit.unit_symbol,
                               fmt_qty(m.minimum_stock), fmt_qty(s), stock_badge(stock_status(s, m.minimum_stock))]})
    filters = [{"name": "q", "type": "text", "label": "Cari kode / nama", "value": q},
               {"name": "category", "type": "select", "label": "Semua kategori", "value": cat,
                "options": [(c.id, c.category_name) for c in Category.query.order_by(Category.category_name)]},
               {"name": "status", "type": "select", "label": "Semua status", "value": status, "options": STATUS_FILTER}]
    return render_list("Monitoring Stok", ["Kode", "Nama material", "Kategori", "Satuan", "Stok min.", "Stok saat ini",
                                           "Status"], rows, pag, filters=filters)


def _doc_link(role, ref_type, doc):
    """Tautan ke dokumen sumber hanya jika role berhak melihatnya (sama dengan matriks 2.5)."""
    if doc is None:
        return None
    if ref_type in ("GOODS_RECEIPT", "RECEIPT_CANCEL"):
        ok = role in (ADM, MGR) or (role in (WH, PRC) and doc.receipt_type == "PURCHASE")
        return (doc.receipt_number, url_for("incoming.detail", id=doc.id) if ok else None)
    return (doc.issue_number, url_for("outgoing.detail", id=doc.id) if role in (ADM, WH, MGR) else None)


@bp.route("/<int:material_id>")
@login_required
def card(material_id):
    m = db.get_or_404(Material, material_id)
    role = current_user.role.role_name
    moves = (db.session.execute(db.select(StockMovement, User.full_name).join(User, User.id == StockMovement.created_by)
                                .where(StockMovement.material_id == m.id)
                                .order_by(StockMovement.movement_date, StockMovement.id)).all())
    rcpt_ids = {mv.reference_id for mv, _ in moves if mv.reference_type in ("GOODS_RECEIPT", "RECEIPT_CANCEL")}
    issue_ids = {mv.reference_id for mv, _ in moves if mv.reference_type in ("GOODS_ISSUE", "ISSUE_CANCEL")}
    rcpts = {r.id: r for r in GoodsReceipt.query.filter(GoodsReceipt.id.in_(rcpt_ids))} if rcpt_ids else {}
    issues = {i.id: i for i in GoodsIssue.query.filter(GoodsIssue.id.in_(issue_ids))} if issue_ids else {}

    balance, entries = Decimal(0), []
    for mv, who in moves:
        balance += mv.quantity if mv.movement_type == "IN" else -mv.quantity
        doc = rcpts.get(mv.reference_id) if mv.reference_type.startswith(("GOODS_RECEIPT", "RECEIPT")) else issues.get(mv.reference_id)
        entries.append((mv, who, balance, _doc_link(role, mv.reference_type, doc)))
    d_from, d_to = date_filters()
    if d_from:
        entries = [e for e in entries if e[0].movement_date >= datetime.combine(d_from, time.min)]
    if d_to:
        entries = [e for e in entries if e[0].movement_date <= datetime.combine(d_to, time.max)]
    entries.reverse()  # terbaru di atas; saldo tetap dihitung dari awal
    pag = paginate_list(entries)
    rows = []
    for mv, who, bal, link in pag.items:
        ref = "-"
        if link:
            ref = Markup('<a href="{}">{}</a>').format(link[1], link[0]) if link[1] else link[0]
        sign = "+" if mv.movement_type == "IN" else "−"
        rows.append({"id": mv.id, "active": None, "confirm": "", "cells": [
            fmt_dt(mv.movement_date), Markup('<span class="badge text-bg-{}">{}</span>').format(
                "success" if mv.movement_type == "IN" else "danger", mv.movement_type),
            REF_LABELS[mv.reference_type], ref, mv.batch_number or "-", f"{sign}{fmt_qty(mv.quantity)}",
            fmt_qty(bal), who]})
    status = stock_status(balance, m.minimum_stock)
    summary = Markup("<strong>{} — {}</strong> · Kategori: {} · Stok saat ini: <strong>{} {}</strong> · Minimum: {} {} · {}").format(
        m.material_code, m.material_name, m.category.category_name, fmt_qty(balance), m.unit.unit_symbol,
        fmt_qty(m.minimum_stock), m.unit.unit_symbol, stock_badge(status))
    filters = [{"name": "date_from", "type": "date", "label": "Dari tanggal", "value": request.args.get("date_from", "")},
               {"name": "date_to", "type": "date", "label": "Sampai tanggal", "value": request.args.get("date_to", "")}]
    return render_list(f"Kartu Stok: {m.material_code}", ["Tanggal", "Tipe", "Jenis referensi", "No. referensi", "Batch",
                                                         "Jumlah", "Saldo", "Pencatat"],
                       rows, pag, summary=summary, filters=filters, back_url=url_for("stock.index"))
