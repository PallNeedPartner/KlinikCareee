
import re
import secrets

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session
)

from datetime import datetime, timedelta

from flask_login import (
    login_user,
    logout_user,
    current_user,
    login_required
)

from app import db
from app.models import User, Role, PatientProfile

auth_bp = Blueprint("auth", __name__)

MAX_FAILED_LOGINS = 5   # percobaan salah berturut-turut
LOCK_MINUTES = 15       # lama akun dikunci

# ------------------------------------------------------------------
# LOGIN
# ------------------------------------------------------------------

@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    # Jika pengguna sudah login, arahkan ke dashboard
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        # Periksa apakah akun ditemukan
        if user:

            # Pembatasan percobaan login (BUG-02)
            if user.locked_until and user.locked_until > datetime.utcnow():
                minutes = int((user.locked_until - datetime.utcnow()).total_seconds() // 60) + 1
                flash(
                    f"Terlalu banyak percobaan masuk. Coba lagi dalam {minutes} menit.",
                    "error"
                )
                return render_template("auth/login.html")

            # Periksa status akun
            if not user.is_active:

                flash(
                    "Akun Anda telah dinonaktifkan oleh administrator. "
                    "Silakan hubungi pihak klinik untuk informasi lebih lanjut.",
                    "error"
                )

            # Periksa password
            elif user.check_password(password):

                user.failed_logins = 0
                user.locked_until = None
                db.session.commit()

                login_user(user)

                flash(
                    f"Selamat datang kembali, {user.name}!",
                    "success"
                )

                # Redirect ke halaman sebelumnya jika aman
                nxt = request.args.get("next", "")

                if nxt.startswith("/") and not nxt.startswith("//"):
                    return redirect(nxt)

                return redirect(url_for("main.dashboard"))

            else:

                user.failed_logins = (user.failed_logins or 0) + 1
                if user.failed_logins >= MAX_FAILED_LOGINS:
                    user.locked_until = datetime.utcnow() + timedelta(minutes=LOCK_MINUTES)
                    user.failed_logins = 0
                db.session.commit()

                flash(
                    "Email atau password tidak sesuai.",
                    "error"
                )

        else:

            flash(
                "Email atau password tidak sesuai.",
                "error"
            )

    return render_template("auth/login.html")

# ------------------------------------------------------------------
# SIGN UP / REGISTRASI PASIEN
# ------------------------------------------------------------------

@auth_bp.route("/signup", methods=["GET", "POST"])
def signup():

    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Validasi nama dan email
        if not name or not re.match(
            r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
            email
        ):

            flash(
                "Nama dan alamat email yang valid wajib diisi.",
                "error"
            )

        # Validasi password
        elif len(password) < 10:

            flash(
                "Password minimal 10 karakter.",
                "error"
            )

        # Periksa email duplikat
        elif User.query.filter_by(email=email).first():

            flash(
                "Email sudah terdaftar.",
                "error"
            )

        else:

            try:

                # Cari role pasien
                patient_role = Role.query.filter_by(
                    name="pasien"
                ).first()

                if not patient_role:
                    flash(
                        "Role pasien belum tersedia. Hubungi administrator.",
                        "error"
                    )
                    return redirect(url_for("auth.signup"))

                # Buat akun pasien
                user = User(
                    name=name,
                    email=email
                )

                user.set_password(password)
                user.roles.append(patient_role)

                db.session.add(user)
                db.session.flush()

                # Buat profil pasien
                patient_profile = PatientProfile(
                    user_id=user.id,
                    medical_record_no=(
                        "KC-" + secrets.token_hex(4).upper()
                    )
                )

                db.session.add(patient_profile)

                db.session.commit()

                # Login otomatis setelah registrasi
                login_user(user)

                flash(
                    "Akun berhasil dibuat. Selamat datang di KlinikCare.",
                    "success"
                )

                return redirect(url_for("patient.home"))

            except Exception:

                db.session.rollback()

                flash(
                    "Registrasi gagal. Silakan coba kembali.",
                    "error"
                )

    return render_template("auth/signup.html")

# ------------------------------------------------------------------
# LOGOUT
# ------------------------------------------------------------------

@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():

    """
    Keluar dari akun.
    Menggunakan POST dan CSRF agar tidak dapat dipicu
    secara sembarangan melalui tautan eksternal.
    """

    logout_user()

    # Hapus session keranjang
    session.pop("cart", None)

    flash(
        "Kamu sudah keluar. Sampai jumpa kembali!",
        "success"
    )

    return redirect(url_for("main.index"))

# ------------------------------------------------------------------
# LOGOUT GET
# ------------------------------------------------------------------

@auth_bp.route("/logout", methods=["GET"])
def logout_get():

    """
    Mengarahkan link lama /logout ke halaman utama.
    Logout sebenarnya tetap harus menggunakan POST.
    """

    return redirect(url_for("main.index"))