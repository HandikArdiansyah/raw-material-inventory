from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import targs


class Supplier(db.Model):
    __tablename__ = "suppliers"
    __table_args__ = targs()
    id = db.Column(db.Integer, primary_key=True)
    supplier_code = db.Column(db.String(30), unique=True, nullable=False)
    supplier_name = db.Column(db.String(150), nullable=False)
    address = db.Column(db.Text)
    phone = db.Column(db.String(30))
    email = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=now_wib)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_wib, onupdate=now_wib)
