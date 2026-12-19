"""Uji concurrency & backup/restore pada PostgreSQL (butuh PostgreSQL sungguhan).

Jalankan:
    docker compose up -d db
    TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/klinikcare_test pytest tests/test_postgres_concurrency.py

Dilewati otomatis bila TEST_DATABASE_URL tidak diatur (mis. saat tes SQLite biasa).
"""
import os
import threading
import secrets
from datetime import datetime, timedelta

import pytest

PG_URL = os.getenv("TEST_DATABASE_URL", "")
pytestmark = pytest.mark.skipif(not PG_URL.startswith("postgresql"), reason="butuh TEST_DATABASE_URL PostgreSQL")

FORM = {"name": "Penerima Uji", "phone": "081234567890", "delivery": "ambil", "address": "", "notes": "", "payment": "klinik"}


@pytest.fixture()
def pg_app(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "kunci-uji-" + "x" * 40)
    monkeypatch.setenv("DATABASE_URL", PG_URL)
    monkeypatch.setenv("SEED_DEMO_DATA", "false")
    monkeypatch.setenv("SEED_DEMO_USERS", "false")
    from app import create_app, db
    app = create_app()
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        db.drop_all()
        db.create_all()
        from app import seed
        seed.seed_roles()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


def _user(app, role, n):
    from app import db
    from app.models import User, Role, PatientProfile, DoctorProfile
    with app.app_context():
        u = User(name=f"{role}{n}", email=f"{role}{n}@uji.test", email_verified=True)
        u.set_password("PasswordUji-123!")
        u.roles.append(Role.query.filter_by(name=role).first())
        db.session.add(u)
        db.session.flush()
        ids = {"email": u.email, "password": "PasswordUji-123!"}
        if role == "pasien":
            p = PatientProfile(user_id=u.id, medical_record_no="KC-" + secrets.token_hex(4).upper())
            db.session.add(p); db.session.flush(); ids["patient_id"] = p.id
        if role == "dokter":
            d = DoctorProfile(user_id=u.id, specialization="Umum", license_number=f"STR-{n}")
            db.session.add(d); db.session.flush(); ids["doctor_id"] = d.id
        db.session.commit()
        return ids


def _client(app, acc):
    c = app.test_client()
    assert c.post("/login", data={"email": acc["email"], "password": acc["password"]}).status_code == 302
    return c


def _run_parallel(funcs):
    barrier = threading.Barrier(len(funcs))
    results = [None] * len(funcs)

    def wrap(i, f):
        barrier.wait()
        results[i] = f()
    threads = [threading.Thread(target=wrap, args=(i, f)) for i, f in enumerate(funcs)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    return results


def test_checkout_bersamaan_stok_terakhir_tidak_minus(pg_app):
    """Dua pembeli checkout bersamaan untuk 1 stok terakhir: hanya satu pesanan terbentuk, stok tidak negatif."""
    from app import db
    from app.models import Medicine, Order
    with pg_app.app_context():
        m = Medicine(name="Obat Langka", category="Uji", stock=1, price=5000)
        db.session.add(m); db.session.commit(); med_id = m.id
    accs = [_user(pg_app, "pasien", i) for i in range(2)]
    clients = []
    for a in accs:
        c = _client(pg_app, a)
        c.post(f"/keranjang/tambah/{med_id}", data={"qty": "1"})
        clients.append(c)
    _run_parallel([lambda c=c: c.post("/checkout", data=FORM) for c in clients])
    with pg_app.app_context():
        assert Order.query.count() == 1
        assert db.session.get(Medicine, med_id).stock == 0


def test_dua_dokter_klaim_keluhan_sama_hanya_satu_menang(pg_app):
    """Dua dokter menerima keluhan unassigned yang sama bersamaan: tepat satu berhasil (302), satu ditolak (404)."""
    from app import db
    from app.models import Appointment
    pasien = _user(pg_app, "pasien", 1)
    dokters = [_user(pg_app, "dokter", i) for i in range(2)]
    with pg_app.app_context():
        a = Appointment(patient_id=pasien["patient_id"], doctor_id=None, complaint="Demam",
                        appointment_at=datetime.utcnow() + timedelta(days=1))
        db.session.add(a); db.session.commit(); appt_id = a.id
    clients = [_client(pg_app, d) for d in dokters]
    res = _run_parallel([lambda c=c: c.post(f"/dokter/konsultasi/{appt_id}/aksi", data={"to": "Dipanggil"}).status_code
                         for c in clients])
    assert sorted(res) == [302, 404]
    with pg_app.app_context():
        assert db.session.get(Appointment, appt_id).doctor_id in {d["doctor_id"] for d in dokters}


def test_startup_bersamaan_tidak_error(pg_app, monkeypatch):
    """Beberapa instance start bersamaan (advisory lock) tidak saling bikin error."""
    from app import create_app
    errors = []

    def boot():
        try:
            create_app()
        except Exception as e:   # pragma: no cover
            errors.append(e)
    _run_parallel([boot] * 4)
    assert not errors


def test_skema_postgresql_lengkap(pg_app):
    from sqlalchemy import inspect
    from app import db
    with pg_app.app_context():
        insp = inspect(db.engine)
        assert len(insp.get_table_names()) >= 12
        fks = sum(len(insp.get_foreign_keys(t)) for t in insp.get_table_names())
        assert fks >= 12


def test_pembatalan_ganda_bersamaan_stok_hanya_kembali_sekali(pg_app):
    """Pesanan dibatalkan dua kali bersamaan: stok kembali tepat sekali (tidak menggelembung)."""
    from app import db
    from app.models import Medicine, Order
    with pg_app.app_context():
        m = Medicine(name="Obat Uji", category="Uji", stock=5, price=5000)
        db.session.add(m); db.session.commit(); med_id = m.id
    c = _client(pg_app, _user(pg_app, "pasien", 1))
    c.post(f"/keranjang/tambah/{med_id}", data={"qty": "2"})
    c.post("/checkout", data=FORM)
    with pg_app.app_context():
        code = Order.query.one().code
        assert db.session.get(Medicine, med_id).stock == 3
    c2 = _client(pg_app, {"email": "pasien1@uji.test", "password": "PasswordUji-123!"})
    _run_parallel([lambda cl=cl: cl.post(f"/pesanan/{code}/batal").status_code for cl in (c, c2)])
    with pg_app.app_context():
        assert db.session.get(Medicine, med_id).stock == 5
