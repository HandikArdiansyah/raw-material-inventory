from app.extensions import db
from ._base import targs


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = targs()
    id = db.Column(db.Integer, primary_key=True)
    category_name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
