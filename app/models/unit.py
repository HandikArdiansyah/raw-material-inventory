from app.extensions import db
from ._base import targs


class Unit(db.Model):
    __tablename__ = "units"
    __table_args__ = targs()
    id = db.Column(db.Integer, primary_key=True)
    unit_name = db.Column(db.String(30), unique=True, nullable=False)
    unit_symbol = db.Column(db.String(15), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
