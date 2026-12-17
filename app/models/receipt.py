from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import BigPK, fk, targs

STATUSES = "('DRAFT','CONFIRMED','CANCELLED')"


class GoodsReceipt(db.Model):
    __tablename__ = "goods_receipts"
    __table_args__ = targs(
        db.CheckConstraint("receipt_type IN ('PURCHASE','OPENING')", name="receipt_type_valid"),
        db.CheckConstraint(f"status IN {STATUSES}", name="status_valid"),
        db.CheckConstraint("receipt_type <> 'PURCHASE' OR supplier_id IS NOT NULL", name="purchase_needs_supplier"),
        db.Index("ix_goods_receipts_date_status", "receipt_date", "status"),
    )
    id = db.Column(BigPK, primary_key=True)
    receipt_number = db.Column(db.String(40), unique=True, nullable=False)  # GR-YYYYMMDD-NNNN
    receipt_type = db.Column(db.String(20), nullable=False)
    supplier_id = db.Column(db.Integer, fk("suppliers.id"))
    receipt_date = db.Column(db.DateTime, nullable=False)
    reference_number = db.Column(db.String(100))
    notes = db.Column(db.Text)
    status = db.Column(db.String(20), nullable=False, default="DRAFT")
    created_by = db.Column(db.Integer, fk("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_wib)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_wib, onupdate=now_wib)
    confirmed_by = db.Column(db.Integer, fk("users.id"))
    confirmed_at = db.Column(db.DateTime)
    cancelled_by = db.Column(db.Integer, fk("users.id"))
    cancelled_at = db.Column(db.DateTime)
    cancel_reason = db.Column(db.String(255))
    supplier = db.relationship("Supplier")
    creator = db.relationship("User", foreign_keys=[created_by])
    details = db.relationship("GoodsReceiptDetail", back_populates="receipt", cascade="all, delete-orphan")


class GoodsReceiptDetail(db.Model):
    __tablename__ = "goods_receipt_details"
    __table_args__ = targs(
        db.CheckConstraint("quantity > 0", name="quantity_positive"),
        db.UniqueConstraint("receipt_id", "material_id", "batch_number", name="uq_receipt_material_batch"),
    )
    id = db.Column(BigPK, primary_key=True)
    receipt_id = db.Column(BigPK, fk("goods_receipts.id"), nullable=False)
    material_id = db.Column(db.Integer, fk("materials.id"), nullable=False)
    batch_number = db.Column(db.String(100))
    quantity = db.Column(db.Numeric(15, 2), nullable=False)
    receipt = db.relationship("GoodsReceipt", back_populates="details")
    material = db.relationship("Material")
