import pytest

from app.extensions import db
from app.models import ActivityLog, Category, Material, StockMovement, Supplier, Unit, User
from app.utils.timeutil import now_wib
from conftest import login, make_user


@pytest.fixture
def admin(app, client):
    make_user("Administrator", "boss")
    login(client, "boss")
    return client


def new_material(code="RM001", **kw):
    cat, unit = Category.query.filter_by(category_name="Rubber").one(), Unit.query.filter_by(unit_symbol="Kg").one()
    m = Material(material_code=code, material_name="Natural Rubber", category_id=cat.id, unit_id=unit.id,
                 minimum_stock=500, **kw)
    db.session.add(m)
    db.session.commit()
    return m


def material_form(code="RM002", **kw):
    data = {"material_code": code, "material_name": "Sulfur", "category_id": Category.query.first().id,
            "unit_id": Unit.query.first().id, "minimum_stock": "100", "description": ""}
    data.update(kw)
    return data


def test_warehouse_can_view_but_not_manage(app, client):
    make_user("Warehouse Staff", "gudang")
    login(client, "gudang")
    assert client.get("/materials/").status_code == 200
    assert client.get("/materials/new").status_code == 403
    assert client.get("/users/").status_code == 403
    assert client.post("/categories/new", data={"category_name": "X"}).status_code == 403


def test_create_material_and_duplicate_code_rejected(admin):
    assert admin.post("/materials/new", data=material_form("rm002")).status_code == 302
    assert Material.query.filter_by(material_code="RM002").count() == 1  # kode otomatis huruf besar
    r = admin.post("/materials/new", data=material_form("RM002"))
    assert r.status_code == 200 and "sudah digunakan" in r.get_data(as_text=True)
    assert ActivityLog.query.filter_by(action="CREATE", entity_type="material").count() == 1


def test_material_validation(admin):
    assert admin.post("/materials/new", data=material_form(minimum_stock="-1")).status_code == 200
    assert admin.post("/materials/new", data=material_form(minimum_stock="1.999")).status_code == 200
    assert Material.query.count() == 0


def test_unit_and_code_locked_after_transaction(admin):
    m = new_material()
    liter = Unit.query.filter_by(unit_symbol="Liter").one()
    db.session.add(StockMovement(material_id=m.id, movement_type="IN", reference_type="GOODS_RECEIPT", reference_id=1,
                                 quantity=10, movement_date=now_wib(), created_by=User.query.first().id))
    db.session.commit()
    r = admin.post(f"/materials/{m.id}/edit", data=material_form("RM001", unit_id=liter.id))
    assert "tidak dapat diubah" in r.get_data(as_text=True) or r.status_code == 200
    assert db.session.get(Material, m.id).unit_id != liter.id
    r = admin.post(f"/materials/{m.id}/edit", data=material_form("RM001", unit_id=m.unit_id, material_name="Renamed"))
    assert r.status_code == 302 and db.session.get(Material, m.id).material_name == "Renamed"


def test_inactive_category_not_selectable(admin):
    cat = Category.query.filter_by(category_name="Oil").one()
    assert admin.post(f"/categories/{cat.id}/toggle").status_code == 302
    r = admin.post("/materials/new", data=material_form(category_id=cat.id))
    assert r.status_code == 200 and Material.query.count() == 0


def test_toggle_is_post_only_and_logged(admin):
    m = new_material()
    assert admin.get(f"/materials/{m.id}/toggle").status_code == 405
    admin.post(f"/materials/{m.id}/toggle")
    assert db.session.get(Material, m.id).is_active is False
    assert ActivityLog.query.filter_by(action="DEACTIVATE").count() == 1


def test_procurement_manages_suppliers_not_materials(app, client):
    make_user("Procurement Staff", "beli")
    login(client, "beli")
    r = client.post("/suppliers/new", data={"supplier_code": "sup1", "supplier_name": "PT Karet", "email": "a@b.co"})
    assert r.status_code == 302 and Supplier.query.one().supplier_code == "SUP1"
    assert client.get(f"/suppliers/{Supplier.query.one().id}/receipts").status_code == 200
    assert client.get("/materials/new").status_code == 403


def test_user_management_rules(admin):
    role_id = User.query.first().role_id
    ok = {"full_name": "Budi", "username": "budi", "email": "budi@x.co", "role_id": role_id, "password": "Rahasia123"}
    assert admin.post("/users/new", data=ok).status_code == 302
    assert admin.post("/users/new", data=ok).status_code == 200  # duplikat username/email
    assert admin.post("/users/new", data={**ok, "username": "b2", "email": "b2@x.co", "password": "pendek"}).status_code == 200
    budi = User.query.filter_by(username="budi").one()
    assert budi.password_hash != "Rahasia123" and budi.check_password("Rahasia123")
    boss = User.query.filter_by(username="boss").one()
    admin.post(f"/users/{boss.id}/toggle")  # tidak boleh menonaktifkan diri sendiri
    assert db.session.get(User, boss.id).is_active
    admin.post(f"/users/{budi.id}/toggle")
    assert not db.session.get(User, budi.id).is_active
    admin.post("/logout")
    r = login(admin, "budi", "Rahasia123")  # akun nonaktif tidak bisa login
    assert r.status_code == 200 and "salah" in r.get_data(as_text=True)


def test_edit_user_keeps_password_when_blank_and_blocks_self_role_change(admin):
    boss = User.query.filter_by(username="boss").one()
    other_role = User.query.filter(User.role_id != boss.role_id).first() or None
    from app.models import Role
    wh = Role.query.filter_by(role_name="Warehouse Staff").one()
    admin.post(f"/users/{boss.id}/edit", data={"full_name": "Boss Baru", "username": "boss", "email": "boss@test.local",
                                               "role_id": wh.id, "password": ""})
    boss = db.session.get(User, boss.id)
    assert boss.role_id != wh.id and boss.full_name != "Boss Baru"
    admin.post(f"/users/{boss.id}/edit", data={"full_name": "Boss Baru", "username": "boss", "email": "boss@test.local",
                                               "role_id": boss.role_id, "password": ""})
    boss = db.session.get(User, boss.id)
    assert boss.full_name == "Boss Baru" and boss.check_password("Rahasia123")


def test_profile_update(admin):
    r = admin.post("/profile", data={"full_name": "Nama Baru", "email": "baru@test.local"})
    assert r.status_code == 302 and User.query.filter_by(username="boss").one().full_name == "Nama Baru"


def test_only_password_fields_are_masked(admin):
    """Regresi: widget input_type tidak boleh bocor ke kolom teks lain."""
    page = admin.get("/users/new").get_data(as_text=True)
    assert page.count('type="password"') == 1
    for url in ("/materials/new", "/suppliers/new", "/incoming/new"):
        assert 'type="password"' not in admin.get(url).get_data(as_text=True)
    assert 'type="text"' in admin.get("/users/new").get_data(as_text=True)
