import re
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import (ActivityLog, Category, Department, GoodsIssue, GoodsReceipt, Material, StockMovement,
                        Supplier, Unit)
from app.services.inventory_service import current_stock
from conftest import login, make_user


@pytest.fixture
def env(app, client):
    cat, unit = Category.query.first(), Unit.query.filter_by(unit_symbol="Kg").one()
    mats = [Material(material_code=c, material_name=n, category_id=cat.id, unit_id=unit.id, minimum_stock=100)
            for c, n in (("RM001", "Natural Rubber"), ("RM002", "Sulfur"))]
    db.session.add_all(mats + [Supplier(supplier_code="SUP1", supplier_name="PT Karet")])
    db.session.commit()
    for role, name in (("Warehouse Staff", "gudang"), ("Administrator", "boss"), ("Manager", "mgr"),
                       ("Procurement Staff", "beli")):
        make_user(role, name)
    return {"m1": mats[0].id, "m2": mats[1].id, "sup": Supplier.query.one().id, "dept": Department.query.first().id}


def switch(client, username):
    client.post("/logout")
    login(client, username)


def lines(*rows):
    """rows: (material_id, qty[, batch]) -> data form berulang."""
    return {"material_id": [str(r[0]) for r in rows], "quantity": [str(r[1]) for r in rows],
            "batch_number": [r[2] if len(r) > 2 else "" for r in rows]}


def receipt(client, env, *rows, action="draft", **kw):
    data = {"receipt_date": "2020-01-15T08:00", "supplier_id": env["sup"], "action": action, **lines(*rows), **kw}
    return client.post("/incoming/new", data=data)


def issue(client, env, *rows, action="draft", **kw):
    data = {"issue_date": "2020-01-16T08:00", "department_id": env["dept"], "action": action, **lines(*rows), **kw}
    return client.post("/outgoing/new", data=data)


def stock(mid):
    return current_stock(mid)


def test_draft_then_confirm_receipt(env, client):  # AC-07, AC-08
    switch(client, "gudang")
    assert receipt(client, env, (env["m1"], 500, "B-1")).status_code == 302
    r = GoodsReceipt.query.one()
    assert re.fullmatch(r"GR-\d{8}-0001", r.receipt_number) and r.status == "DRAFT"
    assert StockMovement.query.count() == 0 and stock(env["m1"]) == 0
    client.post(f"/incoming/{r.id}/confirm")
    r = db.session.get(GoodsReceipt, r.id)
    assert r.status == "CONFIRMED" and stock(env["m1"]) == 500
    mv = StockMovement.query.one()
    assert (mv.movement_type, mv.reference_type, mv.batch_number) == ("IN", "GOODS_RECEIPT", "B-1")
    assert ActivityLog.query.filter_by(action="CONFIRM").count() == 1


def test_issue_exceeding_stock_rejected(env, client):  # AC-09
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm")
    r = issue(client, env, (env["m1"], 600), action="confirm")
    assert r.status_code == 302
    i = GoodsIssue.query.one()
    assert i.status == "DRAFT" and stock(env["m1"]) == 500
    page = client.get(f"/outgoing/{i.id}").get_data(as_text=True)
    assert "Natural Rubber" in page and "tersedia 500" in page


def test_second_issue_cannot_make_stock_negative(env, client):  # AC-10 (versi berurutan)
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm")
    issue(client, env, (env["m1"], 300), action="confirm")
    issue(client, env, (env["m1"], 300), action="confirm")
    assert sorted(i.status for i in GoodsIssue.query) == ["CONFIRMED", "DRAFT"]
    assert stock(env["m1"]) == 200


def test_issue_checks_total_per_material_across_batches(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm")
    issue(client, env, (env["m1"], 300, "A"), (env["m1"], 300, "B"), action="confirm")
    assert GoodsIssue.query.one().status == "DRAFT" and stock(env["m1"]) == 500


@pytest.mark.parametrize("qty", ["0", "-5", "abc", "1.999"])
def test_invalid_quantity_rejected(env, client, qty):  # AC-11
    switch(client, "gudang")
    assert receipt(client, env, (env["m1"], qty)).status_code == 200
    assert GoodsReceipt.query.count() == 0


def test_duplicate_material_batch_and_missing_lines_rejected(env, client):
    switch(client, "gudang")
    assert receipt(client, env, (env["m1"], 5, "A"), (env["m1"], 7, "A")).status_code == 200
    assert client.post("/incoming/new", data={"receipt_date": "2020-01-15T08:00", "supplier_id": env["sup"]}).status_code == 200
    assert GoodsReceipt.query.count() == 0


def test_future_date_and_missing_supplier_rejected(env, client):
    switch(client, "gudang")
    assert receipt(client, env, (env["m1"], 5), receipt_date="2999-01-01T08:00").status_code == 200
    assert receipt(client, env, (env["m1"], 5), supplier_id=0).status_code == 200
    assert GoodsReceipt.query.count() == 0


def test_confirmed_cannot_be_edited_or_deleted(env, client):  # AC-12
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 10), action="confirm")
    r = GoodsReceipt.query.one()
    assert client.get(f"/incoming/{r.id}/edit").status_code == 403
    assert client.post(f"/incoming/{r.id}/delete").status_code == 403
    assert client.post(f"/incoming/{r.id}/confirm").status_code == 403


def test_draft_edit_and_delete_number_not_reused(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 10))
    receipt(client, env, (env["m1"], 20))
    second = GoodsReceipt.query.filter(GoodsReceipt.receipt_number.like("%0002")).one()
    client.post(f"/incoming/{second.id}/edit", data={"receipt_date": "2020-01-15T08:00", "supplier_id": env["sup"],
                **lines((env["m2"], 99))})
    assert db.session.get(GoodsReceipt, second.id).details[0].quantity == Decimal("99")
    client.post(f"/incoming/{second.id}/delete")
    receipt(client, env, (env["m1"], 30))
    assert sorted(r.receipt_number[-4:] for r in GoodsReceipt.query) == ["0001", "0003"]


def test_admin_cancels_issue_restores_stock(env, client):  # AC-13
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm")
    issue(client, env, (env["m1"], 200), action="confirm")
    i = GoodsIssue.query.one()
    assert stock(env["m1"]) == 300
    switch(client, "boss")
    client.post(f"/outgoing/{i.id}/cancel", data={"reason": ""})  # alasan wajib
    assert db.session.get(GoodsIssue, i.id).status == "CONFIRMED"
    client.post(f"/outgoing/{i.id}/cancel", data={"reason": "Salah input"})
    i = db.session.get(GoodsIssue, i.id)
    assert i.status == "CANCELLED" and i.cancel_reason == "Salah input" and stock(env["m1"]) == 500
    assert StockMovement.query.filter_by(reference_type="ISSUE_CANCEL", movement_type="IN").count() == 1
    assert StockMovement.query.count() == 3  # movement asli tidak diubah/dihapus


def test_cancel_receipt_rejected_when_stock_used(env, client):  # AC-14
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm")
    issue(client, env, (env["m1"], 400), action="confirm")
    r = GoodsReceipt.query.one()
    switch(client, "boss")
    client.post(f"/incoming/{r.id}/cancel", data={"reason": "Salah"})
    assert db.session.get(GoodsReceipt, r.id).status == "CONFIRMED" and stock(env["m1"]) == 100


def test_cancel_receipt_ok_when_stock_available(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm")
    r = GoodsReceipt.query.one()
    switch(client, "boss")
    client.post(f"/incoming/{r.id}/cancel", data={"reason": "Duplikat"})
    assert db.session.get(GoodsReceipt, r.id).status == "CANCELLED" and stock(env["m1"]) == 0
    assert ActivityLog.query.filter_by(action="CANCEL").count() == 1


def test_warehouse_cannot_cancel(env, client):  # AC-15
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 5), action="confirm")
    r = GoodsReceipt.query.one()
    assert client.post(f"/incoming/{r.id}/cancel", data={"reason": "x"}).status_code == 403


def test_opening_by_admin_only_without_supplier(env, client):  # AC-16
    switch(client, "boss")
    data = {"receipt_date": "2020-01-01T08:00", "action": "confirm", **lines((env["m1"], 1000))}
    assert client.post("/incoming/new", data=data).status_code == 302
    r = GoodsReceipt.query.one()
    assert r.receipt_type == "OPENING" and r.supplier_id is None and r.status == "CONFIRMED"
    assert stock(env["m1"]) == 1000
    switch(client, "gudang")
    assert client.get(f"/incoming/{r.id}").status_code == 403  # WH tidak melihat OPENING
    assert "OPENING" not in client.get("/incoming/").get_data(as_text=True)


def test_admin_cannot_create_or_confirm_purchase(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 5))
    r = GoodsReceipt.query.one()
    switch(client, "boss")
    assert client.post(f"/incoming/{r.id}/confirm").status_code == 403


def test_visibility_by_role(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 5))                       # draft
    receipt(client, env, (env["m1"], 7), action="confirm")     # confirmed
    switch(client, "beli")
    page = client.get("/incoming/").get_data(as_text=True)
    assert page.count("<td>GR-") == 1                              # Procurement tidak melihat draft
    assert client.get("/outgoing/").status_code == 403
    switch(client, "mgr")
    assert client.get("/incoming/").get_data(as_text=True).count("<td>GR-") == 2
    assert client.get("/outgoing/").status_code == 200
    assert client.get("/incoming/new").status_code == 403


def test_inactive_material_not_selectable_and_blocked_at_confirm(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 50))
    r = GoodsReceipt.query.one()
    db.session.get(Material, env["m1"]).is_active = False
    db.session.commit()
    client.post(f"/incoming/{r.id}/confirm")
    assert db.session.get(GoodsReceipt, r.id).status == "DRAFT"
    assert receipt(client, env, (env["m1"], 5)).status_code == 200
    assert GoodsReceipt.query.count() == 1
