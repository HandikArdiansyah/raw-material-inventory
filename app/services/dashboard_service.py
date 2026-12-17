from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func

from app.extensions import db
from app.menu import ADM, MGR, WH
from app.models import GoodsIssue, GoodsIssueDetail, GoodsReceipt, GoodsReceiptDetail, Material, Unit
from app.services.history_service import visible_union
from app.services.inventory_service import stock_levels, stock_status
from app.utils.format import fmt_qty
from app.utils.timeutil import now_wib

# (dokumen, detail, kolom FK detail, kolom tanggal, filter tambahan). Penerimaan = PURCHASE (stok awal OPENING
# bukan arus masuk operasional). Dokumen CANCELLED/DRAFT tidak dihitung.
RECEIPT = (GoodsReceipt, GoodsReceiptDetail, GoodsReceiptDetail.receipt_id, GoodsReceipt.receipt_date,
           [GoodsReceipt.receipt_type == "PURCHASE"])
ISSUE = (GoodsIssue, GoodsIssueDetail, GoodsIssueDetail.issue_id, GoodsIssue.issue_date, [])


def _base(cfg, since):
    doc, _, _, date_col, extra = cfg
    return [doc.status == "CONFIRMED", date_col >= since, *extra]


def _period_totals(cfg, since):
    doc, det, fk, _, _ = cfg
    where = _base(cfg, since)
    count = db.session.execute(db.select(func.count()).select_from(doc).where(*where)).scalar()
    rows = db.session.execute(
        db.select(Unit.unit_symbol, func.sum(det.quantity)).select_from(det).join(doc, doc.id == fk)
        .join(Material, Material.id == det.material_id).join(Unit, Unit.id == Material.unit_id)
        .where(*where).group_by(Unit.unit_symbol)).all()
    return count, {u: Decimal(q) for u, q in rows}


def _daily(cfg, since):
    doc, det, fk, date_col, _ = cfg
    day = func.date(date_col)
    rows = db.session.execute(
        db.select(day, Unit.unit_symbol, func.sum(det.quantity)).select_from(det).join(doc, doc.id == fk)
        .join(Material, Material.id == det.material_id).join(Unit, Unit.id == Material.unit_id)
        .where(*_base(cfg, since)).group_by(day, Unit.unit_symbol)).all()
    out = defaultdict(dict)
    for d, unit, qty in rows:
        out[unit][str(d)[:10]] = float(qty)
    return out


def _qty_text(per_unit):
    return " · ".join(f"{fmt_qty(q)} {u}" for u, q in sorted(per_unit.items())) or "0"


def dashboard_data(role):
    show_out = role in (ADM, WH, MGR)
    now = now_wib()
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    chart_start = (now - timedelta(days=29)).replace(hour=0, minute=0, second=0, microsecond=0)

    mats = Material.query.filter_by(is_active=True).order_by(Material.material_code).all()
    levels = stock_levels([m.id for m in mats])
    per_unit, low, out, attention = defaultdict(Decimal), 0, 0, []
    for m in mats:
        s = levels.get(m.id, Decimal(0))
        per_unit[m.unit.unit_symbol] += s
        st = stock_status(s, m.minimum_stock)
        if st != "Normal":
            low, out = low + (st == "Low Stock"), out + (st == "Out of Stock")
            attention.append({"code": m.material_code, "name": m.material_name, "stock": fmt_qty(s),
                              "min": fmt_qty(m.minimum_stock), "unit": m.unit.unit_symbol, "status": st})
    attention.sort(key=lambda a: (a["status"] != "Out of Stock", a["code"]))

    in_count, in_qty = _period_totals(RECEIPT, month_start)
    out_count, out_qty = _period_totals(ISSUE, month_start) if show_out else (0, {})

    days = [(chart_start + timedelta(days=i)).date() for i in range(30)]
    daily_in = _daily(RECEIPT, chart_start)
    daily_out = _daily(ISSUE, chart_start) if show_out else {}
    units = sorted(set(daily_in) | set(daily_out),
                   key=lambda u: -(sum(daily_in.get(u, {}).values()) + sum(daily_out.get(u, {}).values())))
    chart = {"labels": [d.strftime("%d/%m") for d in days], "show_out": show_out, "units": {
        u: {"in": [daily_in.get(u, {}).get(d.isoformat(), 0) for d in days],
            "out": [daily_out.get(u, {}).get(d.isoformat(), 0) for d in days]} for u in units}, "order": units}

    sub = visible_union(role)
    recent = db.session.execute(db.select(sub).where(sub.c.status == "CONFIRMED")
                                .order_by(sub.c.confirmed_at.desc(), sub.c.id.desc()).limit(10)).all()
    return {"show_out": show_out, "total_material": len(mats), "stock_text": _qty_text(per_unit), "low": low,
            "out": out, "in_count": in_count, "in_text": _qty_text(in_qty), "out_count": out_count,
            "out_text": _qty_text(out_qty), "chart": chart, "recent": recent, "attention": attention[:10],
            "month_label": month_start.strftime("%m/%Y")}
