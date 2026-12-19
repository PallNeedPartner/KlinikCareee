"""Privasi antrean terbuka: identitas pasien pada keluhan unassigned disamarkan sampai dokter menerimanya."""
NAMA = "Bambang Surejo"
KELUHAN = "Pusing berputar sejak kemarin"


def _siapkan(make_user, make_appt, db):
    from app.models import PatientProfile
    dokter = make_user("dokter")
    pasien = make_user("pasien", name=NAMA)
    pp = db.session.get(PatientProfile, pasien["patient_id"])
    pp.phone = "081299887766"
    db.session.commit()
    rm = pp.medical_record_no
    appt = make_appt(pasien["patient_id"], None, complaint=KELUHAN)
    return dokter, pasien, rm, appt


def test_antrean_unassigned_menyamarkan_nama_dan_rm(make_user, make_appt, login, db):
    dokter, pasien, rm, _ = _siapkan(make_user, make_appt, db)
    r = login(dokter).get("/dokter/antrean")
    assert r.status_code == 200
    assert KELUHAN.encode() in r.data            # triase tetap berfungsi
    assert b"Bambang" not in r.data and b"Surejo" not in r.data
    assert rm.encode() not in r.data
    assert b"B. S." in r.data


def test_daftar_keluhan_dan_beranda_juga_menyamarkan(make_user, make_appt, login, db):
    dokter, pasien, rm, _ = _siapkan(make_user, make_appt, db)
    c = login(dokter)
    for path in ("/dokter/keluhan", "/dokter/"):
        r = c.get(path)
        assert r.status_code == 200, path
        assert b"Bambang" not in r.data and rm.encode() not in r.data, path


def test_konsultasi_unassigned_menyamarkan_identitas(make_user, make_appt, login, db):
    dokter, pasien, rm, appt = _siapkan(make_user, make_appt, db)
    r = login(dokter).get(f"/dokter/konsultasi/{appt}")
    assert r.status_code == 200
    assert KELUHAN.encode() in r.data
    for rahasia in (b"Bambang", b"Surejo", rm.encode(), b"081299887766"):
        assert rahasia not in r.data
    assert f"/dokter/pasien/{pasien['patient_id']}".encode() not in r.data   # tidak ada tautan ke riwayat


def test_pencarian_nama_tidak_membuka_keluhan_unassigned(make_user, make_appt, login, db):
    dokter, pasien, rm, _ = _siapkan(make_user, make_appt, db)
    c = login(dokter)
    assert KELUHAN.encode() not in c.get("/dokter/keluhan?q=Bambang").data       # cari nama -> tidak ketemu
    assert KELUHAN.encode() not in c.get(f"/dokter/keluhan?q={rm}").data          # cari No. RM -> tidak ketemu
    assert KELUHAN.encode() in c.get("/dokter/keluhan?q=Pusing").data             # cari isi keluhan -> tetap bisa


def test_setelah_diterima_identitas_terbuka(make_user, make_appt, login, db):
    dokter, pasien, rm, appt = _siapkan(make_user, make_appt, db)
    c = login(dokter)
    assert c.post(f"/dokter/konsultasi/{appt}/aksi", data={"to": "Dipanggil"}).status_code == 302
    r = c.get(f"/dokter/konsultasi/{appt}")
    assert b"Bambang Surejo" in r.data and rm.encode() in r.data
    assert b"Bambang Surejo" in c.get("/dokter/antrean").data
    assert c.get(f"/dokter/keluhan?q=Bambang").status_code == 200
    assert KELUHAN.encode() in c.get("/dokter/keluhan?q=Bambang").data            # kini pencarian nama bekerja


def test_helper_masking():
    from app.ui import mask_name, mask_rm
    assert mask_name("Siti Pasien") == "S. P."
    assert mask_name("") == "-"
    assert mask_rm("KC-E53C755A") == "KC-******5A"
    assert mask_rm("AB") == "**"
