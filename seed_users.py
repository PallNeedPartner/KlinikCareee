"""Bikin/atur akun demo: admin, dokter, pasien. Aman dijalankan berulang.
Password TIDAK disimpan di kode. Diambil dari env DEMO_PASSWORD atau diminta lewat prompt (minimal 10 karakter).

Jalankan:  python seed_users.py
"""
import os
import sys
import getpass
import secrets
from app import create_app, db
from app.models import User, Role, PatientProfile, DoctorProfile

USERS = [
    dict(name="Administrator", email="admin@klinik.com", role="admin"),
    dict(name="dr. Budi Santoso", email="dokter@klinik.com", role="dokter"),
    dict(name="Siti Pasien", email="pasien@klinik.com", role="pasien"),
]

password = os.getenv("DEMO_PASSWORD") or getpass.getpass("Password akun demo (min. 10 karakter): ")
if len(password) < 10:
    sys.exit("Password terlalu pendek. Gunakan minimal 10 karakter.")

app = create_app()
with app.app_context():
    for u in USERS:
        user = User.query.filter_by(email=u["email"]).first()
        if user is None:
            user = User(name=u["name"], email=u["email"], email_verified=True)
            db.session.add(user)
        user.set_password(password)
        user.is_active = True
        user.failed_logins, user.locked_until = 0, None
        role = Role.query.filter_by(name=u["role"]).first()
        if role not in user.roles:
            user.roles.append(role)
        db.session.flush()
        if u["role"] == "dokter" and user.doctor_profile is None:
            db.session.add(DoctorProfile(user_id=user.id, specialization="Dokter Umum", license_number="STR-0001"))
        if u["role"] == "pasien" and user.patient_profile is None:
            db.session.add(PatientProfile(user_id=user.id, medical_record_no="KC-" + secrets.token_hex(4).upper()))
    db.session.commit()
    print("Selesai. Akun demo siap (password sesuai yang kamu masukkan):")
    for u in USERS:
        print(f"  {u['role']:7} | {u['email']}")
