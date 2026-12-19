"""Redirect ke login: `next` hanya untuk GET agar tidak berujung 405 pada rute khusus-POST."""


def test_get_terproteksi_menyimpan_next(app):
    r = app.test_client().get("/dokter/")
    assert r.status_code == 302 and "next=/dokter/" in r.headers["Location"]


def test_post_tanpa_login_tidak_membawa_next(app):
    r = app.test_client().post("/portal/appointments", data={"appointment_at": "2027-01-10T09:00", "complaint": "Demam tiga hari"})
    assert r.status_code == 302
    assert "/login" in r.headers["Location"] and "next=" not in r.headers["Location"]


def test_login_setelah_post_gagal_masuk_dashboard_bukan_405(app, make_user):
    acc = make_user("pasien")
    c = app.test_client()
    c.post("/portal/appointments", data={"complaint": "Demam tiga hari"})      # belum login -> ke /login tanpa next
    r = c.post("/login", data={"email": acc["email"], "password": acc["password"]})
    assert r.status_code == 302
    assert c.get(r.headers["Location"], follow_redirects=True).status_code == 200