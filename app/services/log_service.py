from flask import has_request_context, request
from flask_login import current_user

from app.extensions import db
from app.models.activity_log import ActivityLog


def log_activity(action, entity_type, entity_id=None, description="", user_id=None):
    """Tambahkan baris activity_logs ke session; commit dilakukan pemanggil
    (agar ikut dalam database transaction yang sama dengan aksinya)."""
    if user_id is None and has_request_context() and current_user.is_authenticated:
        user_id = current_user.id
    ip = request.remote_addr if has_request_context() else None
    db.session.add(ActivityLog(user_id=user_id, action=action, entity_type=entity_type,
                               entity_id=entity_id, description=description[:255], ip_address=ip))
