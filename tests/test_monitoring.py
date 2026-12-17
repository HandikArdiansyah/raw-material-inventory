from datetime import timedelta
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import GoodsIssue, GoodsReceipt, Material
from app.services.dashboard_service import dashboard_data
from app.services.inventory_service import stock_status
from app.utils.timeutil import now_wib
from conftest import login, make_user
from tests.test_transactions import env, issue, lines, receipt, switch  # noqa: F401  (fixture env dipakai ulang)


def recent():
    return (now_wib() - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M")


@pytest.mark.parametrize("stock,expected", [(0, "Out of Stock"), (50, "Low Stock"), (100, "Low Stock"),
                                            (101, "Normal"), (Decimal("100.01"), "Normal")])
def test_stock_status_rules(stock, expected):  # AC-17 (minimum = 100)
    assert stock_status(Decimal(stock), Decimal(100)) == expected


def test_monitoring_status_filter_and_card(env, client):
    switch(client, "boss")
    client.post("/incoming/new", data={"receipt_date": recent(), "action": "confirm",
                                       **lines((env["m1"], 1000), (env["m2"], 100))})       # OPENING
    switch(client, "gudang")
    issue(client, env, (env["m1"], 200), (env["m2"], 100), action="confirm", issue_date=recent())
    switch(client, "mgr")
    page = lambda qs: client.get("/stock/" + qs).get_data(as_text=True)
    assert "Out of Stock" in page("?status=out") and "RM002" in page("?status=out") and "RM001" not in page("?status=out")
    assert "RM001" in page("?status=normal") and "RM002" not in page("?status=normal")
    assert "RM001" not in page("?status=low")
    assert "RM001" in page("?q=rubber") and "RM002" not in page("?q=rubber")
    card = client.get(f"/stock/{env['m1']}").get_data(as_text=True)
    assert "800" in card and "1.000" in card and "GI-" in card and "GR-" in card


def test_card_shows_cancel_reversal_and_balance(env, client):
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm", receipt_date=recent())
    issue(client, env, (env["m1"], 200), action="confirm", issue_date=recent())
    i = GoodsIssue.query.one()
    switch(client, "boss")
    client.post(f"/outgoing/{i.id}/cancel", data={"reason": "Salah"})
    card = client.get(f"/stock/{env['m1']}").get_data(as_text=True)
    assert "Pembatalan barang keluar" in card and card.count("<td>500</td>") >= 2  # saldo akhir kembali 500


def test_history_visibility_by_role(env, client):
    switch(client, "boss")
    client.post("/incoming/new", data={"receipt_date": recent(), "action": "confirm", **lines((env["m1"], 100))})
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 50), action="confirm", receipt_date=recent())
    receipt(client, env, (env["m1"], 7), receipt_date=recent())  # draft
    issue(client, env, (env["m1"], 10), action="confirm", issue_date=recent())
    count = lambda: client.get("/history/").get_data(as_text=True)
    wh = count()
    assert wh.count("<td>GR-") == 2 and wh.count("<td>GI-") == 1 and "Stok Awal" not in wh
    switch(client, "beli")
    pr = count()
    assert pr.count("<td>GR-") == 1 and "<td>GI-" not in pr and "Stok Awal" not in pr   # hanya penerimaan non-draft
    switch(client, "mgr")
    mg = count()
    assert mg.count("<td>GR-") == 3 and mg.count("<td>GI-") == 1 and "Stok Awal" in mg
    assert client.get(f"/history/?material={env['m2']}").get_data(as_text=True).count("<td>GR-") == 0
    assert client.get("/history/?kind=ISSUE").get_data(as_text=True).count("<td>GR-") == 0


def test_activity_log_access(env, client):
    for user, code in (("gudang", 403), ("beli", 403), ("mgr", 200), ("boss", 200)):
        switch(client, user)
        assert client.get("/activity/").status_code == code
    page = client.get("/activity/?action=LOGIN").get_data(as_text=True)
    assert "LOGIN" in page and "Login boss" in page


def test_dashboard_numbers(env, client):  # AC-18
    switch(client, "boss")
    client.post("/incoming/new", data={"receipt_date": recent(), "action": "confirm",
                                       **lines((env["m1"], 1000), (env["m2"], 50))})          # OPENING: bukan arus masuk
    switch(client, "gudang")
    receipt(client, env, (env["m1"], 500), action="confirm", receipt_date=recent())
    receipt(client, env, (env["m1"], 99), receipt_date=recent())                                # draft tidak dihitung
    issue(client, env, (env["m1"], 300), action="confirm", issue_date=recent())
    issue(client, env, (env["m1"], 100), action="confirm", issue_date=recent())
    i = GoodsIssue.query.filter_by(status="CONFIRMED").order_by(GoodsIssue.id.desc()).first()
    switch(client, "boss")
    client.post(f"/outgoing/{i.id}/cancel", data={"reason": "Salah"})                           # batal: tidak dihitung
    d = dashboard_data("Administrator")
    assert d["total_material"] == 2
    assert d["stock_text"] == "1.250 Kg"          # 1000+50+500-300 ; hanya satu satuan
    assert (d["low"], d["out"]) == (1, 0)         # RM002: 50 <= 100
    assert (d["in_count"], d["in_text"]) == (1, "500 Kg")
    assert (d["out_count"], d["out_text"]) == (1, "300 Kg")
    units = d["chart"]["units"]["Kg"]
    assert units["in"][-1] == 500 and units["out"][-1] == 300
    assert len(d["recent"]) == 3 and d["attention"][0]["code"] == "RM002"
    assert dashboard_data("Procurement Staff")["show_out"] is False
    assert dashboard_data("Procurement Staff")["out_text"] == "0"


@pytest.mark.parametrize("user", ["boss", "gudang", "beli", "mgr"])
def test_dashboard_and_pages_render_per_role(env, client, user):
    switch(client, user)
    for url in ("/", "/stock/", f"/stock/{env['m1']}", "/history/"):
        assert client.get(url).status_code == 200
    html = client.get("/").get_data(as_text=True)
    assert ("Barang Keluar bulan" in html) == (user != "beli")
