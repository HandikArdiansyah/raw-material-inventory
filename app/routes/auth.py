from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, or_

from app.extensions import db
from app.forms.master import ProfileForm
from app.forms.auth import ChangePasswordForm, LoginForm
from app.models.user import User
from app.services.log_service import log_activity

bp = Blueprint("auth", __name__)


def _safe_next(target):
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    form = LoginForm()
    if form.validate_on_submit():
        ident = form.identifier.data.strip().lower()
        user = User.query.filter(or_(func.lower(User.username) == ident,
                                     func.lower(User.email) == ident)).first()
        if user and user.is_active and user.check_password(form.password.data):
            login_user(user)
            session.permanent = True
            log_activity("LOGIN", "user", user.id, f"Login {user.username}", user_id=user.id)
            db.session.commit()
            return redirect(_safe_next(request.args.get("next")) or url_for("dashboard.index"))
        uid = user.id if user else None
        log_activity("LOGIN_FAILED", "user", uid, f"Login gagal untuk '{ident[:50]}'", user_id=uid)
        db.session.commit()
        flash("Username/email atau password salah.", "danger")  # pesan umum
    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    log_activity("LOGOUT", "user", current_user.id, f"Logout {current_user.username}")
    db.session.commit()
    logout_user()
    return redirect(url_for("auth.login"))


@bp.route("/profile/password", methods=["GET", "POST"])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        if not current_user.check_password(form.current_password.data):
            flash("Password saat ini salah.", "danger")
        else:
            current_user.set_password(form.new_password.data)
            current_user.must_change_password = False
            log_activity("UPDATE", "user", current_user.id, "Ubah password sendiri")
            db.session.commit()
            flash("Password berhasil diubah.", "success")
            return redirect(url_for("dashboard.index"))
    return render_template("auth/password.html", form=form)


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    form = ProfileForm(obj=current_user, obj_id=current_user.id)
    if form.validate_on_submit():
        form.populate_obj(current_user)
        log_activity("UPDATE", "user", current_user.id, "Ubah profil sendiri")
        db.session.commit()
        flash("Profil berhasil diperbarui.", "success")
        return redirect(url_for("auth.profile"))
    return render_template("crud/form.html", title="Profil Saya", form=form, back=url_for("dashboard.index"),
                           readonly=(), extra_link=(url_for("auth.change_password"), "Ubah password"))
