"""Lima laporan dasar (3.10). Setiap fetch mengembalikan list baris bernilai mentah
(Decimal/datetime/str) agar dipakai bersama oleh tampilan, cetak, dan export Excel."""
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal

from sqlalchemy import or_

from app.extensions import db
from app.models import (Category, Department, GoodsIssue, GoodsIssueDetail, GoodsReceipt, GoodsReceiptDetail,
                        Material, StockMovement, Supplier, Unit, User)
from app.services.inventory_service import stock_levels, stock_status

REF_LABELS = {"GOODS_RECEIPT": "Barang masuk", "GOODS_ISSUE": "Barang keluar",
              "RECEIPT_CANCEL": "Pembatalan barang masuk", "ISSUE_CANCEL": "Pembatalan barang keluar"}


@dataclass
class Filters:
    d_from: date = None
    d_to: date = None
    material: int = None
    category: int = None
    q: str = ""

    def start(self):
        return datetime.combine(self.d_from, time.min) if self.d_from else None

    def end(self):
        return datetime.combine(self.d_to, time.max) if self.d_to else None


def _period(stmt, col, f):
    if f.d_from:
        stmt = stmt.where(col >= f.start())
    if f.d_to:
        stmt = stmt.where(col <= f.end())
    return stmt


def _material_filters(stmt, f, extra_text=()):
    if f.material:
        stmt = stmt.where(Material.id == f.material)
    if f.category:
        stmt = stmt.where(Material.category_id == f.category)
    if f.q:
        like = f"%{f.q}%"
        stmt = stmt.where(or_(Material.material_code.ilike(like), Material.material_name.ilike(like),
                              *[c.ilike(like) for c in extra_text]))
    return stmt


def _label(code, name):
    return f"{code} — {name}"


def stock_report(f):
    stmt = _material_filters(db.select(Material).join(Category, Category.id == Material.category_id)
                             .order_by(Material.material_code), f)
    mats = db.session.scalars(stmt).all()
    levels = stock_levels([m.id for m in mats])
    return [[m.material_code, m.material_name, m.category.category_name, m.unit.unit_symbol,
             levels.get(m.id, Decimal(0)), m.minimum_stock, stock_status(levels.get(m.id, Decimal(0)), m.minimum_stock)]
            for m in mats]


def low_stock_report(f):
    stmt = _material_filters(db.select(Material).where(Material.is_active.is_(True))
                             .join(Category, Category.id == Material.category_id).order_by(Material.material_code), f)
    mats = db.session.scalars(stmt).all()
    levels = stock_levels([m.id for m in mats])
    rows = []
    for m in mats:
        s = levels.get(m.id, Decimal(0))
        status = stock_status(s, m.minimum_stock)
        if status != "Normal":
            rows.append([m.material_code, m.material_name, m.unit.unit_symbol, s, m.minimum_stock,
                         m.minimum_stock - s, status])
    rows.sort(key=lambda r: (r[6] != "Out of Stock", r[0]))
    return rows


def incoming_report(f):
    d = GoodsReceiptDetail
    stmt = (db.select(GoodsReceipt.receipt_number, GoodsReceipt.receipt_date, GoodsReceipt.receipt_type,
                      Supplier.supplier_name, Material.material_code, Material.material_name, d.batch_number,
                      d.quantity, Unit.unit_symbol, User.full_name)
            .select_from(d).join(GoodsReceipt, GoodsReceipt.id == d.receipt_id)
            .outerjoin(Supplier, Supplier.id == GoodsReceipt.supplier_id)
            .join(Material, Material.id == d.material_id).join(Unit, Unit.id == Material.unit_id)
            .join(User, User.id == GoodsReceipt.created_by)
            .where(GoodsReceipt.status == "CONFIRMED")  # dokumen DRAFT/CANCELLED tidak dihitung
            .order_by(GoodsReceipt.receipt_date, GoodsReceipt.receipt_number, d.id))
    stmt = _material_filters(_period(stmt, GoodsReceipt.receipt_date, f), f, (d.batch_number, GoodsReceipt.receipt_number))
    return [[n, dt, t, sup or "-", _label(c, mn), b or "-", q, u, who]
            for n, dt, t, sup, c, mn, b, q, u, who in db.session.execute(stmt).all()]


def outgoing_report(f):
    d = GoodsIssueDetail
    stmt = (db.select(GoodsIssue.issue_number, GoodsIssue.issue_date, Department.department_name, Material.material_code,
                      Material.material_name, d.batch_number, d.quantity, Unit.unit_symbol, User.full_name)
            .select_from(d).join(GoodsIssue, GoodsIssue.id == d.issue_id)
            .join(Department, Department.id == GoodsIssue.department_id)
            .join(Material, Material.id == d.material_id).join(Unit, Unit.id == Material.unit_id)
            .join(User, User.id == GoodsIssue.created_by)
            .where(GoodsIssue.status == "CONFIRMED")
            .order_by(GoodsIssue.issue_date, GoodsIssue.issue_number, d.id))
    stmt = _material_filters(_period(stmt, GoodsIssue.issue_date, f), f, (d.batch_number, GoodsIssue.issue_number))
    return [[n, dt, dept, _label(c, mn), b or "-", q, u, who]
            for n, dt, dept, c, mn, b, q, u, who in db.session.execute(stmt).all()]


def movements_report(f):
    stmt = (db.select(StockMovement, Material, Unit.unit_symbol, User.full_name)
            .join(Material, Material.id == StockMovement.material_id).join(Unit, Unit.id == Material.unit_id)
            .join(User, User.id == StockMovement.created_by)
            .order_by(StockMovement.movement_date, StockMovement.id))  # termasuk movement pembalik
    stmt = _material_filters(_period(stmt, StockMovement.movement_date, f), f, (StockMovement.batch_number,))
    data = db.session.execute(stmt).all()
    r_ids = {mv.reference_id for mv, *_ in data if mv.reference_type in ("GOODS_RECEIPT", "RECEIPT_CANCEL")}
    i_ids = {mv.reference_id for mv, *_ in data if mv.reference_type in ("GOODS_ISSUE", "ISSUE_CANCEL")}
    rn = dict(db.session.execute(db.select(GoodsReceipt.id, GoodsReceipt.receipt_number)
                                 .where(GoodsReceipt.id.in_(r_ids))).all()) if r_ids else {}
    inn = dict(db.session.execute(db.select(GoodsIssue.id, GoodsIssue.issue_number)
                                  .where(GoodsIssue.id.in_(i_ids))).all()) if i_ids else {}
    rows = []
    for mv, m, unit, who in data:
        ref = (rn if mv.reference_type in ("GOODS_RECEIPT", "RECEIPT_CANCEL") else inn).get(mv.reference_id, "-")
        rows.append([mv.movement_date, _label(m.material_code, m.material_name), mv.movement_type,
                     REF_LABELS[mv.reference_type], ref, mv.quantity, unit, who])
    return rows


T, N = "text", "num"
REPORTS = {
    "stock": {"title": "Laporan Stok Bahan Baku", "fetch": stock_report, "filters": ("category", "material", "q"),
              "desc": "Posisi stok seluruh material saat ini beserta statusnya.",
              "cols": [("Kode", T), ("Nama", T), ("Kategori", T), ("Satuan", T), ("Stok saat ini", N),
                       ("Stok minimum", N), ("Status", T)]},
    "incoming": {"title": "Laporan Barang Masuk", "fetch": incoming_report, "filters": ("period", "category", "material", "q"),
                 "desc": "Penerimaan berstatus CONFIRMED; dokumen yang dibatalkan tidak dihitung.",
                 "cols": [("No. transaksi", T), ("Tanggal", T), ("Tipe", T), ("Supplier", T), ("Material", T),
                          ("Batch", T), ("Jumlah", N), ("Satuan", T), ("Pencatat", T)]},
    "outgoing": {"title": "Laporan Barang Keluar", "fetch": outgoing_report, "filters": ("period", "category", "material", "q"),
                 "desc": "Pengeluaran berstatus CONFIRMED; dokumen yang dibatalkan tidak dihitung.",
                 "cols": [("No. transaksi", T), ("Tanggal", T), ("Departemen", T), ("Material", T), ("Batch", T),
                          ("Jumlah", N), ("Satuan", T), ("Pencatat", T)]},
    "movements": {"title": "Laporan Riwayat Pergerakan Stok", "fetch": movements_report,
                  "filters": ("period", "category", "material", "q"),
                  "desc": "Seluruh movement ledger, termasuk movement pembalik akibat pembatalan.",
                  "cols": [("Tanggal", T), ("Material", T), ("Tipe", T), ("Jenis referensi", T), ("No. referensi", T),
                           ("Jumlah", N), ("Satuan", T), ("Pencatat", T)]},
    "low-stock": {"title": "Laporan Material Stok Minimum", "fetch": low_stock_report,
                  "filters": ("category", "material", "q"),
                  "desc": "Material aktif berstatus Low Stock atau Out of Stock. Selisih = stok minimum − stok saat ini.",
                  "cols": [("Kode", T), ("Nama", T), ("Satuan", T), ("Stok saat ini", N), ("Stok minimum", N),
                           ("Selisih", N), ("Status", T)]},
}
