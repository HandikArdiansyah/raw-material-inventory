# Checklist Uji Penerimaan (AC-01 s.d. AC-23)

Centang setelah diuji di browser. Kolom terakhir menunjukkan tes otomatis (`pytest`) yang menutup skenario yang sama.

| ID | Langkah uji manual singkat | Hasil yang diharapkan | Tes otomatis | ✔ |
|---|---|---|---|---|
| AC-01 | Login dengan username, lalu dengan email | Masuk ke dashboard sesuai role | `test_login_by_username_and_email` | ☐ |
| AC-02 | Login dengan password salah; login dengan akun nonaktif | Pesan umum; gagal login tercatat di Activity Log | `test_wrong_password_generic_and_logged`, `test_inactive_user_rejected` | ☐ |
| AC-03 | Login Warehouse, buka `/users` | 403 | `test_roles_required_403`, `test_warehouse_can_view_but_not_manage` | ☐ |
| AC-04 | Tambah material dengan kode yang sudah ada | Ditolak dengan pesan validasi | `test_create_material_and_duplicate_code_rejected` | ☐ |
| AC-05 | Ubah satuan material yang sudah punya transaksi | Ditolak | `test_unit_and_code_locked_after_transaction` | ☐ |
| AC-06 | Nonaktifkan kategori/satuan/departemen lalu coba dipakai | Tidak muncul di pilihan; ditolak jika dipaksa | `test_inactive_category_not_selectable`, `test_inactive_material_not_selectable_and_blocked_at_confirm` | ☐ |
| AC-07 | Simpan barang masuk sebagai draft | Stok tidak berubah | `test_draft_then_confirm_receipt` | ☐ |
| AC-08 | Konfirmasi barang masuk 500 Kg | Stok +500, status CONFIRMED | `test_draft_then_confirm_receipt` | ☐ |
| AC-09 | Konfirmasi barang keluar melebihi stok | Ditolak; pesan menyebut material kurang | `test_issue_exceeding_stock_rejected` | ☐ |
| AC-10 | Dua pengeluaran bersamaan melebihi stok | Hanya satu berhasil; stok tidak negatif | `test_second_issue_cannot_make_stock_negative` (berurutan) + **`python scripts/concurrency_check.py --slow` di MySQL** | ☐ |
| AC-11 | Isi jumlah 0, negatif, atau 3 desimal | Ditolak | `test_invalid_quantity_rejected` | ☐ |
| AC-12 | Ubah/hapus transaksi CONFIRMED | Ditolak | `test_confirmed_cannot_be_edited_or_deleted` | ☐ |
| AC-13 | Admin batalkan barang keluar dengan alasan | Movement IN pembalik; stok kembali; CANCELLED | `test_admin_cancels_issue_restores_stock` | ☐ |
| AC-14 | Admin batalkan barang masuk yang stoknya terpakai | Ditolak, pesan stok tidak cukup | `test_cancel_receipt_rejected_when_stock_used` | ☐ |
| AC-15 | Warehouse mencoba membatalkan | 403 | `test_warehouse_cannot_cancel` | ☐ |
| AC-16 | Admin buat penerimaan OPENING | Stok awal terbentuk tanpa supplier; tipe tampil di riwayat | `test_opening_by_admin_only_without_supplier` | ☐ |
| AC-17 | Stok = minimum / di bawah / nol | Low Stock / Low Stock / Out of Stock | `test_stock_status_rules`, `test_monitoring_status_filter_and_card` | ☐ |
| AC-18 | Buka dashboard setelah transaksi | Angka dan grafik terbaru; total stok per satuan | `test_dashboard_numbers` | ☐ |
| AC-19 | Laporan barang masuk per periode | Hanya CONFIRMED; yang dibatalkan tidak dihitung | `test_incoming_report_only_confirmed_and_filters`, `test_movements_report_includes_reversal` | ☐ |
| AC-20 | Export laporan ke Excel | `.xlsx` terunduh, kolom sesuai 3.10 | `test_excel_export` | ☐ |
| AC-21 | Ubah master data, konfirmasi, batalkan | Tercatat di Activity Log (pengguna + waktu) | `test_activity_logged_with_user_and_time` | ☐ |
| AC-22 | Kirim form tanpa token CSRF | Ditolak | `test_csrf_enforced` | ☐ |
| AC-23 | Diamkan sesi > 30 menit lalu muat halaman | Kembali ke halaman login | `test_session_expires_after_idle` (batas dipersingkat) | ☐ |

Catatan: AC-10 dan penguncian baris (`SELECT ... FOR UPDATE`) hanya benar-benar aktif di MySQL; tes pytest memakai SQLite,
sehingga uji konkurensi pada MySQL dilakukan dengan `scripts/concurrency_check.py --slow`.
Transaksi stok memakai isolasi `READ COMMITTED` pada MySQL (lihat komentar di `inventory_service.py`); tanpa itu, pembacaan stok setelah
menunggu kunci bisa memakai data lama dan stok menjadi negatif (ditemukan lewat uji ini pada MySQL 8).
