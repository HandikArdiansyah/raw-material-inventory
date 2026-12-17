from app.extensions import db
from app.utils.timeutil import now_wib
from ._base import BigPK, fk, targs


class GoodsIssue(db.Model):
    __tablename__ = "goods_issues"
    __table_args__ = targs(
        db.CheckConstraint("status IN ('DRAFT','CONFIRMED','CANCELLED')", name="status_valid"),
        db.Index("ix_goods_issues_date_status", "issue_date", "status"),
    )
    id = db.Column(BigPK, primary_key=True)
    issue_number = db.Column(db.String(40), unique=True, nullable=False)  # GI-YYYYMMDD-NNNN
    issue_date = db.Column(db.DateTime, nullable=False)
    department_id = db.Column(db.Integer, fk("departments.id"), nullable=False)
    purpose = db.Column(db.String(150))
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
    department = db.relationship("Department")
    creator = db.relationship("User", foreign_keys=[created_by])
    details = db.relationship("GoodsIssueDetail", back_populates="issue", cascade="all, delete-orphan")


class GoodsIssueDetail(db.Model):
    __tablename__ = "goods_issue_details"
    __table_args__ = targs(
        db.CheckConstraint("quantity > 0", name="quantity_positive"),
        db.UniqueConstraint("issue_id", "material_id", "batch_number", name="uq_issue_material_batch"),
    )
    id = db.Column(BigPK, primary_key=True)
    issue_id = db.Column(BigPK, fk("goods_issues.id"), nullable=False)
    material_id = db.Column(db.Integer, fk("materials.id"), nullable=False)
    batch_number = db.Column(db.String(100))
    quantity = db.Column(db.Numeric(15, 2), nullable=False)
    issue = db.relationship("GoodsIssue", back_populates="details")
    material = db.relationship("Material")
