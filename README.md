# RMIMS — Raw Material Inventory Management System

Sistem informasi persediaan bahan baku industri ban. Flask + Jinja2, MySQL 8, Bootstrap 5, Chart.js.
Dokumen acuan: `Project_Specification_v1.1.md`.

## Fitur
Master data (material, kategori, satuan, departemen, supplier, pengguna) · barang masuk (`PURCHASE`, `OPENING`) dan
barang keluar dengan draft/konfirmasi/pembatalan · stok dari ledger `stock_movements` · monitoring stok & kartu stok ·
riwayat transaksi · activity log · dashboard · 5 laporan (cetak/PDF + Excel) · RBAC 4 role.

## Prasyarat
Python 3.10+, MySQL 8, Git (opsional).

## Instalasi
1. Buat dan aktifkan virtual environment
   - Windows: `python -m venv venv` lalu `venv\Scripts\activate`
   - Linux/macOS: `python3 -m venv venv` lalu `source venv/bin/activate`
2. `pip install -r requirements.txt`
3. Salin `.env.example` menjadi `.env` dan isi:
   - `SECRET_KEY`: string acak panjang (mis. `python -c "import secrets; print(secrets.token_hex(32))"`)
   - `DATABASE_URL`: `mysql+pymysql://USER:PASSWORD@localhost:3306/rmims?charset=utf8mb4`
     (karakter khusus pada password harus di-URL-encode, mis. `@` menjadi `%40`)
   - `ADMIN_INITIAL_PASSWORD`: minimal 8 karakter (wajib diganti saat login pertama)
4. Buat database di MySQL: `CREATE DATABASE rmims CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;`
5. Buat tabel: `flask --app run db init`, lalu `flask --app run db migrate -m "initial schema"`, lalu `flask --app run db upgrade`
   (`db init` hanya sekali; perubahan struktur berikutnya selalu lewat `db migrate` + `db upgrade`).
6. Data awal: `python seed.py` (aman diulang). Untuk data simulasi: `python seed.py --demo`
   (material RM001–RM006, supplier, transaksi, dan akun `gudang1`/`purchasing1`/`manager1` berpassword `Demo12345`;
   **hanya untuk demo, jangan dipakai di lingkungan nyata**).
7. Jalankan: `python run.py` lalu buka http://127.0.0.1:5000 — login `admin`.

## Pengujian
- `pytest` — 63 tes otomatis (stok, status stok, validasi, konfirmasi, pembatalan, hak akses, laporan, CSRF, sesi).
- `python scripts/concurrency_check.py --slow` — uji AC-10 pada MySQL (dua pengeluaran bersamaan). **Hanya di DB development.**
  Opsi `--slow` menahan kunci 0,3 detik agar balapan pasti terjadi bila ada celah; tanpa opsi ini uji bisa lulus karena kebetulan.
- `docs/CHECKLIST_UJI_MANUAL.md` — AC-01 s.d. AC-23 beserta langkah uji manual dan tes otomatis pendampingnya.

## Produksi / demo
- `FLASK_ENV=production` (debug mati, `SECRET_KEY` wajib), pakai WSGI server: `pip install waitress` lalu
  `waitress-serve --listen=0.0.0.0:8000 run:app` (atau Gunicorn di Linux). Pasang HTTPS di depan aplikasi bila tersedia
  agar cookie sesi `Secure` aktif.
- Backup harian: `python scripts/backup_db.py` (butuh `mysqldump` di PATH; menyimpan 7 hari terakhir di `backups/`).
  Jadwalkan lewat cron atau Windows Task Scheduler.

## Struktur singkat
`app/models` (13 tabel) · `app/services` (stok, penomoran, laporan, log) · `app/routes` (blueprint per modul) ·
`app/forms` · `app/templates` · `seed.py` · `scripts/` · `tests/` · `docs/`.
Logika stok hanya di `app/services/inventory_service.py`: stok = SUM(IN) − SUM(OUT) dari ledger append-only.

## Catatan desain
- Penerimaan di dashboard hanya menghitung `PURCHASE`; stok awal `OPENING` tidak dianggap arus masuk.
- Dokumen `CANCELLED` tidak dihitung di dashboard dan laporan masuk/keluar; movement pembaliknya tetap tampil di kartu stok dan
  laporan pergerakan.
- Nomor draft yang dihapus tidak dipakai ulang (dicatat di `activity_logs` aksi `DELETE`).
