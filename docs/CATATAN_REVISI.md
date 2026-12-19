# Catatan Revisi — Klinik Care (Kelompok 10)

Revisi terhadap Ringkasan Evaluasi (audit 19 Desember 2026, HEAD 99d90ce). Bukti pengujian: `docs/HASIL_PENGUJIAN.md`.

## Pemetaan temuan -> perbaikan

| Temuan audit | Perbaikan | Berkas | Bukti |
|---|---|---|---|
| **F1** otorisasi riwayat pasien bocor via keluhan unassigned | Izin antrean (`_visible`) dipisah dari izin data klinis (`_assigned`, `_can_view_patient`). Detail pasien, daftar pasien, dan halaman konsultasi hanya memuat appointment yang ditugaskan ke dokter itu dan rekam medis buatannya sendiri. Klaim keluhan unassigned memakai kunci baris. | `app/doctor.py` | `tests/test_f1_otorisasi_riwayat.py` (10 tes; 3 gagal di kode lama, lulus di kode baru) |
| Fallback secret production | Tidak ada secret tertanam. Production menolak start bila `SECRET_KEY` kosong/lemah/<32 karakter atau `DATABASE_URL` kosong. Debug mati secara default. | `app/__init__.py`, `run.py` | `tests/test_konfigurasi.py` |
| Test suite resmi tidak ada | 50 tes (45 SQLite + 5 PostgreSQL), perintah eksekusi di README | `tests/`, `pytest.ini`, `requirements-dev.txt` | `docs/HASIL_PENGUJIAN.md` |
| Concurrency & restore PostgreSQL belum ada | Uji concurrency dan skrip verifikasi backup/restore | `tests/test_postgres_concurrency.py`, `scripts/backup_restore_check.sh` | Lulus di PostgreSQL 16; restore PASS |
| Hygiene arsip (env, cache, DB lokal, secret) | `.gitignore`/`.vercelignore` diperketat; paket rilis bersih dibuat | `.gitignore`, `.vercelignore` | Isi zip rilis |
| Dokumen tidak sinkron | README: bagian Pengujian dan Konfigurasi production | `README.md`, `.env.example` | - |

## Penyempitan privasi antrean (keputusan Naufal, 19 Des 2026)

Keluhan yang belum punya dokter tetap terlihat di antrean semua dokter (triase), tetapi identitas pasien disamarkan sampai dokter
menerimanya: nama jadi inisial ("S. P."), No. RM disamarkan, tanggal lahir dan telepon disembunyikan (umur tetap tampil), tautan riwayat
dihilangkan, dan pencarian nama/No. RM tidak menjangkau keluhan unassigned. Setelah diterima, identitas penuh terbuka. Tes: `tests/test_privasi_antrean.py` (4 dari 6 tes gagal di perilaku lama).
Catatan: isi keluhan ditulis bebas oleh pasien dan tidak disamarkan.

## Temuan tambahan (di luar laporan audit)

1. **Halaman konsultasi ikut membocorkan riwayat.** `consult()` memuat 10 rekam medis terakhir pasien tanpa batas dokter pembuat, sehingga F1 juga terjadi di halaman ini. Sudah ditutup dengan perbaikan yang sama.
2. **Race condition stok pada checkout** (hanya terlihat di PostgreSQL): dua pembeli bisa mengambil 1 stok terakhir. Sudah ditutup (`populate_existing()` + kunci baris).
3. **Pembatalan pesanan ganda** bisa mengembalikan stok dua kali. Sudah ditutup (kunci pesanan + `UPDATE` atomik).

## Keputusan desain yang perlu disetujui dosen/pemangku kepentingan

- Dokter yang menerima keluhan unassigned hanya melihat rekam medis **buatannya sendiri**, bukan seluruh riwayat pasien dari dokter lain.
  Bila klinik/apotek menghendaki berbagi riwayat lintas dokter, itu harus berupa kebijakan eksplisit (persetujuan pasien + audit log), bukan efek samping bug.

## Yang belum dikerjakan

- 6 kategori artefak kosong (proposal, desain, demo, laporan pengujian formal/UAT, presentasi, laporan akhir) dan Scoping Review.
- E2E browser/UAT, panduan pengguna setelah login, video demo, dan pembagian kontribusi per anggota.
- Syarat lain pada README untuk pemakaian nyata di apotek: verifikasi email, MFA staf, audit log, enkripsi data sensitif, kepatuhan UU PDP.
