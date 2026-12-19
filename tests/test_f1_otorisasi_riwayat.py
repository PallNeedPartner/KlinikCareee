"""Regression test F1: otorisasi riwayat pasien tidak boleh bocor lewat keluhan unassigned (doctor_id = NULL)."""
MARK_A = "DX-RAHASIA-DOKTER-A-7731"


def _skenario(make_user, make_appt, make_record):
    """Dokter A pernah menangani pasien (rekam medis berpenanda). Ada keluhan baru pasien yang unassigned.
    Dokter B belum pernah menangani pasien tersebut."""
    dokter_a, dokter_b = make_user("dokter"), make_user("dokter")
    pasien = make_user("pasien")
    done = make_appt(pasien["patient_id"], dokter_a["doctor_id"], status="Selesai", complaint="Batuk lama")
    make_record(pasien["patient_id"], dokter_a["doctor_id"], MARK_A)
    unassigned = make_appt(pasien["patient_id"], None, status="Menunggu", complaint="Demam baru")
    return dokter_a, dokter_b, pasien, done, unassigned


def test_f1_dokter_lain_tidak_bisa_buka_detail_pasien(make_user, make_appt, make_record, login):
    a, b, pasien, _done, _un = _skenario(make_user, make_appt, make_record)
    r = login(b).get(f"/dokter/pasien/{pasien['patient_id']}")
    assert r.status_code in (403, 404)
    assert MARK_A.encode() not in r.data


def test_f1_keluhan_unassigned_tetap_terlihat_di_antrean(make_user, make_appt, make_record, login):
    a, b, pasien, _done, _un = _skenario(make_user, make_appt, make_record)
    r = login(b).get("/dokter/antrean")
    assert r.status_code == 200
    assert b"Demam baru" in r.data          # triage tetap berfungsi


def test_f1_halaman_konsultasi_unassigned_tidak_membuka_riwayat_dokter_lain(make_user, make_appt, make_record, login):
    a, b, pasien, _done, unassigned = _skenario(make_user, make_appt, make_record)
    r = login(b).get(f"/dokter/konsultasi/{unassigned}")
    assert r.status_code == 200
    assert b"Demam baru" in r.data
    assert MARK_A.encode() not in r.data


def test_f1_daftar_pasien_dokter_lain_tidak_memuat_pasien(make_user, make_appt, make_record, login):
    a, b, pasien, _done, _un = _skenario(make_user, make_appt, make_record)
    r = login(b).get("/dokter/pasien")
    assert r.status_code == 200
    assert pasien["email"].encode() not in r.data
    assert MARK_A.encode() not in r.data


def test_f1_dokter_penangan_tetap_bisa_buka_detail(make_user, make_appt, make_record, login):
    a, b, pasien, _done, _un = _skenario(make_user, make_appt, make_record)
    r = login(a).get(f"/dokter/pasien/{pasien['patient_id']}")
    assert r.status_code == 200
    assert MARK_A.encode() in r.data


def test_f1_appointment_milik_dokter_lain_404(make_user, make_appt, login):
    a, b = make_user("dokter"), make_user("dokter")
    pasien = make_user("pasien")
    appt = make_appt(pasien["patient_id"], a["doctor_id"], complaint="Sakit kepala")
    assert login(b).get(f"/dokter/konsultasi/{appt}").status_code == 404
    assert login(b).post(f"/dokter/konsultasi/{appt}/aksi", data={"to": "Dipanggil"}).status_code == 404


def test_f1_setelah_klaim_dokter_b_hanya_lihat_data_miliknya(make_user, make_appt, make_record, login):
    a, b, pasien, _done, unassigned = _skenario(make_user, make_appt, make_record)
    cb = login(b)
    r = cb.post(f"/dokter/konsultasi/{unassigned}/aksi", data={"to": "Dipanggil"})
    assert r.status_code == 302
    detail = cb.get(f"/dokter/pasien/{pasien['patient_id']}")
    assert detail.status_code == 200                 # kini ditugaskan -> boleh
    assert MARK_A.encode() not in detail.data        # tetapi tidak melihat rekam medis dokter A


def test_f1_klaim_kedua_ditolak(make_user, make_appt, make_record, login):
    a, b, pasien, _done, unassigned = _skenario(make_user, make_appt, make_record)
    assert login(b).post(f"/dokter/konsultasi/{unassigned}/aksi", data={"to": "Dipanggil"}).status_code == 302
    assert login(a).post(f"/dokter/konsultasi/{unassigned}/aksi", data={"to": "Diperiksa"}).status_code == 404


def test_f1_pasien_tidak_ada_404(make_user, login):
    d = make_user("dokter")
    assert login(d).get("/dokter/pasien/999999").status_code == 404


def test_f1_rekam_medis_dibuat_saat_selesai(make_user, make_appt, login, db):
    from app.models import MedicalRecord
    d, pasien = make_user("dokter"), make_user("pasien")
    appt = make_appt(pasien["patient_id"], d["doctor_id"], status="Diperiksa")
    c = login(d)
    r = c.post(f"/dokter/konsultasi/{appt}/aksi", data={"to": "Selesai", "diagnosis": "Flu ringan"})
    assert r.status_code == 302
    assert MedicalRecord.query.filter_by(appointment_id=appt, doctor_id=d["doctor_id"]).count() == 1
