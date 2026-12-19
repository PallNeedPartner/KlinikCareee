"""Autentikasi, CSRF, lockout, dan pembatasan role."""
from datetime import datetime


def test_signup_membuat_role_pasien_dan_profil(app, db):
    from app.models import User
    c = app.test_client()
    r = c.post("/signup", data={"name": "Uji Pasien", "email": "baru@uji.test", "password": "PasswordPanjang1"})
    assert r.status_code == 302
    u = User.query.filter_by(email="baru@uji.test").first()
    assert u.has_role("pasien") and not u.has_role("admin", "dokter")
    assert u.patient_profile is not None and u.patient_profile.medical_record_no.startswith("KC-")


def test_signup_tidak_bisa_memilih_role_admin(app, db):
    from app.models import User
    c = app.test_client()
    c.post("/signup", data={"name": "Nakal", "email": "nakal@uji.test", "password": "PasswordPanjang1", "role": "admin"})
    u = User.query.filter_by(email="nakal@uji.test").first()
    assert u.has_role("pasien") and not u.has_role("admin")


def test_signup_password_pendek_ditolak(app, db):
    from app.models import User
    app.test_client().post("/signup", data={"name": "X", "email": "pendek@uji.test", "password": "pendek"})
    assert User.query.filter_by(email="pendek@uji.test").first() is None


def test_password_disimpan_sebagai_hash(make_user, db):
    from app.models import User
    acc = make_user("pasien")
    u = db.session.get(User, acc["user_id"])
    assert u.password_hash != acc["password"]
    assert u.password_hash.startswith(("scrypt:", "pbkdf2:"))


def test_lockout_setelah_lima_kegagalan(app, make_user, db):
    from app.models import User
    acc = make_user("pasien")
    c = app.test_client()
    for _ in range(5):
        c.post("/login", data={"email": acc["email"], "password": "salah-salah-salah"})
    u = db.session.get(User, acc["user_id"])
    assert u.locked_until and u.locked_until > datetime.utcnow()
    # password benar pun ditolak selama terkunci
    r = c.post("/login", data={"email": acc["email"], "password": acc["password"]})
    assert r.status_code == 200
    assert c.get("/dashboard").status_code == 302   # tetap belum login


def test_login_next_eksternal_tidak_diikuti(app, make_user):
    acc = make_user("pasien")
    r = app.test_client().post("/login?next=//evil.example", data={"email": acc["email"], "password": acc["password"]})
    assert r.status_code == 302
    assert "evil.example" not in r.headers["Location"]


def test_csrf_aktif_pada_login(app):
    app.config["WTF_CSRF_ENABLED"] = True
    r = app.test_client().post("/login", data={"email": "a@b.c", "password": "x"})
    assert r.status_code == 400


def test_logout_get_tidak_mengeluarkan_user(app, make_user, login):
    c = login(make_user("pasien"))
    c.get("/logout")
    assert c.get("/portal/").status_code == 200


def test_area_terproteksi_redirect_ke_login_saat_anonim(app):
    c = app.test_client()
    for path in ("/dokter/", "/admin/users", "/admin/orders", "/portal/", "/dashboard", "/pesanan"):
        r = c.get(path)
        assert r.status_code == 302 and "/login" in r.headers["Location"], path


def test_pasien_tidak_boleh_masuk_area_dokter_dan_admin(make_user, login):
    c = login(make_user("pasien"))
    assert c.get("/dokter/").status_code == 403
    assert c.get("/dokter/antrean").status_code == 403
    assert c.get("/admin/users").status_code == 403
    assert c.get("/admin/medicines").status_code == 403


def test_dokter_tidak_boleh_masuk_area_admin(make_user, login):
    c = login(make_user("dokter"))
    assert c.get("/admin/users").status_code == 403
    assert c.get("/admin/orders").status_code == 403


def test_dokter_ditutup_dari_toko_obat(make_user, login):
    r = login(make_user("dokter")).get("/obat")
    assert r.status_code == 302 and "/dokter" in r.headers["Location"]


def test_akun_nonaktif_tidak_bisa_login(app, make_user, db):
    from app.models import User
    acc = make_user("pasien")
    db.session.get(User, acc["user_id"]).is_active = False
    db.session.commit()
    c = app.test_client()
    c.post("/login", data={"email": acc["email"], "password": acc["password"]})
    assert c.get("/portal/").status_code == 302


def test_pasien_buat_keluhan_dan_validasi(make_user, login, db):
    from app.models import Appointment
    acc = make_user("pasien")
    c = login(acc)
    c.post("/portal/appointments", data={"appointment_at": "2027-01-10T09:00", "complaint": "ok"})   # terlalu pendek
    assert Appointment.query.count() == 0
    c.post("/portal/appointments", data={"appointment_at": "2027-01-10T09:00", "complaint": "Demam tiga hari"})
    a = Appointment.query.one()
    assert a.doctor_id is None and a.status == "Menunggu" and a.patient_id == acc["patient_id"]
