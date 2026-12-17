from app.config import TestConfig
from app import create_app
from app.extensions import db
from app.models import ActivityLog, Role, User
from app.utils.decorators import roles_required
from conftest import login, make_user
from seed import seed_all


def test_seed_idempotent(app):
    seed_all("Admin12345")
    assert Role.query.count() == 4
    assert User.query.count() == 1


def test_login_by_username_and_email(client):
    make_user("Manager", "mira")
    assert login(client, "mira").status_code == 302
    client.post("/logout")
    assert login(client, "MIRA@test.local").status_code == 302  # email, tidak peka huruf besar


def test_wrong_password_generic_and_logged(client):
    make_user("Manager", "mira")
    r = login(client, "mira", "salah-banget")
    assert r.status_code == 200 and "Username/email atau password salah" in r.get_data(as_text=True)
    assert ActivityLog.query.filter_by(action="LOGIN_FAILED").count() == 1


def test_inactive_user_rejected(client):
    make_user("Manager", "mira", active=False)
    r = login(client, "mira")
    assert r.status_code == 200 and "Username/email atau password salah" in r.get_data(as_text=True)


def test_roles_required_403(app, client):
    @app.route("/_admin_only")
    @roles_required("Administrator")
    def admin_only():
        return "ok"

    make_user("Warehouse Staff", "gudang")
    login(client, "gudang")
    assert client.get("/_admin_only").status_code == 403
    client.post("/logout")
    make_user("Administrator", "boss")
    login(client, "boss")
    assert client.get("/_admin_only").status_code == 200


def test_initial_admin_forced_to_change_password(client):
    login(client, "admin", "Admin12345")
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/profile/password")
    r = client.post("/profile/password", data={"current_password": "Admin12345",
                    "new_password": "PasswordBaru1", "confirm_password": "PasswordBaru1"})
    assert r.status_code == 302
    assert client.get("/").status_code == 200


def test_short_password_rejected(client):
    make_user("Manager", "mira")
    login(client, "mira")
    r = client.post("/profile/password", data={"current_password": "Rahasia123",
                    "new_password": "pendek", "confirm_password": "pendek"})
    assert "minimal 8 karakter" in r.get_data(as_text=True)


def test_dashboard_requires_login(client):
    r = client.get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_csrf_enforced():
    class CsrfConfig(TestConfig):
        WTF_CSRF_ENABLED = True

    app = create_app(CsrfConfig)
    with app.app_context():
        db.create_all()
        r = app.test_client().post("/login", data={"identifier": "admin", "password": "x"})
        assert r.status_code == 400
        db.drop_all()
