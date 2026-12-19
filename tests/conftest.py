"""Fixture bersama. Tes memakai SQLite sementara + data sintetis; tidak ada pemanggilan AI/jaringan."""
import os
import itertools
import secrets
from datetime import datetime, timedelta

import pytest

TEST_PASSWORD = "PasswordUji-123!"   # data sintetis khusus tes
_counter = itertools.count(1)


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    monkeypatch.setenv("SEED_DEMO_DATA", "false")
    monkeypatch.setenv("SEED_DEMO_USERS", "false")
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    from app import create_app
    application = create_app()
    application.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    # Fixture `db` menahan satu app context selama tes, sehingga `g` (cache user flask-login) dan session SQLAlchemy
    # dipakai bersama antar-request. Di server nyata tiap request punya context sendiri -> reset di sini agar tes realistis.
    from flask import g
    from app import db as _db

    @application.before_request
    def _reset_login_cache():
        g.pop("_login_user", None)

    @application.teardown_request
    def _fresh_session(exc=None):
        _db.session.remove()

    yield application


@pytest.fixture()
def db(app):
    from app import db as _db
    with app.app_context():
        yield _db
        _db.session.remove()


@pytest.fixture()
def make_user(app, db):
    """Buat user dengan role tertentu (dokter/pasien/admin/kasir/perawat). Mengembalikan dict id + email."""
    from app.models import User, Role, PatientProfile, DoctorProfile

    def _make(role, name=None, password=TEST_PASSWORD):
        n = next(_counter)
        email = f"{role}{n}@uji.test"
        user = User(name=name or f"{role.title()} {n}", email=email, email_verified=True)
        user.set_password(password)
        user.roles.append(Role.query.filter_by(name=role).first())
        db.session.add(user)
        db.session.flush()
        out = {"user_id": user.id, "email": email, "password": password}
        if role == "pasien":
            pp = PatientProfile(user_id=user.id, medical_record_no="KC-" + secrets.token_hex(4).upper())
            db.session.add(pp)
            db.session.flush()
            out["patient_id"] = pp.id
        if role == "dokter":
            dp = DoctorProfile(user_id=user.id, specialization="Umum", license_number=f"STR-{n}")
            db.session.add(dp)
            db.session.flush()
            out["doctor_id"] = dp.id
        db.session.commit()
        return out
    return _make


@pytest.fixture()
def login(app):
    """Kembalikan client Flask yang sudah login sebagai akun tertentu."""
    def _login(account):
        c = app.test_client()
        r = c.post("/login", data={"email": account["email"], "password": account["password"]})
        assert r.status_code == 302, "login tes gagal"
        return c
    return _login


@pytest.fixture()
def make_appt(db):
    from app.models import Appointment

    def _make(patient_id, doctor_id=None, status="Menunggu", complaint="Keluhan uji sintetis"):
        a = Appointment(patient_id=patient_id, doctor_id=doctor_id, status=status, complaint=complaint,
                        appointment_at=datetime.utcnow() + timedelta(days=1))
        db.session.add(a)
        db.session.commit()
        return a.id
    return _make


@pytest.fixture()
def make_record(db):
    from app.models import MedicalRecord

    def _make(patient_id, doctor_id, diagnosis):
        r = MedicalRecord(patient_id=patient_id, doctor_id=doctor_id, diagnosis=diagnosis, complaint="uji")
        db.session.add(r)
        db.session.commit()
        return r.id
    return _make


@pytest.fixture()
def make_medicine(db):
    from app.models import Medicine

    def _make(name="Obat Uji", stock=10, price=5000, rx=False):
        m = Medicine(name=name, category="Uji", stock=stock, price=price, requires_prescription=rx)
        db.session.add(m)
        db.session.commit()
        return m.id
    return _make
