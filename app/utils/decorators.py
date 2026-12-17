from functools import wraps
from flask import abort
from flask_login import current_user, login_required


def roles_required(*role_names):
    """Batasi akses berdasarkan nama role; dicek di backend (403 jika tidak berhak)."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role.role_name not in role_names:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator
