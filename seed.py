"""Data awal RMIMS. Idempoten: aman dijalankan berulang. Jalankan setelah `flask db upgrade`."""
import os
import sys

from app.extensions import db
from app.models import Category, Department, Role, Unit, User

ROLES = [
    ("Administrator", "Mengelola konfigurasi, master data, dan pengguna"),
    ("Warehouse Staff", "Mencatat barang masuk dan keluar"),
    ("Procurement Staff", "Mengelola supplier dan melihat penerimaan"),
    ("Manager", "Memantau persediaan dan aktivitas gudang"),
]
UNITS = [("Kilogram", "Kg"), ("Liter", "Liter"), ("Meter", "Meter"), ("Pieces", "Pcs")]
CATEGORIES = ["Rubber", "Filler", "Chemical", "Oil", "Textile", "Reinforcement"]
DEPARTMENTS = ["Mixing", "Extrusion", "Calendering", "Bead", "Tire Building", "Curing"]


def _get_or_create(model, lookup, **extra):
    obj = model.query.filter_by(**lookup).first()
    if not obj:
        obj = model(**lookup, **extra)
        db.session.add(obj)
    return obj


def seed_all(admin_password, admin_email="admin@rmims.local"):
    for name, desc in ROLES:
        _get_or_create(Role, {"role_name": name}, description=desc)
    for name, symbol in UNITS:
        _get_or_create(Unit, {"unit_name": name}, unit_symbol=symbol)
    for name in CATEGORIES:
        _get_or_create(Category, {"category_name": name})
    for name in DEPARTMENTS:
        _get_or_create(Department, {"department_name": name})
    db.session.flush()
    if not User.query.filter_by(username="admin").first():
        admin = User(role_id=Role.query.filter_by(role_name="Administrator").one().id,
                     full_name="Administrator", username="admin", email=admin_email,
                     must_change_password=True)
        admin.set_password(admin_password)
        db.session.add(admin)
    db.session.commit()


DEMO_PASSWORD = "Demo12345"
DEMO_USERS = [("gudang1", "Petugas Gudang", "Warehouse Staff"), ("purchasing1", "Staf Purchasing", "Procurement Staff"),
              ("manager1", "Manager Produksi", "Manager")]
# (kode, nama, kategori, satuan, stok minimum)
DEMO_MATERIALS = [("RM001", "Natural Rubber", "Rubber", "Kg", 500), ("RM002", "Synthetic Rubber", "Rubber", "Kg", 300),
                  ("RM003", "Carbon Black", "Filler", "Kg", 400), ("RM004", "Sulfur", "Chemical", "Kg", 100),
                  ("RM005", "Process Oil", "Oil", "Liter", 150), ("RM006", "Silica", "Filler", "Kg", 200)]


def seed_demo():
    """Data simulasi (opsional). Hasil akhir: RM004 Low Stock, RM006 Out of Stock, sisanya Normal; dua satuan."""
    from datetime import timedelta

    from app.models import (Department, GoodsIssue, GoodsIssueDetail, GoodsReceipt, GoodsReceiptDetail, Material,
                            Supplier)
    from app.services.inventory_service import confirm_issue, confirm_receipt
    from app.services.numbering_service import create_document
    from app.utils.timeutil import now_wib

    if Material.query.filter_by(material_code="RM001").first():
        return False  # sudah pernah diisi
    admin = User.query.filter_by(username="admin").one()
    users = {}
    for username, full, role in DEMO_USERS:
        u = User(role_id=Role.query.filter_by(role_name=role).one().id, full_name=full, username=username,
                 email=f"{username}@demo.local")
        u.set_password(DEMO_PASSWORD)
        db.session.add(u)
        users[username] = u
    cats = {c.category_name: c.id for c in Category.query.all()}
    units = {u.unit_symbol: u.id for u in Unit.query.all()}
    mats = {}
    for code, name, cat, unit, minimum in DEMO_MATERIALS:
        m = Material(material_code=code, material_name=name, category_id=cats[cat], unit_id=units[unit], minimum_stock=minimum)
        db.session.add(m)
        mats[code] = m
    sups = {}
    for code, name in (("SUP001", "PT Karet Nusantara"), ("SUP002", "PT Kimia Mandiri")):
        sups[code] = Supplier(supplier_code=code, supplier_name=name, phone="021-5550000", email=f"{code.lower()}@demo.local")
        db.session.add(sups[code])
    db.session.commit()
    ids = {c: m.id for c, m in mats.items()}
    when = lambda days: now_wib() - timedelta(days=days, minutes=1)

    def receipt(kind, days, user, lines, supplier=None, ref=None):
        uid = user.id

        def build(number):
            r = GoodsReceipt(receipt_number=number, receipt_type=kind, status="DRAFT", created_by=uid, receipt_date=when(days),
                             supplier_id=sups[supplier].id if supplier else None, reference_number=ref)
            for code, qty, batch in lines:
                r.details.append(GoodsReceiptDetail(material_id=ids[code], quantity=qty, batch_number=batch))
            return r
        doc = create_document("GR", GoodsReceipt.receipt_number, "goods_receipt", build, uid)
        confirm_receipt(doc.id, uid)

    def issue(days, user, dept, lines, purpose=None):
        uid, dept_id = user.id, Department.query.filter_by(department_name=dept).one().id

        def build(number):
            i = GoodsIssue(issue_number=number, status="DRAFT", created_by=uid, issue_date=when(days), department_id=dept_id,
                           purpose=purpose)
            for code, qty in lines:
                i.details.append(GoodsIssueDetail(material_id=ids[code], quantity=qty))
            return i
        doc = create_document("GI", GoodsIssue.issue_number, "goods_issue", build, uid)
        confirm_issue(doc.id, uid)

    g = users["gudang1"]
    receipt("OPENING", 12, admin, [("RM001", 1000, None), ("RM002", 600, None), ("RM003", 700, None),
                                   ("RM004", 200, None), ("RM005", 300, None), ("RM006", 100, None)])
    receipt("PURCHASE", 9, g, [("RM001", 500, "NR-A")], "SUP001", "SJ-NR-0901")
    receipt("PURCHASE", 6, g, [("RM003", 150, "CB-01"), ("RM005", 200, "PO-07")], "SUP002", "SJ-KM-0612")
    issue(8, g, "Mixing", [("RM002", 100), ("RM004", 60)], "Order produksi PO-1001")
    issue(5, g, "Mixing", [("RM004", 60), ("RM006", 100)], "Order produksi PO-1002")
    issue(3, g, "Extrusion", [("RM005", 100), ("RM003", 50)], "Order produksi PO-1003")
    return True


if __name__ == "__main__":
    from app import create_app

    password = os.getenv("ADMIN_INITIAL_PASSWORD")
    if not password or len(password) < 8:
        sys.exit("Isi ADMIN_INITIAL_PASSWORD (min. 8 karakter) di .env terlebih dahulu.")
    with create_app().app_context():
        seed_all(password, os.getenv("ADMIN_EMAIL", "admin@rmims.local"))
        print("Seeding selesai. Login: admin (wajib ganti password saat login pertama).")
        if "--demo" in sys.argv:
            if seed_demo():
                print(f"Data demo dibuat. Akun demo (hanya untuk simulasi): gudang1 / purchasing1 / manager1, password {DEMO_PASSWORD}")
            else:
                print("Data demo sudah ada, dilewati.")
