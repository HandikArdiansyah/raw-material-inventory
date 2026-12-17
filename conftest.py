import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Role, User
from seed import seed_all


def build_app(config=TestConfig):
    """App untuk test: cache current_user direset tiap request (app context test dipakai bersama)."""
    from flask import g
    app = create_app(config)
    app.before_request_funcs.setdefault(None, []).insert(0, lambda: (g.pop("_login_user", None), None)[1])
    return app


@pytest.fixture
def app():
    app = build_app()
    with app.app_context():
        db.create_all()
        seed_all(admin_password="Admin12345")
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(role_name, username, password="Rahasia123", active=True, must_change=False):
    user = User(role_id=Role.query.filter_by(role_name=role_name).one().id, full_name=username.title(),
                username=username, email=f"{username}@test.local", is_active=active,
                must_change_password=must_change)
    user.set_password(password)
    db.session.add(user)
    db.session.commit()
    return user


def login(client, identifier, password="Rahasia123"):
    return client.post("/login", data={"identifier": identifier, "password": password})
