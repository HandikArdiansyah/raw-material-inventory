from flask import Blueprint, render_template
from flask_login import current_user, login_required

from app.services.dashboard_service import dashboard_data
from app.services.history_service import KIND_LABELS

bp = Blueprint("dashboard", __name__)


@bp.route("/")
@login_required
def index():
    return render_template("dashboard/index.html", d=dashboard_data(current_user.role.role_name), kinds=KIND_LABELS)
