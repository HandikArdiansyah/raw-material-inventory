from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import fk, targs


class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = targs()
    id = db.Column(db.Integer, primary_key=True)
    role_id = db.Column(db.Integer, fk("roles.id"), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    must_change_password = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=now_wib)
    updated_at = db.Column(db.DateTime, nullable=False, default=now_wib, onupdate=now_wib)
    role = db.relationship("Role")

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)
