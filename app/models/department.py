from app.extensions import db
from ._base import targs


class Department(db.Model):
    __tablename__ = "departments"
    __table_args__ = targs()
    id = db.Column(db.Integer, primary_key=True)
    department_name = db.Column(db.String(100), unique=True, nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
