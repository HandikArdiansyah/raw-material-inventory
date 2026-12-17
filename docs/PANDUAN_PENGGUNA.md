# Panduan Pengguna Singkat RMIMS

## Login pertama
Masuk sebagai `admin` dengan password awal dari administrator sistem. Sistem akan meminta Anda mengganti password
(minimal 8 karakter) sebelum halaman lain dapat dibuka. Sesi berakhir otomatis setelah 30 menit tidak aktif.

## Hak akses per role
| Role | Bisa melakukan |
|---|---|
| Administrator | Kelola pengguna dan semua master data, buat **stok awal (OPENING)**, batalkan transaksi, lihat semua laporan dan activity log |
| Warehouse Staff | Catat barang masuk (PURCHASE) dan barang keluar, simpan draft, konfirmasi, lihat stok dan riwayat gudang |
| Procurement Staff | Kelola supplier, lihat stok, lihat riwayat penerimaan |
| Manager | Memantau dashboard, stok, transaksi, laporan, dan activity log (hanya baca) |

## Alur kerja harian
**Stok awal (Administrator, sekali saat sistem mulai dipakai):** Transaksi → Barang Masuk → Tambah → isi tanggal dan material
beserta jumlah → *Simpan & Konfirmasi*.

**Barang masuk (Warehouse):** Barang Masuk → Tambah → pilih supplier, tanggal, material, jumlah, dan batch (opsional) →
*Simpan Draft* (stok belum berubah) atau *Simpan & Konfirmasi* (stok bertambah). Draft bisa diubah atau dihapus oleh pembuatnya.

**Barang keluar (Warehouse):** Barang Keluar → Tambah → pilih departemen tujuan dan material. Kolom *Stok tersedia* membantu
memeriksa jumlah. Jika konfirmasi ditolak karena stok kurang, draft tetap tersimpan dan pesan menyebut material yang kurang.

**Koreksi (Administrator):** buka detail transaksi terkonfirmasi → *Batalkan* dengan alasan wajib. Sistem membuat movement
pembalik; transaksi asli tidak dihapus. Pembatalan barang masuk ditolak bila stoknya sudah terpakai. Transaksi yang sudah
dibatalkan tidak dapat diaktifkan lagi; buat transaksi baru bila perlu.

## Memantau stok
- **Monitoring Stok:** status *Normal* (di atas minimum), *Low Stock* (0 < stok ≤ minimum), *Out of Stock* (stok 0).
  Klik *Kartu stok* untuk melihat riwayat pergerakan dengan saldo berjalan.
- **Dashboard:** ringkasan stok per satuan, jumlah Low/Out of Stock, arus masuk/keluar bulan berjalan, grafik 30 hari
  (pilih satuan pada dropdown grafik), dan material yang perlu perhatian.

## Laporan (Administrator dan Manager)
Menu Laporan memuat 5 laporan: stok, barang masuk, barang keluar, riwayat pergerakan, dan material stok minimum.
Gunakan filter periode/kategori/material/pencarian lalu *Terapkan*. **Cetak / PDF** membuka tampilan cetak seluruh baris
(pilih "Simpan sebagai PDF" pada dialog cetak). **Export Excel** mengunduh file `.xlsx` dengan filter yang sama.

## Aturan penting
- Kode material dan satuan tidak dapat diubah setelah material memiliki transaksi.
- Kategori, satuan, departemen, supplier, dan material nonaktif tidak muncul pada transaksi baru.
- Jumlah harus lebih dari 0 dengan maksimal 2 desimal; tanggal transaksi tidak boleh di masa depan.
- Nomor batch hanya informasi penelusuran; stok tidak dihitung per batch.
