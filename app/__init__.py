from flask import Flask, redirect, render_template, request, url_for
from flask_login import current_user

from app.config import Config
from app.extensions import csrf, db, login_manager, migrate
from app.menu import visible_menu
from app.utils.timeutil import fmt_dt


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    if app.config.get("SECRET_KEY") == "dev-only-change-me" and not app.debug and not app.testing:
        import os
        if os.getenv("FLASK_ENV") == "production":
            raise RuntimeError("SECRET_KEY wajib diisi di .env untuk produksi.")

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Silakan login terlebih dahulu."
    login_manager.login_message_category = "warning"

    from app import models  # noqa: F401  (daftarkan model untuk migrasi)
    from app.models.user import User

    @login_manager.user_loader
    def load_user(user_id):
        user = db.session.get(User, int(user_id))
        return user if user and user.is_active else None  # akun nonaktif langsung kehilangan sesi

    from app.routes import (activity, auth, categories, dashboard, departments, history, incoming, materials, outgoing,
                            reports, stock, suppliers, units, users)
    for module in (auth, dashboard, categories, units, departments, materials, suppliers, users, incoming, outgoing, stock, history, activity, reports):
        app.register_blueprint(module.bp)

    app.jinja_env.filters["dt"] = fmt_dt

    @app.context_processor
    def inject_menu():
        if current_user.is_authenticated:
            return {"menu": visible_menu(current_user.role.role_name, app.view_functions)}
        return {"menu": []}

    @app.before_request
    def force_password_change():
        if (current_user.is_authenticated and current_user.must_change_password
                and request.endpoint not in {"auth.change_password", "auth.logout", "static"}):
            return redirect(url_for("auth.change_password"))

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    return app
