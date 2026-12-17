"""Logika stok. Ledger stock_movements = sumber kebenaran: stok = SUM(IN) - SUM(OUT).
Konfirmasi/pembatalan transaksi ditambahkan di Tahap 3."""
from decimal import Decimal

from sqlalchemy import case, func

from app.extensions import db
from app.models import GoodsIssueDetail, GoodsReceiptDetail, StockMovement


def stock_levels(material_ids=None):
    signed = case((StockMovement.movement_type == "IN", StockMovement.quantity), else_=-StockMovement.quantity)
    q = db.session.query(StockMovement.material_id, func.coalesce(func.sum(signed), 0)).group_by(StockMovement.material_id)
    if material_ids is not None:
        q = q.filter(StockMovement.material_id.in_(list(material_ids)))
    return {mid: Decimal(total) for mid, total in q}


def stock_status(stock, minimum):
    """Aturan 3.8 (urut): Out of Stock (0) -> Low Stock (<= minimum) -> Normal."""
    if stock <= 0:
        return "Out of Stock"
    return "Low Stock" if stock <= minimum else "Normal"


def current_stock(material_id):
    return stock_levels([material_id]).get(material_id, Decimal(0))


def material_has_transactions(material_id):
    """True jika material sudah dipakai pada dokumen atau ledger (kode & satuan terkunci)."""
    for model in (StockMovement, GoodsReceiptDetail, GoodsIssueDetail):
        if db.session.query(model.id).filter_by(material_id=material_id).first():
            return True
    return False


# ---------------------------------------------------------------------------
# Konfirmasi & pembatalan (bagian 5.6). Setiap fungsi = SATU database transaction.
# Urutan kunci: dokumen -> baris materials (diurutkan menaik) agar tidak deadlock.
# PENTING (hasil uji konkurensi): pada REPEATABLE READ (bawaan MySQL), "foto" data diambil pada pembacaan biasa pertama,
# misalnya saat memuat detail dokumen, yaitu SEBELUM kunci material didapat. Transaksi yang menunggu kunci lalu menghitung
# stok dari foto lama sehingga bisa lolos dan stok menjadi negatif. Karena itu transaksi stok dijalankan pada
# READ COMMITTED: tiap pembacaan melihat data terbaru yang sudah di-commit, dan karena semua penulis stok mengunci
# baris materials terlebih dahulu, hitungan stok setelah kunci didapat selalu akurat.
# ---------------------------------------------------------------------------
from collections import defaultdict  # noqa: E402

from app.models import GoodsIssue, GoodsReceipt, Material  # noqa: E402
from app.services.log_service import log_activity  # noqa: E402
from app.utils.format import fmt_qty  # noqa: E402
from app.utils.timeutil import now_wib  # noqa: E402


class InventoryError(Exception):
    """Pelanggaran aturan bisnis; pesannya aman ditampilkan ke pengguna."""


def _lock_doc(model, doc_id):
    return db.session.query(model).filter_by(id=doc_id).with_for_update().populate_existing().one()


def _lock_materials(material_ids):
    rows = (db.session.query(Material).filter(Material.id.in_(material_ids)).order_by(Material.id)
            .with_for_update().populate_existing().all())
    return {m.id: m for m in rows}


def _totals(details):
    totals = defaultdict(Decimal)
    for d in details:
        totals[d.material_id] += d.quantity
    return totals


def _require(doc, status, action):
    if doc.status != status:
        raise InventoryError(f"Dokumen berstatus {doc.status} sehingga tidak dapat {action}.")
    if not doc.details:
        raise InventoryError("Dokumen tidak memiliki baris material.")


def _check_active(materials):
    for m in materials.values():
        if not (m.is_active and m.category.is_active and m.unit.is_active):
            raise InventoryError(f"Material {m.material_code} (atau kategori/satuannya) sudah nonaktif.")


def _check_stock(materials, totals, message):
    levels = stock_levels(list(materials))
    short = [f"{m.material_name} ({m.material_code}): butuh {fmt_qty(totals[mid])} {m.unit.unit_symbol}, "
             f"tersedia {fmt_qty(levels.get(mid, 0))} {m.unit.unit_symbol}"
             for mid, m in materials.items() if levels.get(mid, Decimal(0)) < totals[mid]]
    if short:
        raise InventoryError(f"{message} " + "; ".join(short) + ".")


def _movements(details, mtype, ref_type, ref_id, date, user_id):
    for d in details:
        db.session.add(StockMovement(material_id=d.material_id, movement_type=mtype, reference_type=ref_type,
                                     reference_id=ref_id, batch_number=d.batch_number, quantity=d.quantity,
                                     movement_date=date, created_by=user_id))


def _begin():
    """Akhiri transaksi baca yang menggantung, lalu mulai transaksi baru dengan isolasi READ COMMITTED (MySQL)."""
    db.session.rollback()
    if db.session.get_bind().dialect.name == "mysql":
        db.session.connection(execution_options={"isolation_level": "READ COMMITTED"})


def _transaction(fn):
    try:
        fn()
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise


def confirm_receipt(receipt_id, user_id):
    def run():
        r = _lock_doc(GoodsReceipt, receipt_id)
        _require(r, "DRAFT", "dikonfirmasi")
        if r.receipt_type == "PURCHASE" and not (r.supplier and r.supplier.is_active):
            raise InventoryError("Supplier tidak aktif atau belum dipilih.")
        mats = _lock_materials(sorted({d.material_id for d in r.details}))
        _check_active(mats)
        _movements(r.details, "IN", "GOODS_RECEIPT", r.id, r.receipt_date, user_id)
        r.status, r.confirmed_by, r.confirmed_at = "CONFIRMED", user_id, now_wib()
        log_activity("CONFIRM", "goods_receipt", r.id, f"Konfirmasi {r.receipt_number}", user_id=user_id)
    _begin()
    _transaction(run)


def confirm_issue(issue_id, user_id):
    def run():
        i = _lock_doc(GoodsIssue, issue_id)
        _require(i, "DRAFT", "dikonfirmasi")
        if not i.department.is_active:
            raise InventoryError("Departemen tujuan sudah nonaktif.")
        mats = _lock_materials(sorted({d.material_id for d in i.details}))
        _check_active(mats)
        _check_stock(mats, _totals(i.details), "Stok tidak mencukupi:")
        _movements(i.details, "OUT", "GOODS_ISSUE", i.id, i.issue_date, user_id)
        i.status, i.confirmed_by, i.confirmed_at = "CONFIRMED", user_id, now_wib()
        log_activity("CONFIRM", "goods_issue", i.id, f"Konfirmasi {i.issue_number}", user_id=user_id)
    _begin()
    _transaction(run)


def _clean_reason(reason):
    reason = (reason or "").strip()
    if not reason:
        raise InventoryError("Alasan pembatalan wajib diisi.")
    if len(reason) > 255:
        raise InventoryError("Alasan pembatalan maksimal 255 karakter.")
    return reason


def cancel_receipt(receipt_id, user_id, reason):
    reason = _clean_reason(reason)

    def run():
        r = _lock_doc(GoodsReceipt, receipt_id)
        _require(r, "CONFIRMED", "dibatalkan")
        mats = _lock_materials(sorted({d.material_id for d in r.details}))
        _check_stock(mats, _totals(r.details), "Pembatalan ditolak karena stok sudah terpakai (stok tidak cukup untuk ditarik kembali):")
        now = now_wib()
        _movements(r.details, "OUT", "RECEIPT_CANCEL", r.id, now, user_id)
        r.status, r.cancelled_by, r.cancelled_at, r.cancel_reason = "CANCELLED", user_id, now, reason
        log_activity("CANCEL", "goods_receipt", r.id, f"Batalkan {r.receipt_number}: {reason}", user_id=user_id)
    _begin()
    _transaction(run)


def cancel_issue(issue_id, user_id, reason):
    reason = _clean_reason(reason)

    def run():
        i = _lock_doc(GoodsIssue, issue_id)
        _require(i, "CONFIRMED", "dibatalkan")
        _lock_materials(sorted({d.material_id for d in i.details}))
        now = now_wib()
        _movements(i.details, "IN", "ISSUE_CANCEL", i.id, now, user_id)
        i.status, i.cancelled_by, i.cancelled_at, i.cancel_reason = "CANCELLED", user_id, now, reason
        log_activity("CANCEL", "goods_issue", i.id, f"Batalkan {i.issue_number}: {reason}", user_id=user_id)
    _begin()
    _transaction(run)
