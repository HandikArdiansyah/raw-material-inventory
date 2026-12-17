from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import BigPK, fk, targs


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"
    __table_args__ = targs(
        db.Index("ix_activity_logs_created_at", "created_at"),
        db.Index("ix_activity_logs_user_id", "user_id"),
    )
    id = db.Column(BigPK, primary_key=True)
    user_id = db.Column(db.Integer, fk("users.id"))
    action = db.Column(db.String(50), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.BigInteger)
    description = db.Column(db.String(255), nullable=False, default="")
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, nullable=False, default=now_wib)
    user = db.relationship("User")
