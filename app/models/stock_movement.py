from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import BigPK, fk, targs


class StockMovement(db.Model):
    """Ledger append-only: satu-satunya sumber kebenaran stok."""
    __tablename__ = "stock_movements"
    __table_args__ = targs(
        db.CheckConstraint("quantity > 0", name="quantity_positive"),
        db.CheckConstraint("movement_type IN ('IN','OUT')", name="movement_type_valid"),
        db.CheckConstraint(
            "reference_type IN ('GOODS_RECEIPT','GOODS_ISSUE','RECEIPT_CANCEL','ISSUE_CANCEL')",
            name="reference_type_valid"),
        db.Index("ix_stock_movements_material_date", "material_id", "movement_date"),
        db.Index("ix_stock_movements_reference", "reference_type", "reference_id"),
    )
    id = db.Column(BigPK, primary_key=True)
    material_id = db.Column(db.Integer, fk("materials.id"), nullable=False)
    movement_type = db.Column(db.String(10), nullable=False)
    reference_type = db.Column(db.String(30), nullable=False)
    reference_id = db.Column(db.BigInteger, nullable=False)  # referensi logis, bukan FK fisik
    batch_number = db.Column(db.String(100))
    quantity = db.Column(db.Numeric(15, 2), nullable=False)
    movement_date = db.Column(db.DateTime, nullable=False)
    created_by = db.Column(db.Integer, fk("users.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_wib)
    material = db.relationship("Material")
