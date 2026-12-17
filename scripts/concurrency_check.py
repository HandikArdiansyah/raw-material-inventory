"""Uji AC-10 di MySQL: dua pengeluaran bersamaan yang totalnya melebihi stok -> hanya satu berhasil.
JALANKAN HANYA DI DATABASE DEVELOPMENT (membuat material uji ZZ-CONC-xxxx; ledger bersifat append-only).
Prasyarat: migrasi + seed.py sudah dijalankan.
Pakai:  python scripts/concurrency_check.py          (uji biasa; jendela balapan sangat sempit, bisa lulus karena kebetulan)
        python scripts/concurrency_check.py --slow    (RESMI: kunci ditahan 0,3 dtk sehingga balapan pasti terjadi bila ada celah)"""
import sys
import threading
import uuid
import time
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import (Category, Department, GoodsIssue, GoodsIssueDetail, GoodsReceipt, GoodsReceiptDetail,  # noqa: E402
                        Material, Unit, User)
from app.services.inventory_service import InventoryError, confirm_issue, confirm_receipt, current_stock  # noqa: E402
from app.services.numbering_service import create_document  # noqa: E402
from app.utils.timeutil import now_wib  # noqa: E402

app = create_app()

if "--slow" in sys.argv:  # perlebar jendela: tahan kunci sebelum commit agar kelemahan isolasi pasti terlihat
    from app.services import inventory_service as _inv
    _orig_movements = _inv._movements

    def _slow(*args, **kwargs):
        _orig_movements(*args, **kwargs)
        time.sleep(0.3)
    _inv._movements = _slow


def prepare():
    admin = User.query.filter_by(username="admin").one()
    code = f"ZZ-CONC-{uuid.uuid4().hex[:8].upper()}"
    m = Material(material_code=code, material_name="Uji konkurensi", category_id=Category.query.first().id,
                 unit_id=Unit.query.first().id, minimum_stock=0)
    db.session.add(m)
    db.session.commit()
    when, uid, mid = now_wib() - timedelta(minutes=1), admin.id, m.id
    r = create_document("GR", GoodsReceipt.receipt_number, "goods_receipt", lambda n: GoodsReceipt(
        receipt_number=n, receipt_type="OPENING", status="DRAFT", created_by=uid, receipt_date=when,
        details=[GoodsReceiptDetail(material_id=mid, quantity=100)]), uid)
    confirm_receipt(r.id, uid)
    dept = Department.query.first().id
    ids = [create_document("GI", GoodsIssue.issue_number, "goods_issue", lambda n: GoodsIssue(
        issue_number=n, status="DRAFT", created_by=uid, issue_date=when, department_id=dept,
        details=[GoodsIssueDetail(material_id=mid, quantity=80)]), uid).id for _ in range(2)]
    return uid, mid, ids, code


def main():
    with app.app_context():
        uid, mid, issue_ids, code = prepare()
    barrier, results = threading.Barrier(2), []

    def worker(issue_id):
        with app.app_context():
            barrier.wait()
            try:
                confirm_issue(issue_id, uid)
                results.append("BERHASIL")
            except InventoryError:
                results.append("DITOLAK")

    threads = [threading.Thread(target=worker, args=(i,)) for i in issue_ids]
    [t.start() for t in threads]
    [t.join() for t in threads]
    with app.app_context():
        stock = current_stock(mid)
    print(f"Material {code}: hasil={sorted(results)}, stok akhir={stock}")
    ok = sorted(results) == ["BERHASIL", "DITOLAK"] and stock == 20
    print("LULUS: stok tidak negatif, hanya satu pengeluaran berhasil." if ok else "GAGAL: periksa penguncian baris.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
