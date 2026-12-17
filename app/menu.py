ADM, WH, PRC, MGR = "Administrator", "Warehouse Staff", "Procurement Staff", "Manager"
ALL = (ADM, WH, PRC, MGR)

# (seksi, [(label, endpoint, role yang boleh melihat)])
# Item otomatis muncul begitu route-nya dibuat di tahap berikutnya.
MENU = [
    ("Beranda", [("Dashboard", "dashboard.index", ALL)]),
    ("Pengelolaan Data", [
        ("Material", "materials.index", ALL),
        ("Kategori", "categories.index", ALL),
        ("Satuan", "units.index", ALL),
        ("Departemen", "departments.index", ALL),
        ("Supplier", "suppliers.index", ALL),
    ]),
    ("Transaksi", [
        ("Barang Masuk", "incoming.index", ALL),
        ("Barang Keluar", "outgoing.index", (ADM, WH, MGR)),
    ]),
    ("Stok", [("Monitoring Stok", "stock.index", ALL), ("Riwayat Transaksi", "history.index", ALL)]),
    ("Laporan", [("Laporan", "reports.index", (ADM, MGR))]),
    ("Administrasi", [("Pengguna", "users.index", (ADM,)), ("Activity Log", "activity.index", (ADM, MGR))]),
]


def visible_menu(role_name, endpoints):
    result = []
    for section, items in MENU:
        shown = [(label, ep) for label, ep, roles in items if role_name in roles and ep in endpoints]
        if shown:
            result.append((section, shown))
    return result
