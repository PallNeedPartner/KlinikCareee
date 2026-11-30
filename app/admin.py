
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import current_user
from app import db
from app.models import (User, Role, DoctorProfile, PatientProfile, Appointment, MedicalRecord,
                        Medicine, Banner, Order)
from app.seed import CATEGORIES
from app.services import TRANSITIONS, cancel_order, expire_stale_orders
from app.ui import safe_color
from app.utils import roles_required
from datetime import datetime

admin_bp = Blueprint("admin", __name__)

def _int(value, default=0, minimum=0):
    try:
        return max(minimum, int(value))
    except (TypeError, ValueError):
        return default

def _hex(value, default):
    return safe_color((value or "").strip(), default)

# ------------------------------------------------------------------
# Pengguna
# ------------------------------------------------------------------

@admin_bp.route("/users", methods=["GET", "POST"])
@roles_required("admin")
def users():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        role_name = request.form.get("role", "")
        password = request.form.get("password", "")

        role = Role.query.filter_by(name=role_name).first()

        if (
            not name
            or not email
            or len(password) < 10
            or not role
            or role_name == "admin"
        ):
            flash(
                "Data tidak valid. Password minimal 10 karakter; "
                "role admin dibuat melalui proses terpisah.",
                "error"
            )

        elif User.query.filter_by(email=email).first():

            flash("Email sudah digunakan.", "error")

        else:

            try:
                user = User(name=name, email=email)
                user.set_password(password)
                user.roles.append(role)

                db.session.add(user)
                db.session.flush()

                if role_name == "dokter":
                    db.session.add(DoctorProfile(user_id=user.id))

                db.session.commit()

                flash("Pengguna berhasil ditambahkan.", "success")

            except Exception:
                db.session.rollback()
                flash("Gagal menambahkan pengguna.", "error")

        return redirect(url_for("admin.users"))

    return render_template(
        "admin/users.html",
        users=User.query.order_by(User.created_at.desc()).all(),
        roles=Role.query.filter(Role.name != "admin").all(),
        role_labels={
            "dokter": "Dokter",
            "perawat": "Perawat",
            "resepsionis": "Resepsionis",
            "kasir": "Kasir",
            "pasien": "Pasien"
        }
    )


# ------------------------------------------------------------------
# Nonaktifkan pengguna
# ------------------------------------------------------------------

@admin_bp.post("/users/<int:user_id>/delete")
@roles_required("admin")
def delete_user(user_id):

    user = db.session.get(User, user_id)

    if user is None:
        flash("Pengguna tidak ditemukan.", "error")
        return redirect(url_for("admin.users"))

    if user.id == current_user.id:
        flash("Anda tidak dapat menonaktifkan akun sendiri.", "error")
        return redirect(url_for("admin.users"))

    if any(role.name == "admin" for role in user.roles):
        flash("Akun administrator tidak dapat dinonaktifkan melalui menu ini.", "error")
        return redirect(url_for("admin.users"))

    try:
        user.is_active = False
        db.session.commit()

        flash(
            f"Akun {user.name} berhasil dinonaktifkan. "
            "Seluruh riwayat data tetap tersimpan.",
            "success"
        )

    except Exception:
        db.session.rollback()
        flash("Gagal menonaktifkan akun pengguna.", "error")

    return redirect(url_for("admin.users"))

# ------------------------------------------------------------------
# Aktifkan kembali pengguna
# ------------------------------------------------------------------

@admin_bp.post("/users/<int:user_id>/activate")
@roles_required("admin")
def activate_user(user_id):

    user = db.session.get(User, user_id)

    if user is None:
        flash("Pengguna tidak ditemukan.", "error")
        return redirect(url_for("admin.users"))

    if any(role.name == "admin" for role in user.roles):
        flash("Akun administrator tidak dapat diubah melalui menu ini.", "error")
        return redirect(url_for("admin.users"))

    try:
        user.is_active = True
        db.session.commit()

        flash(
            f"Akun {user.name} berhasil diaktifkan kembali.",
            "success"
        )

    except Exception:
        db.session.rollback()
        flash("Gagal mengaktifkan akun pengguna.", "error")

    return redirect(url_for("admin.users"))

# ------------------------------------------------------------------
# Hapus permanen pengguna
# ------------------------------------------------------------------

@admin_bp.post("/users/<int:user_id>/remove")
@roles_required("admin")
def remove_user(user_id):
    """Hapus akun secara permanen.

    Dilindungi: tidak bisa menghapus diri sendiri / akun admin, dan akun yang punya
    pesanan obat atau rekam medis TIDAK boleh dihapus (data keuangan & klinis harus
    tetap utuh) -> gunakan "Nonaktifkan" untuk akun tersebut.
    """
    user = db.session.get(User, user_id)

    if user is None:
        flash("Pengguna tidak ditemukan.", "error")
        return redirect(url_for("admin.users"))

    if user.id == current_user.id:
        flash("Anda tidak dapat menghapus akun sendiri.", "error")
        return redirect(url_for("admin.users"))

    if user.has_role("admin"):
        flash("Akun administrator tidak dapat dihapus melalui menu ini.", "error")
        return redirect(url_for("admin.users"))

    name = user.name
    patient = user.patient_profile
    doctor = user.doctor_profile

    has_orders = Order.query.filter_by(user_id=user.id).count() > 0
    has_records = False
    if patient:
        has_records = MedicalRecord.query.filter_by(patient_id=patient.id).count() > 0
    if doctor:
        has_records = has_records or MedicalRecord.query.filter_by(doctor_id=doctor.id).count() > 0

    if has_orders or has_records:
        reason = "riwayat pesanan obat" if has_orders else "rekam medis"
        flash(
            f"{name} tidak dapat dihapus karena memiliki {reason}. "
            "Gunakan tombol Nonaktifkan agar datanya tetap tersimpan.",
            "error"
        )
        return redirect(url_for("admin.users"))

    try:
        if patient:
            Appointment.query.filter_by(patient_id=patient.id).delete(synchronize_session=False)
            db.session.delete(patient)
        if doctor:
            # janji temu yang menunjuk dokter ini dilepas, bukan dihapus
            Appointment.query.filter_by(doctor_id=doctor.id).update({"doctor_id": None}, synchronize_session=False)
            db.session.delete(doctor)
        db.session.flush()

        user.roles.clear()
        db.session.delete(user)
        db.session.commit()
        flash(f"Akun {name} berhasil dihapus permanen.", "success")

    except Exception:
        db.session.rollback()
        flash("Gagal menghapus akun pengguna.", "error")

    return redirect(url_for("admin.users"))

# ------------------------------------------------------------------
# Obat / farmasi
# ------------------------------------------------------------------

def _fill_medicine(item):

    f = request.form

    item.name = f.get("name", "").strip()
    item.category = f.get("category", "").strip() or None
    item.unit = f.get("unit", "").strip() or "strip"
    item.packaging = f.get("packaging", "").strip() or None
    item.manufacturer = f.get("manufacturer", "").strip() or None

    item.price = _int(f.get("price"), 0)
    item.stock = _int(f.get("stock"), 0)
    item.minimum_stock = _int(f.get("minimum_stock"), 5)

    item.description = f.get("description", "").strip() or None
    item.indications = f.get("indications", "").strip() or None
    item.dosage = f.get("dosage", "").strip() or None
    item.side_effects = f.get("side_effects", "").strip() or None
    item.warnings = f.get("warnings", "").strip() or None

    item.emoji = (f.get("emoji", "").strip() or "💊")[:8]
    item.color = _hex(f.get("color"), "#0D9488")

    item.requires_prescription = (
        f.get("requires_prescription") == "on"
    )

    return item

@admin_bp.route("/medicines", methods=["GET", "POST"])
@roles_required("admin", "perawat")
def medicines():

    if request.method == "POST":

        item = _fill_medicine(Medicine())

        if not item.name:

            flash("Nama obat wajib diisi.", "error")

        else:

            db.session.add(item)
            db.session.commit()

            flash("Data obat disimpan.", "success")

        return redirect(url_for("admin.medicines"))

    return render_template(
        "admin/medicines.html",
        medicines=Medicine.query.order_by(Medicine.name).all(),
        categories=CATEGORIES,
        item=None
    )

@admin_bp.route("/medicines/<int:med_id>/edit", methods=["GET", "POST"])
@roles_required("admin", "perawat")
def medicine_edit(med_id):

    item = db.get_or_404(Medicine, med_id)

    if request.method == "POST":

        _fill_medicine(item)

        if not item.name:

            flash("Nama obat wajib diisi.", "error")

        else:

            db.session.commit()
            flash("Perubahan disimpan.", "success")

            return redirect(url_for("admin.medicines"))

    return render_template(
        "admin/medicines.html",
        medicines=Medicine.query.order_by(Medicine.name).all(),
        categories=CATEGORIES,
        item=item
    )

@admin_bp.post("/medicines/<int:med_id>/toggle")
@roles_required("admin", "perawat")
def medicine_toggle(med_id):

    item = db.get_or_404(Medicine, med_id)

    item.is_active = not item.is_active

    db.session.commit()

    flash(
        f"{item.name} "
        f"{'ditampilkan di toko' if item.is_active else 'disembunyikan dari toko'}.",
        "success"
    )

    return redirect(url_for("admin.medicines"))

# ------------------------------------------------------------------
# Pesanan obat
# ------------------------------------------------------------------

@admin_bp.get("/orders")
@roles_required("admin", "kasir")
def orders():

    expire_stale_orders()

    status = request.args.get("status", "")

    q = Order.query

    if status:
        q = q.filter_by(status=status)

    counts = {
        s: Order.query.filter_by(status=s).count()
        for s in (
            "Menunggu Pembayaran",
            "Dibayar",
            "Diproses",
            "Selesai",
            "Dibatalkan"
        )
    }

    return render_template(
        "admin/orders.html",
        orders=q.order_by(Order.created_at.desc()).limit(200).all(),
        status=status,
        counts=counts,
        transitions=TRANSITIONS
    )

@admin_bp.post("/orders/<int:order_id>/status")
@roles_required("admin", "kasir")
def order_status(order_id):

    order = db.get_or_404(Order, order_id)

    new = request.form.get("status", "")

    if new not in TRANSITIONS.get(order.status, []):

        flash("Perubahan status tidak diizinkan.", "error")

    elif new == "Dibatalkan":

        cancel_order(order)
        db.session.commit()

        flash(
            f"Pesanan {order.code} dibatalkan, stok dikembalikan.",
            "success"
        )

    else:

        order.status = new

        if new == "Dibayar":
            order.paid_at = datetime.utcnow()

        db.session.commit()

        flash(
            f"Status pesanan {order.code} diubah menjadi {new}.",
            "success"
        )

    return redirect(request.referrer or url_for("admin.orders"))

# ------------------------------------------------------------------
# Banner
# ------------------------------------------------------------------

@admin_bp.route("/banners", methods=["GET", "POST"])
@roles_required("admin")
def banners():

    if request.method == "POST":

        f = request.form

        cta_url = f.get("cta_url", "").strip()

        if not f.get("title", "").strip():

            flash("Judul banner wajib diisi.", "error")

        elif cta_url and not (
            (
                cta_url.startswith("/")
                and not cta_url.startswith("//")
            )
            or cta_url.startswith("https://")
        ):

            flash(
                "Link tombol harus diawali / (halaman internal) "
                "atau https://.",
                "error"
            )

        else:

            db.session.add(
                Banner(
                    tag=f.get("tag", "").strip()[:60],
                    title=f.get("title").strip()[:160],
                    subtitle=f.get("subtitle", "").strip()[:300],
                    cta_text=f.get("cta_text", "").strip()[:60],
                    cta_url=cta_url[:200],
                    color_from=_hex(
                        f.get("color_from"),
                        "#0D9488"
                    ),
                    color_to=_hex(
                        f.get("color_to"),
                        "#0F2747"
                    ),
                    emoji=(
                        f.get("emoji", "").strip() or "✨"
                    )[:8],
                    sort_order=_int(
                        f.get("sort_order"),
                        0
                    ),
                )
            )

            db.session.commit()

            flash("Banner ditambahkan.", "success")

        return redirect(url_for("admin.banners"))

    return render_template(
        "admin/banner.html",
        banners=Banner.query.order_by(
            Banner.sort_order,
            Banner.id
        ).all()
    )

@admin_bp.post("/banners/<int:banner_id>/toggle")
@roles_required("admin")
def banner_toggle(banner_id):

    b = db.get_or_404(Banner, banner_id)

    b.is_active = not b.is_active

    db.session.commit()

    return redirect(url_for("admin.banners"))

@admin_bp.post("/banners/<int:banner_id>/delete")
@roles_required("admin")
def banner_delete(banner_id):

    db.session.delete(
        db.get_or_404(Banner, banner_id)
    )

    db.session.commit()

    flash("Banner dihapus.", "success")

    return redirect(url_for("admin.banners"))