from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import fk, targs


class Material(db.Model):
    __tablename__ = "materials"
    __table_args__ = targs(db.CheckConstraint("minimum_stock >= 0", name="minimum_stock_non_negative"))
    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(db.Integer, fk("categories.id"), nullable=False)
    unit_id = db.Column(db.Integer, fk("units.id"), nullable=False)
    material_code = db.Column(db.String(30), unique=True, nullable=False)
    material_name = db.Column(db.String(150), nullable=False)
    minimum_stock = db.Column(db.Numeric(15, 2), nullable=False, default=0)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now_wib)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_wib, onupdate=now_wib)
    category = db.relationship("Category")
    unit = db.relationship("Unit")
