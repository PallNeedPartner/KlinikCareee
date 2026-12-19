"""Area dokter: antrean konsultasi, keluhan pasien (dengan alur status), dan riwayat pasien.

Dokter TIDAK memiliki akses toko obat. Fokusnya hanya tiga hal:
antrean yang ingin berkonsultasi, keluhan pasien, dan riwayat pasien.
"""
from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from sqlalchemy import or_, and_, func
from app import db
from app.models import Appointment, PatientProfile, MedicalRecord, User
from app.services import APPT_ACTIVE, APPT_TRANSITIONS
from app.ui import wib
from app.utils import roles_required

doctor_bp = Blueprint("doctor", __name__)

# Tab filter halaman Keluhan Pasien: (kunci, label, daftar status)
KELUHAN_TABS = [
    ("semua", "Semua", None),
    ("menunggu", "Menunggu", ("Menunggu",)),
    ("diproses", "Diproses", ("Dipanggil", "Diperiksa")),
    ("selesai", "Selesai", ("Selesai",)),
    ("ditolak", "Ditolak", ("Ditolak",)),
]


def _me():
    """Profil dokter yang sedang login (atau 403 bila belum punya profil)."""
    profile = current_user.doctor_profile
    if profile is None:
        abort(403)
    return profile


def _visible(query, me):
    """ANTREAN/TRIAGE: dokter melihat keluhan yang ditujukan kepadanya + yang belum ditentukan dokternya.

    Izin ini HANYA untuk melihat keluhan di antrean. Izin ini TIDAK boleh dipakai untuk
    membuka data klinis (rekam medis/riwayat pasien) -- lihat _assigned() dan _can_view_patient().
    """
    return query.filter(or_(Appointment.doctor_id == me.id, Appointment.doctor_id.is_(None)))


def _assigned(query, me):
    """DATA KLINIS: hanya appointment yang benar-benar ditugaskan ke dokter ini (doctor_id == dokter)."""
    return query.filter(Appointment.doctor_id == me.id)


def _can_view_patient(me, patient_id):
    """Dokter boleh membuka data klinis pasien hanya bila ia pernah/sedang ditugaskan menangani pasien itu
    (appointment dengan doctor_id = dirinya) atau pernah membuat rekam medis pasien tersebut.
    Appointment yang belum punya dokter (doctor_id NULL) TIDAK memberi hak akses."""
    has_appt = db.session.query(Appointment.id).filter(
        Appointment.patient_id == patient_id, Appointment.doctor_id == me.id).first()
    if has_appt:
        return True
    has_rec = db.session.query(MedicalRecord.id).filter(
        MedicalRecord.patient_id == patient_id, MedicalRecord.doctor_id == me.id).first()
    return has_rec is not None


def _get_appt(appt_id, me, lock=False):
    a = db.session.get(Appointment, appt_id, with_for_update=lock)
    if a is None or (a.doctor_id not in (None, me.id)):
        abort(404)
    return a


def _qno(a):
    return f"A{a.id:03d}"


# ------------------------------------------------------------------ Overview
@doctor_bp.route("/")
@roles_required("dokter")
def overview():
    me = _me()
    base = _visible(Appointment.query, me)
    now = datetime.utcnow()
    today = wib(now).date()
    start = datetime.combine(today, datetime.min.time()) - timedelta(hours=7)
    end = start + timedelta(days=1)

    stats = {
        "waiting": base.filter(Appointment.status == "Menunggu").count(),
        "processing": base.filter(Appointment.status.in_(("Dipanggil", "Diperiksa"))).count(),
        "done_today": base.filter(Appointment.status == "Selesai", Appointment.handled_at >= start,
                                  Appointment.handled_at < end).count(),
        "rejected": base.filter(Appointment.status == "Ditolak").count(),
        "patients": db.session.query(func.count(func.distinct(MedicalRecord.patient_id)))
                      .filter(MedicalRecord.doctor_id == me.id).scalar() or 0,
    }
    queue = (base.filter(Appointment.status.in_(APPT_ACTIVE))
             .order_by(Appointment.appointment_at).limit(5).all())
    latest = base.order_by(Appointment.created_at.desc()).limit(5).all()
    return render_template("doctor/overview.html", stats=stats, queue=queue, latest=latest, qno=_qno)


# ------------------------------------------------------------------ Antrean
@doctor_bp.route("/antrean")
@roles_required("dokter")
def queue():
    me = _me()
    items = (_visible(Appointment.query, me).filter(Appointment.status.in_(APPT_ACTIVE))
             .order_by(Appointment.appointment_at).all())
    groups = {
        "Diperiksa": [a for a in items if a.status == "Diperiksa"],
        "Dipanggil": [a for a in items if a.status == "Dipanggil"],
        "Menunggu": [a for a in items if a.status == "Menunggu"],
    }
    return render_template("doctor/queue.html", groups=groups, total=len(items), qno=_qno)


# ------------------------------------------------------------------ Keluhan pasien
@doctor_bp.route("/keluhan")
@roles_required("dokter")
def complaints():
    me = _me()
    tab = request.args.get("status", "semua")
    q = request.args.get("q", "").strip()
    base = _visible(Appointment.query, me)

    counts = {}
    for key, _label, statuses in KELUHAN_TABS:
        c = base if statuses is None else base.filter(Appointment.status.in_(statuses))
        counts[key] = c.count()

    query = base.join(PatientProfile, Appointment.patient_id == PatientProfile.id).join(User, PatientProfile.user_id == User.id)
    statuses = next((st for key, _l, st in KELUHAN_TABS if key == tab), None)
    if statuses:
        query = query.filter(Appointment.status.in_(statuses))
    if q:
        like = f"%{q}%"
        # Nama/No. RM hanya dicari pada keluhan yang SUDAH ditugaskan ke dokter ini; keluhan unassigned
        # hanya bisa dicari lewat isi keluhan (agar pencarian tidak membuka identitas pasien yang disamarkan).
        query = query.filter(or_(
            Appointment.complaint.ilike(like),
            and_(Appointment.doctor_id == me.id,
                 or_(User.name.ilike(like), PatientProfile.medical_record_no.ilike(like)))))
    items = query.order_by(Appointment.created_at.desc()).limit(100).all()
    return render_template("doctor/complaints.html", items=items, tabs=KELUHAN_TABS, tab=tab, q=q,
                           counts=counts, qno=_qno)


# ------------------------------------------------------------------ Detail konsultasi
@doctor_bp.route("/konsultasi/<int:appt_id>")
@roles_required("dokter")
def consult(appt_id):
    me = _me()
    a = _get_appt(appt_id, me)
    # Hanya rekam medis & kunjungan lain yang DITANGANI dokter ini (bukan seluruh riwayat pasien).
    records = (MedicalRecord.query.filter_by(patient_id=a.patient_id, doctor_id=me.id)
               .order_by(MedicalRecord.created_at.desc()).limit(10).all())
    others = (_assigned(Appointment.query, me)
              .filter(Appointment.patient_id == a.patient_id, Appointment.id != a.id)
              .order_by(Appointment.appointment_at.desc()).limit(10).all())
    return render_template("doctor/consult.html", a=a, records=records, others=others, qno=_qno,
                           next_steps=APPT_TRANSITIONS.get(a.status, []))


@doctor_bp.post("/konsultasi/<int:appt_id>/aksi")
@roles_required("dokter")
def consult_action(appt_id):
    """Ubah status keluhan: terima/panggil, mulai periksa, selesai (+ rekam medis), atau tolak."""
    me = _me()
    a = _get_appt(appt_id, me, lock=True)   # kunci baris: dua dokter tidak bisa mengklaim keluhan yang sama
    target = request.form.get("to", "")
    back = request.form.get("back") or ""
    if not back.startswith("/") or back.startswith("//"):
        back = url_for("doctor.consult", appt_id=a.id)

    if target not in APPT_TRANSITIONS.get(a.status, []):
        flash(f"Status \"{a.status}\" tidak dapat diubah menjadi \"{target}\".", "error")
        return redirect(back)

    if target == "Ditolak":
        reason = request.form.get("reason", "").strip()
        if len(reason) < 5:
            flash("Tuliskan alasan penolakan (minimal 5 karakter) agar pasien memahaminya.", "error")
            return redirect(back)
        a.rejection_reason = reason[:500]

    if target == "Selesai":
        diagnosis = request.form.get("diagnosis", "").strip()
        if not diagnosis:
            flash("Diagnosis wajib diisi sebelum konsultasi diselesaikan.", "error")
            return redirect(url_for("doctor.consult", appt_id=a.id))
        db.session.add(MedicalRecord(
            patient_id=a.patient_id, doctor_id=me.id, appointment_id=a.id, complaint=a.complaint,
            diagnosis=diagnosis, treatment=request.form.get("treatment", "").strip() or None,
            notes=request.form.get("notes", "").strip() or None))

    if a.doctor_id is None:   # dokter yang pertama merespons otomatis menjadi penanggung jawab
        a.doctor_id = me.id
    a.status = target
    a.handled_at = datetime.utcnow()
    db.session.commit()
    flash({"Dipanggil": "Keluhan diterima — pasien dipanggil.", "Diperiksa": "Pemeriksaan dimulai.",
           "Selesai": "Konsultasi selesai dan rekam medis tersimpan.",
           "Ditolak": "Keluhan ditolak. Alasan akan terlihat oleh pasien."}[target], "success")
    if target in ("Selesai", "Ditolak") and "konsultasi" in back:
        return redirect(url_for("doctor.queue"))
    return redirect(back)


# ------------------------------------------------------------------ Riwayat pasien
@doctor_bp.route("/pasien")
@roles_required("dokter")
def patients():
    me = _me()
    q = request.args.get("q", "").strip()
    # Pasien yang ditugaskan ke dokter ini atau pernah dibuatkan rekam medis olehnya.
    # Keluhan unassigned TIDAK membuat pasien masuk daftar ini.
    appt_ids = [r[0] for r in _assigned(db.session.query(Appointment.patient_id), me).distinct()]
    rec_ids = [r[0] for r in db.session.query(MedicalRecord.patient_id).filter(MedicalRecord.doctor_id == me.id).distinct()]
    ids = set(appt_ids) | set(rec_ids)
    query = PatientProfile.query.join(User, PatientProfile.user_id == User.id)
    if not ids:
        items = []
    else:
        query = query.filter(PatientProfile.id.in_(ids))
        if q:
            like = f"%{q}%"
            query = query.filter(or_(User.name.ilike(like), PatientProfile.medical_record_no.ilike(like)))
        items = query.order_by(User.name).limit(100).all()

    meta = {}
    for p in items:
        last = (_assigned(Appointment.query, me).filter(Appointment.patient_id == p.id)
                .order_by(Appointment.appointment_at.desc()).first())
        meta[p.id] = {"last": last,
                      "records": MedicalRecord.query.filter_by(patient_id=p.id, doctor_id=me.id).count()}
    return render_template("doctor/patients.html", items=items, q=q, meta=meta)


@doctor_bp.route("/pasien/<int:patient_id>")
@roles_required("dokter")
def patient_detail(patient_id):
    me = _me()
    p = db.session.get(PatientProfile, patient_id)
    if p is None:
        abort(404)
    # Otorisasi per pasien: harus benar-benar ditugaskan / pernah membuat rekam medis (BUKAN sekadar keluhan unassigned)
    if not _can_view_patient(me, p.id):
        abort(403)
    # Batasi query: hanya rekam medis & keluhan yang ditangani dokter ini
    records = (MedicalRecord.query.filter_by(patient_id=p.id, doctor_id=me.id)
               .order_by(MedicalRecord.created_at.desc()).all())
    appts = (_assigned(Appointment.query, me).filter(Appointment.patient_id == p.id)
             .order_by(Appointment.appointment_at.desc()).all())
    age = None
    if p.birth_date:
        t = wib(datetime.utcnow()).date()
        age = t.year - p.birth_date.year - ((t.month, t.day) < (p.birth_date.month, p.birth_date.day))
    return render_template("doctor/patient_detail.html", p=p, records=records, appts=appts, age=age, qno=_qno)
