"""Gabungan dokumen barang masuk + keluar sesuai hak akses role (matriks 2.5)."""
from sqlalchemy import exists, literal, union_all

from app.extensions import db
from app.menu import ADM, MGR, PRC, WH
from app.models import (Department, GoodsIssue, GoodsIssueDetail, GoodsReceipt, GoodsReceiptDetail, Supplier, User)

KIND_LABELS = {"PURCHASE": "Barang Masuk", "OPENING": "Stok Awal", "ISSUE": "Barang Keluar"}


def visible_union(role, material_id=None):
    rcpt = (db.select(literal("RECEIPT").label("doc"), GoodsReceipt.id.label("id"),
                      GoodsReceipt.receipt_number.label("number"), GoodsReceipt.receipt_type.label("kind"),
                      GoodsReceipt.receipt_date.label("date"), GoodsReceipt.status.label("status"),
                      Supplier.supplier_name.label("party"), User.full_name.label("creator"),
                      GoodsReceipt.confirmed_at.label("confirmed_at"))
            .select_from(GoodsReceipt)
            .outerjoin(Supplier, Supplier.id == GoodsReceipt.supplier_id)
            .join(User, User.id == GoodsReceipt.created_by))
    if role in (WH, PRC):
        rcpt = rcpt.where(GoodsReceipt.receipt_type == "PURCHASE")
    if role == PRC:
        rcpt = rcpt.where(GoodsReceipt.status != "DRAFT")
    if material_id:
        rcpt = rcpt.where(exists().where(GoodsReceiptDetail.receipt_id == GoodsReceipt.id,
                                         GoodsReceiptDetail.material_id == material_id))
    parts = [rcpt]
    if role in (ADM, WH, MGR):
        iss = (db.select(literal("ISSUE").label("doc"), GoodsIssue.id.label("id"),
                         GoodsIssue.issue_number.label("number"), literal("ISSUE").label("kind"),
                         GoodsIssue.issue_date.label("date"), GoodsIssue.status.label("status"),
                         Department.department_name.label("party"), User.full_name.label("creator"),
                         GoodsIssue.confirmed_at.label("confirmed_at"))
               .select_from(GoodsIssue)
               .join(Department, Department.id == GoodsIssue.department_id)
               .join(User, User.id == GoodsIssue.created_by))
        if material_id:
            iss = iss.where(exists().where(GoodsIssueDetail.issue_id == GoodsIssue.id,
                                           GoodsIssueDetail.material_id == material_id))
        parts.append(iss)
    return union_all(*parts).subquery()
