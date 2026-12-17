import time
from datetime import timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import ActivityLog, GoodsReceipt, Material, StockMovement
from app.services.dashboard_service import dashboard_data
from app.services.inventory_service import current_stock, stock_status
from app.utils.timeutil import now_wib
from conftest import build_app, login, make_user
from seed import DEMO_PASSWORD, seed_demo
from tests.test_monitoring import recent
from tests.test_transactions import env, issue, lines, receipt, switch  # noqa: F401


def rows(client, url, marker="<td>GR-"):
    return client.get(url).get_data(as_text=True).count(marker)


def test_reports_access_control(env, client):
    for user, code in (("gudang", 403), ("beli", 403), ("mgr", 200), ("boss", 200)):
        switch(client, user)
        assert client.get("/reports/").status_code == code
        assert client.get("/reports/stock").status_code == code
    assert client.get("/reports/tidak-ada").status_code == 404


def test_incoming_report_only_confirmed_and_filters(env, client):  # AC-19
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500, "B-1"), action="confirm", receipt_date=recent())      # dihitung
    receipt(client, env, (env["m2"], 70), action="confirm", receipt_date=recent())              # akan dibatalkan
    receipt(client, env, (env["m1"], 9), receipt_date=recent())                                 # draft
    cancelled = GoodsReceipt.query.filter_by(status="CONFIRMED").order_by(GoodsReceipt.id.desc()).first()
    switch(client, "boss")
    client.post(f"/incoming/{cancelled.id}/cancel", data={"reason": "Salah catat"})
    switch(client, "mgr")
    assert rows(client, "/reports/incoming") == 1
    assert rows(client, f"/reports/incoming?material={env['m2']}") == 0
    assert rows(client, "/reports/incoming?q=B-1") == 1                         # cari batch
    assert rows(client, "/reports/incoming?date_from=2999-01-01") == 0
    today = now_wib().date().isoformat()
    assert rows(client, f"/reports/incoming?date_from={today}&date_to={today}") == 1
    assert rows(client, f"/reports/incoming?category={Material.query.first().category_id}") == 1


def test_outgoing_movement_and_low_stock_reports(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), (env["m2"], 300), action="confirm", receipt_date=recent())
    issue(client, env, (env["m1"], 450), action="confirm", issue_date=recent())
    switch(client, "mgr")
    assert rows(client, "/reports/outgoing", "<td>GI-") == 1
    mv = rows(client, "/reports/movements", "<td>Barang")
    assert mv == 3                                              # 2 IN + 1 OUT
    low = client.get("/reports/low-stock").get_data(as_text=True)
    assert "<td>RM001</td>" in low and "<td>RM002</td>" not in low and "Low Stock" in low   # RM001: 50 <= min 100; RM002: 300 normal
    assert "<td>RM002</td>" in client.get("/reports/stock").get_data(as_text=True)


def test_movements_report_includes_reversal(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 100), action="confirm", receipt_date=recent())
    r = GoodsReceipt.query.one()
    switch(client, "boss")
    client.post(f"/incoming/{r.id}/cancel", data={"reason": "Duplikat"})
    page = client.get("/reports/movements").get_data(as_text=True)
    assert "Pembatalan barang masuk" in page and page.count("<td>GR-") == 2
    assert rows(client, "/reports/incoming") == 0               # dokumen batal tidak dihitung


def test_excel_export(env, client):  # AC-20
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500, "B-1"), action="confirm", receipt_date=recent())
    switch(client, "mgr")
    r = client.get("/reports/incoming?export=xlsx")
    assert r.status_code == 200 and "spreadsheetml" in r.content_type
    assert "laporan-incoming-" in r.headers["Content-Disposition"]
    ws = load_workbook(BytesIO(r.data)).active
    header = [c.value for c in ws[5]]
    assert header == ["No. transaksi", "Tanggal", "Tipe", "Supplier", "Material", "Batch", "Jumlah", "Satuan", "Pencatat"]
    data = [c.value for c in ws[6]]
    assert data[0].startswith("GR-") and data[6] == 500 and data[7] == "Kg" and data[5] == "B-1"
    assert load_workbook(BytesIO(client.get("/reports/stock?export=xlsx").data)).active["A1"].value == "Laporan Stok Bahan Baku"


def test_print_view(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 5), action="confirm", receipt_date=recent())
    switch(client, "mgr")
    page = client.get("/reports/incoming?print=1").get_data(as_text=True)
    assert "Cetak / Simpan PDF" in page and "<td>GR-" in page and "sidebar" not in page


def test_activity_logged_with_user_and_time(env, client):  # AC-21
    switch(client, "boss")
    m = db.session.get(Material, env["m1"])
    client.post(f"/materials/{m.id}/edit", data={"material_code": m.material_code, "material_name": "Renamed",
                "category_id": m.category_id, "unit_id": m.unit_id, "minimum_stock": "100"})
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 10), action="confirm", receipt_date=recent())
    switch(client, "boss")
    client.post(f"/incoming/{GoodsReceipt.query.one().id}/cancel", data={"reason": "Tes"})
    logs = ActivityLog.query.all()
    assert {"CREATE", "UPDATE", "CONFIRM", "CANCEL", "LOGIN"} <= {l.action for l in logs}
    assert all(l.user_id and l.created_at for l in logs)


def test_session_expires_after_idle(app):  # AC-23 (batas 30 menit dipersingkat jadi 1 detik)
    class Short(TestConfig):
        PERMANENT_SESSION_LIFETIME = timedelta(seconds=1)

    short = build_app(Short)
    with short.app_context():
        db.create_all()
        from seed import seed_all
        seed_all("Admin12345")
        make_user("Manager", "mira")
        c = short.test_client()
        login(c, "mira")
        assert c.get("/").status_code == 200
        time.sleep(1.6)
        r = c.get("/")
        assert r.status_code == 302 and "/login" in r.headers["Location"]
        db.session.remove()
        db.drop_all()


def test_demo_seed(app, client):
    assert seed_demo() is True and seed_demo() is False        # idempoten
    levels = {m.material_code: current_stock(m.id) for m in Material.query}
    assert (levels["RM001"], levels["RM004"], levels["RM006"], levels["RM005"]) == (1500, 80, 0, 400)
    statuses = {m.material_code: stock_status(levels[m.material_code], m.minimum_stock) for m in Material.query}
    assert statuses["RM004"] == "Low Stock" and statuses["RM006"] == "Out of Stock" and statuses["RM001"] == "Normal"
    d = dashboard_data("Administrator")
    assert (d["low"], d["out"], len(d["chart"]["order"])) == (1, 1, 2)    # dua satuan: Kg & Liter
    assert StockMovement.query.filter(StockMovement.quantity <= 0).count() == 0
    login(client, "manager1", DEMO_PASSWORD)
    assert client.get("/reports/low-stock").status_code == 200
