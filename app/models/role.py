from app.extensions import db
from ._base import targs


class Role(db.Model):
    __tablename__ = "roles"
    __table_args__ = targs()
    id = db.Column(db.Integer, primary_key=True)
    role_name = db.Column(db.String(50), unique=True, nullable=False)
    description = db.Column(db.String(255))
