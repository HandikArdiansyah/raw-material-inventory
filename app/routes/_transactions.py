"""Helper bersama untuk Barang Masuk dan Barang Keluar."""
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from itertools import zip_longest

from flask import render_template, request
from markupsafe import Markup
from sqlalchemy import and_, or_

from app.extensions import db
from app.models import Category, Material, Unit
from app.services.inventory_service import stock_levels
from app.utils.format import fmt_qty

BADGE = {"DRAFT": "secondary", "CONFIRMED": "success", "CANCELLED": "danger"}
STATUS_OPTIONS = [("DRAFT", "Draft"), ("CONFIRMED", "Confirmed"), ("CANCELLED", "Cancelled")]


def badge(status):
    return Markup(f'<span class="badge text-bg-{BADGE[status]}">{status}</span>')


def parse_lines(form, allowed_ids):
    """Baca baris detail dinamis (material_id[], batch_number[], quantity[]). Return (lines, errors)."""
    lines, errors, seen = [], [], set()
    cols = zip_longest(form.getlist("material_id"), form.getlist("batch_number"), form.getlist("quantity"), fillvalue="")
    for n, (mid, batch, qty) in enumerate(cols, 1):
        mid, batch, qty = mid.strip(), batch.strip(), qty.strip()
        if not (mid or batch or qty):
            continue  # baris kosong diabaikan
        line = {"material_id": int(mid) if mid.isdigit() else None, "batch_number": batch, "quantity": qty}
        lines.append(line)
        if line["material_id"] not in allowed_ids:
            errors.append(f"Baris {n}: material tidak valid atau nonaktif.")
        if len(batch) > 100:
            errors.append(f"Baris {n}: nomor batch maksimal 100 karakter.")
        try:
            value = Decimal(qty)
            if not value.is_finite() or value <= 0:
                errors.append(f"Baris {n}: jumlah harus lebih dari 0.")
            elif value.as_tuple().exponent < -2:
                errors.append(f"Baris {n}: jumlah maksimal 2 digit desimal.")
            elif value >= Decimal(10) ** 13:
                errors.append(f"Baris {n}: jumlah terlalu besar.")
            else:
                line["value"] = value
        except InvalidOperation:
            errors.append(f"Baris {n}: jumlah tidak valid.")
        key = (line["material_id"], batch)
        if key in seen:
            errors.append(f"Baris {n}: kombinasi material dan batch yang sama sudah ada pada dokumen ini.")
        seen.add(key)
    if not lines:
        errors.append("Tambahkan minimal satu baris material.")
    return lines, errors


def lines_from_details(details):
    return [{"material_id": d.material_id, "batch_number": d.batch_number or "", "quantity": f"{d.quantity:.2f}"}
            for d in details]


def apply_lines(doc, detail_cls, lines):
    doc.details.clear()
    db.session.flush()  # hapus dulu agar tidak bentrok dengan unique (dokumen, material, batch)
    for l in lines:
        doc.details.append(detail_cls(material_id=l["material_id"], batch_number=l["batch_number"] or None,
                                      quantity=l["value"]))


def material_options(extra_ids=()):
    cond = and_(Material.is_active.is_(True), Category.is_active.is_(True), Unit.is_active.is_(True))
    if extra_ids:
        cond = or_(cond, Material.id.in_(list(extra_ids)))
    mats = Material.query.join(Category).join(Unit).filter(cond).order_by(Material.material_code).all()
    levels = stock_levels([m.id for m in mats])
    return [{"id": m.id, "label": f"{m.material_code} — {m.material_name}", "unit": m.unit.unit_symbol,
             "stock": f"{fmt_qty(levels.get(m.id, 0))}"} for m in mats]


def render_txn_form(title, form, header_fields, lines, errors, options, back, show_stock):
    return render_template("transactions/form.html", title=title, form=form, header_fields=header_fields,
                           lines=lines, line_errors=errors, options=options, back=back, show_stock=show_stock)


def render_detail(**ctx):
    return render_template("transactions/detail.html", badge=badge, **ctx)


def date_filters():
    def parse(name):
        try:
            return date.fromisoformat(request.args.get(name, ""))
        except ValueError:
            return None
    d_from, d_to = parse("date_from"), parse("date_to")
    return d_from, d_to


def apply_common_filters(stmt, number_col, date_col, status_col):
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    d_from, d_to = date_filters()
    if q:
        stmt = stmt.where(number_col.ilike(f"%{q}%"))
    if status in BADGE:
        stmt = stmt.where(status_col == status)
    if d_from:
        stmt = stmt.where(date_col >= datetime.combine(d_from, time.min))
    if d_to:
        stmt = stmt.where(date_col <= datetime.combine(d_to, time.max))
    filters = [
        {"name": "q", "type": "text", "label": "Cari no. transaksi", "value": q},
        {"name": "status", "type": "select", "label": "Semua status", "value": status, "options": STATUS_OPTIONS},
        {"name": "date_from", "type": "date", "label": "Dari tanggal", "value": request.args.get("date_from", "")},
        {"name": "date_to", "type": "date", "label": "Sampai tanggal", "value": request.args.get("date_to", "")},
    ]
    return stmt, filters
