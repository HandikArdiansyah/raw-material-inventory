from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import ActivityLog
from app.services.log_service import log_activity
from app.utils.timeutil import now_wib


def next_number(prefix, number_col):
    """GR/GI-YYYYMMDD-NNNN. Draft yang dihapus (tercatat di activity_logs) tidak dipakai ulang nomornya."""
    base = f"{prefix}-{now_wib():%Y%m%d}-"
    used = [n for (n,) in db.session.query(number_col).filter(number_col.like(base + "%"))]
    used += [d for (d,) in db.session.query(ActivityLog.description).filter(
        ActivityLog.action == "DELETE", ActivityLog.description.like(f"Hapus draft {base}%"))]
    seq = max((int(n[-4:]) for n in used), default=0) + 1
    return f"{base}{seq:04d}"


def create_document(prefix, number_col, entity_type, build, user_id, attempts=5):
    """Simpan dokumen baru; jika nomor bentrok (penyimpanan bersamaan), coba lagi dengan nomor berikutnya."""
    for _ in range(attempts):
        try:
            doc = build(next_number(prefix, number_col))
            db.session.add(doc)
            db.session.flush()
            log_activity("CREATE", entity_type, doc.id, f"Buat draft {doc.receipt_number if hasattr(doc, 'receipt_number') else doc.issue_number}",
                         user_id=user_id)
            db.session.commit()
            return doc
        except IntegrityError:
            db.session.rollback()
    raise RuntimeError("Gagal membuat nomor transaksi, silakan coba lagi.")
