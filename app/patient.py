from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from flask_login import login_required
from app import db
from app.models import PatientProfile, Appointment, DoctorProfile, User
from app.services import APPT_FLOW, APPT_ACTIVE, APPT_HELP
from app.utils import roles_required
from datetime import datetime

patient_bp = Blueprint("patient", __name__)

@patient_bp.route("/")
@login_required
def home():
    if not current_user.has_role("pasien"):
        return redirect(url_for("main.dashboard"))
    profile = current_user.patient_profile
    appointments = Appointment.query.filter_by(patient_id=profile.id).order_by(Appointment.appointment_at.desc()).all()
    doctors = DoctorProfile.query.join(DoctorProfile.user).order_by(User.name).all()
    active = [a for a in appointments if a.status in APPT_ACTIVE]
    return render_template("patient/home.html", profile=profile, appointments=appointments, doctors=doctors,
                           active=active, flow=APPT_FLOW, help=APPT_HELP)

@patient_bp.route("/appointments", methods=["POST"])
@roles_required("pasien")
def create_appointment():
    profile = current_user.patient_profile
    try:
        when = datetime.fromisoformat(request.form.get("appointment_at", ""))
        doctor_id = request.form.get("doctor_id") or None
        if doctor_id and db.session.get(DoctorProfile, int(doctor_id)) is None:
            raise ValueError("dokter tidak ditemukan")
        complaint = request.form.get("complaint", "").strip()
        if len(complaint) < 5:
            flash("Tuliskan keluhan Anda (minimal 5 karakter) agar dokter dapat menilainya.", "error")
            return redirect(url_for("patient.home"))
        appointment = Appointment(patient_id=profile.id, doctor_id=int(doctor_id) if doctor_id else None,
                                  appointment_at=when, complaint=complaint[:1000])
        db.session.add(appointment)
        db.session.commit()
        flash("Keluhan terkirim. Status: Menunggu konfirmasi dokter.", "success")
    except (ValueError, TypeError):
        flash("Data kunjungan tidak valid.", "error")
    return redirect(url_for("patient.home"))
