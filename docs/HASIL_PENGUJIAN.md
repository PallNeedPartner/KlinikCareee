# Hasil Pengujian — Klinik Care (Kelompok 10)

Tanggal eksekusi: 19 Desember 2026 · Lingkungan: Python 3.12, Flask 3.1, SQLAlchemy 2, pytest 8 · Data: sintetis.

## Ringkasan

| Suite | Perintah | Hasil |
|---|---|---|
| Test suite resmi (SQLite sementara) | `python -m pytest` | **54 lulus**, 0 gagal (5 uji PostgreSQL dilewati tanpa `TEST_DATABASE_URL`) |
| Uji concurrency + skema PostgreSQL 16 | `TEST_DATABASE_URL=... python -m pytest tests/test_postgres_concurrency.py` | **5 lulus** (diulang 5x, stabil) |
| Backup/restore PostgreSQL | `scripts/backup_restore_check.sh` | **PASS** — 12 tabel identik setelah `pg_dump` -> `pg_restore` |

Bukti regression F1: `tests/test_f1_otorisasi_riwayat.py` dijalankan terhadap kode **sebelum** perbaikan -> 3 tes gagal
(dokter lain menerima HTTP 200 dan melihat diagnosis dokter pertama); terhadap kode **sesudah** perbaikan -> semua lulus.

> Pembaruan: setelah revisi `next`-login dan privasi antrean, suite SQLite menjadi 54 lulus (tambahan `test_login_redirect.py` dan
> `test_privasi_antrean.py`). Daftar rinci terbaru: `python -m pytest -v -o addopts=""`.

## Daftar pengujian (SQLite)

**`tests/test_ai.py`**

| Tes | Hasil |
|---|---|
| `test_ai_wajib_login` | PASSED |
| `test_ai_pesan_kosong_ditolak` | PASSED |
| `test_ai_pesan_terlalu_panjang_ditolak` | PASSED |
| `test_ai_kuota_20_pesan_per_jam` | PASSED |
| `test_ai_error_produksi_tidak_membocorkan_detail` | PASSED |

**`tests/test_auth_dan_role.py`**

| Tes | Hasil |
|---|---|
| `test_signup_membuat_role_pasien_dan_profil` | PASSED |
| `test_signup_tidak_bisa_memilih_role_admin` | PASSED |
| `test_signup_password_pendek_ditolak` | PASSED |
| `test_password_disimpan_sebagai_hash` | PASSED |
| `test_lockout_setelah_lima_kegagalan` | PASSED |
| `test_login_next_eksternal_tidak_diikuti` | PASSED |
| `test_csrf_aktif_pada_login` | PASSED |
| `test_logout_get_tidak_mengeluarkan_user` | PASSED |
| `test_area_terproteksi_redirect_ke_login_saat_anonim` | PASSED |
| `test_pasien_tidak_boleh_masuk_area_dokter_dan_admin` | PASSED |
| `test_dokter_tidak_boleh_masuk_area_admin` | PASSED |
| `test_dokter_ditutup_dari_toko_obat` | PASSED |
| `test_akun_nonaktif_tidak_bisa_login` | PASSED |
| `test_pasien_buat_keluhan_dan_validasi` | PASSED |

**`tests/test_f1_otorisasi_riwayat.py`**

| Tes | Hasil |
|---|---|
| `test_f1_dokter_lain_tidak_bisa_buka_detail_pasien` | PASSED |
| `test_f1_keluhan_unassigned_tetap_terlihat_di_antrean` | PASSED |
| `test_f1_halaman_konsultasi_unassigned_tidak_membuka_riwayat_dokter_lain` | PASSED |
| `test_f1_daftar_pasien_dokter_lain_tidak_memuat_pasien` | PASSED |
| `test_f1_dokter_penangan_tetap_bisa_buka_detail` | PASSED |
| `test_f1_appointment_milik_dokter_lain_404` | PASSED |
| `test_f1_setelah_klaim_dokter_b_hanya_lihat_data_miliknya` | PASSED |
| `test_f1_klaim_kedua_ditolak` | PASSED |
| `test_f1_pasien_tidak_ada_404` | PASSED |
| `test_f1_rekam_medis_dibuat_saat_selesai` | PASSED |

**`tests/test_konfigurasi.py`**

| Tes | Hasil |
|---|---|
| `test_production_menolak_secret_kosong_atau_lemah[None]` | PASSED |
| `test_production_menolak_secret_kosong_atau_lemah[]` | PASSED |
| `test_production_menolak_secret_kosong_atau_lemah[change-this-secret]` | PASSED |
| `test_production_menolak_secret_kosong_atau_lemah[ganti-dengan-string-acak-panjang]` | PASSED |
| `test_production_menolak_secret_kosong_atau_lemah[pendek]` | PASSED |
| `test_production_menolak_tanpa_database_url` | PASSED |
| `test_production_menerima_secret_kuat` | PASSED |
| `test_dev_tanpa_secret_tidak_memakai_nilai_tertanam` | PASSED |
| `test_cookie_session_httponly_dan_samesite` | PASSED |

**`tests/test_toko_dan_pesanan.py`**

| Tes | Hasil |
|---|---|
| `test_checkout_mengurangi_stok_dan_membuat_pesanan` | PASSED |
| `test_pembatalan_mengembalikan_stok` | PASSED |
| `test_pesanan_milik_user_lain_tidak_bisa_dibuka` | PASSED |
| `test_obat_resep_tidak_bisa_masuk_keranjang` | PASSED |
| `test_stok_habis_tidak_bisa_dibeli` | PASSED |
| `test_kasir_bisa_batalkan_dan_stok_kembali` | PASSED |
| `test_status_pesanan_tidak_boleh_loncat` | PASSED |

## Daftar pengujian (PostgreSQL)

| Tes | Hasil |
|---|---|
| `test_checkout_bersamaan_stok_terakhir_tidak_minus` | PASSED |
| `test_dua_dokter_klaim_keluhan_sama_hanya_satu_menang` | PASSED |
| `test_startup_bersamaan_tidak_error` | PASSED |
| `test_skema_postgresql_lengkap` | PASSED |
| `test_pembatalan_ganda_bersamaan_stok_hanya_kembali_sekali` | PASSED |

## Temuan tambahan dari uji PostgreSQL

Uji concurrency menemukan **race condition stok** yang tidak terlihat di SQLite: dua pembeli yang checkout bersamaan untuk
satu stok terakhir sama-sama berhasil (2 pesanan, stok melewati nol). Penyebab: objek `Medicine` sudah ada di identity map
SQLAlchemy dengan stok lama sebelum baris dikunci `FOR UPDATE`, sehingga pemeriksaan stok memakai data basi.
Perbaikan: `populate_existing()` pada query terkunci (`app/shop.py`) dan pembatalan pesanan memakai kunci baris + `UPDATE` atomik
(`app/services.py`). Tes: `test_checkout_bersamaan_stok_terakhir_tidak_minus`, `test_pembatalan_ganda_bersamaan_stok_hanya_kembali_sekali`.

## Cakupan dan batas

- Tercakup: autentikasi, lockout, CSRF, pembatasan role, otorisasi riwayat pasien (F1), toko/checkout/pembatalan, kuota AI,
  validasi konfigurasi production, concurrency PostgreSQL, restore.
- Belum tercakup (jujur): E2E melalui browser, UAT dengan pengguna nyata, uji beban/benchmark, pengujian keamanan production,
  dan pemanggilan Gemini sungguhan (di-mock). Pengujian ini perlu dilengkapi tim sebelum klaim kesiapan produksi.

