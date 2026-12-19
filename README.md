# KlinikCare — Sistem Informasi Manajemen Klinik

Starter aplikasi web responsif berbasis Flask + PostgreSQL dengan desain Teal & Navy.

## Yang sudah tersedia
- Public landing page.
- Registrasi pasien menggunakan email dan password.
- Login/logout dengan password hash.
- Role dasar: admin, dokter, perawat, resepsionis, kasir, pasien.
- Admin membuat akun staf dan menetapkan role (dokter/perawat/resepsionis/kasir).
- Dashboard ringkasan.
- Manajemen dasar obat dan stok.
- Portal pasien untuk melihat nomor RM dan mengajukan kunjungan.
- Endpoint AI Assistant menggunakan Google Gemini API.
- CSRF protection, session cookie flags, dan pembatasan akses role dasar.
- Layout responsif untuk desktop, tablet, dan smartphone.

## Pembaruan terbaru (UI + Toko Obat)
- **Logout untuk semua role** — tombol *Keluar* ada di sidebar & menu profil (staf) dan di menu profil/menu mobile (pasien & publik). Logout memakai POST + CSRF.
- **UI baru** — landing page bergaya marketplace kesehatan, dashboard staf dengan sidebar navy, kartu statistik, grafik 7 hari, stok menipis, dan aktivitas terbaru.
- **Banner otomatis geser** (autoplay, tombol prev/next, titik navigasi, swipe di HP, pause saat hover). Isi banner (info kesehatan/promo) dikelola admin di menu *Banner & Konten*.
- **Artikel kesehatan** (`/artikel`) dan kalkulator BMI di beranda.
- **Toko Obat** (`/obat`) — katalog dummy (Paracetamol, Ibuprofen, Vitamin C, dst), pencarian, filter kategori, dan halaman detail (indikasi, dosis, efek samping, peringatan). Bisa dilihat semua orang/role.
- **Keranjang → Checkout → Pembayaran → Pesanan** untuk semua pengguna yang login. Obat berstatus *resep dokter* tidak bisa dibeli bebas.
- **Pembayaran masih SIMULASI** (`PAYMENT_MODE=simulation`): tombol "Simulasikan Pembayaran Berhasil". Untuk produksi, set `PAYMENT_MODE=gateway`, lalu sambungkan Midtrans/Xendit lewat webhook yang memverifikasi signature dan mengubah status pesanan (lihat `shop.order_pay`).
- Kasir/Admin mengelola pesanan di *Pesanan Obat*; Perawat/Admin mengelola harga, stok, dan info obat di *Farmasi & Stok*.
- Stok dikunci saat pesanan dibuat dan dikembalikan bila dibatalkan / kedaluwarsa (24 jam).

### Upgrade dari versi sebelumnya
Tabel `medicines` otomatis ditambah kolom baru saat aplikasi start (tanpa menghapus data). Tabel baru (`banners`, `articles`, `orders`, `order_items`) dibuat otomatis. Data dummy dibuat sekali; matikan dengan `SEED_DEMO_DATA=false`.

## Prasyarat
- Python 3.11+
- PostgreSQL 14+
- pip dan virtual environment

## Menjalankan secara lokal (Windows PowerShell)

```powershell
py -3.11 -m venv .venv
.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Buat database PostgreSQL:

```sql
CREATE DATABASE klinikcare;
```

Edit `.env` dan sesuaikan `DATABASE_URL`, `SECRET_KEY`, serta `GEMINI_API_KEY` (dan opsional `GEMINI_MODEL`).
Jangan pernah memasukkan API key ke JavaScript atau mengunggah file `.env` ke GitHub.

Jalankan:

```powershell
python run.py
```

Buka http://127.0.0.1:5000

## Membuat akun admin pertama

Pendaftaran publik hanya membuat akun pasien. Buat admin pertama melalui Flask shell:

```powershell
flask --app run.py shell
```

Kemudian:

```python
from app import db
from app.models import User, Role
admin = User(name="Administrator", email="admin@klinikcare.local")
admin.set_password("GantiPasswordKuat!123")
admin.roles.append(Role.query.filter_by(name="admin").first())
db.session.add(admin)
db.session.commit()
```

Keluar dari shell, lalu login menggunakan akun tersebut. Segera ganti email/password contoh dengan kredensial yang aman.

## Pengujian

Test suite resmi memakai `pytest` (SQLite sementara + data sintetis, tanpa jaringan/AI sungguhan).

```powershell
pip install -r requirements-dev.txt
python -m pytest
```

Uji concurrency dan skema PostgreSQL (dilewati otomatis bila variabel tidak diatur):

```powershell
docker compose up -d db
docker exec klinikcare-db psql -U postgres -c "CREATE DATABASE klinikcare_test;"
$env:TEST_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/klinikcare_test"
python -m pytest tests/test_postgres_concurrency.py
```

Verifikasi backup/restore PostgreSQL: `scripts/backup_restore_check.sh` (bash; butuh `pg_dump`/`pg_restore`).
Hasil pengujian dan pemetaan ke temuan audit ada di `docs/HASIL_PENGUJIAN.md`.

## Konfigurasi production

- Set `APP_ENV=production` (otomatis aktif di Vercel). Pada mode ini aplikasi **menolak start** bila `SECRET_KEY`
  kosong, lemah, atau kurang dari 32 karakter, atau bila `DATABASE_URL` tidak diatur. Tidak ada secret bawaan di kode.
- Buat secret: `python -c "import secrets; print(secrets.token_hex(32))"`.
- `python run.py` berjalan tanpa debug; aktifkan lokal dengan `FLASK_DEBUG=1`.
- Jangan mengirim `.env`, `.venv`, `instance/`, atau cache saat mengumpulkan/menyebarkan proyek (lihat `.gitignore`).

## Catatan OAuth Google, Apple, Facebook

Tombol dan alur OAuth belum diaktifkan karena memerlukan konfigurasi aplikasi developer masing-masing provider, callback URL HTTPS, validasi state/nonce, serta kebijakan penautan akun. Jangan menganggap kolom kredensial `.env.example` sudah membuat OAuth berfungsi. Implementasikan dengan Authlib atau SDK resmi sebelum production.

## Catatan AI

AI route `/ai/chat` hanya tersedia bagi pengguna yang sudah login. Masukkan `GEMINI_API_KEY` di backend `.env`. AI dibuat untuk informasi umum dan edukasi, bukan diagnosis atau resep. Pemakaian dibatasi 20 pesan per pengguna per jam. Tambahkan logging yang meminimalkan data dan kebijakan retensi sebelum production.

## Penting sebelum digunakan klinik sungguhan

Ini adalah fondasi implementasi awal, bukan sistem rekam medis siap produksi. Sebelum menangani pasien nyata, wajib lengkapi:
- Verifikasi email (belum diperiksa saat login) dan reset password.
- OAuth yang benar-benar tervalidasi.
- Migrasi database (Alembic/Flask-Migrate), backup dan restore.
- MFA untuk staf dan audit log yang tidak mudah diubah. (Lockout login 5 kali salah dan kuota AI sudah tersedia.)
- Tinjauan otorisasi granular lanjutan (per pasien/kunjungan sudah diterapkan untuk area dokter; lihat `docs/CATATAN_REVISI.md`).
- Enkripsi data sensitif, HTTPS, manajemen secret, dan pengujian keamanan.
- Persetujuan pasien, kebijakan privasi, retensi dan akses rekam medis.
- Alur klinis yang ditinjau tenaga kesehatan, validasi resep, stok, tagihan, dan rekonsiliasi.
- Kepatuhan terhadap peraturan perlindungan data pribadi, rekam medis, dan ketentuan fasilitas pelayanan kesehatan Indonesia.

Jangan gunakan data pasien asli pada tahap pengembangan. Gunakan data dummy.


## Akun demo

Akun demo tidak lagi memakai password tetap di kode. Untuk membuatnya di server, atur `SEED_DEMO_USERS=true` dan `DEMO_PASSWORD` (minimal 10 karakter). Secara lokal jalankan `python seed_users.py`. Akun demo lama yang masih memakai password lemah otomatis diganti ke `DEMO_PASSWORD`, atau dinonaktifkan bila `DEMO_PASSWORD` belum diatur.
