import os
import secrets
import logging
from flask import Flask, session, flash, redirect, request, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv
from werkzeug.middleware.proxy_fix import ProxyFix

load_dotenv()
log = logging.getLogger(__name__)
db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

# Nilai SECRET_KEY contoh/lemah yang tidak boleh dipakai.
WEAK_SECRETS = {"", "change-this-secret", "ganti-dengan-string-acak-panjang", "secret", "changeme"}
DEV_DATABASE_URL = "postgresql+psycopg://postgres:postgres@localhost:5432/klinikcare"


def _is_production():
    """Production = berjalan di Vercel atau APP_ENV=production."""
    return bool(os.getenv("VERCEL")) or os.getenv("APP_ENV", "").strip().lower() == "production"


def _resolve_secret_key(production):
    """Tidak ada fallback secret yang tertanam di kode.

    - Production: SECRET_KEY wajib diatur, kuat (>= 32 karakter), dan bukan nilai contoh. Jika tidak, aplikasi menolak start.
    - Lokal/dev: bila kosong, dibuat acak per proses (sesi hilang saat restart) beserta peringatan.
    """
    key = os.getenv("SECRET_KEY", "").strip()
    weak = key.lower() in WEAK_SECRETS or key.startswith("isi_")
    if production:
        if weak or len(key) < 32:
            raise RuntimeError(
                "SECRET_KEY wajib diatur di production (acak, minimal 32 karakter, bukan nilai contoh). "
                "Buat dengan: python -c \"import secrets; print(secrets.token_hex(32))\"")
        return key
    if weak:
        log.warning("SECRET_KEY belum diatur: memakai kunci acak sementara (hanya untuk development).")
        return secrets.token_hex(32)
    return key


def create_app():
    app = Flask(__name__)
    production = _is_production()
    app.config["SECRET_KEY"] = _resolve_secret_key(production)
    db_url = os.getenv("DATABASE_URL", "").strip()
    if not db_url:
        if production:
            raise RuntimeError("DATABASE_URL wajib diatur di production.")
        db_url = DEV_DATABASE_URL
    # Neon/Supabase/Vercel memberi "postgres://" atau "postgresql://"; SQLAlchemy + psycopg3 butuh "postgresql+psycopg://"
    if db_url.startswith("postgres://"):
        db_url = db_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif db_url.startswith("postgresql://"):
        db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = db_url
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
        "connect_args": {"connect_timeout": 20} if db_url.startswith("postgresql") else {},
    }
    # Di belakang proxy Vercel (HTTPS) supaya url_for & cookie secure benar
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "true" if os.getenv("VERCEL") else "false").lower() == "true"

    app.config["PAYMENT_MODE"] = os.getenv("PAYMENT_MODE", "simulation")  # simulation | gateway
    app.config["SEED_DEMO_DATA"] = os.getenv("SEED_DEMO_DATA", "true").lower() == "true"

    db.init_app(app)
    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Silakan masuk untuk melanjutkan."

    @login_manager.unauthorized_handler
    def _unauthorized():
        """Belum login. `next` hanya disertakan untuk GET: setelah login, pengguna dikembalikan ke halaman yang bisa
        dibuka lewat GET. Untuk POST (mis. kirim keluhan) `next` ke rute khusus-POST akan berujung 405 Method Not Allowed."""
        flash(login_manager.login_message, "info")
        if request.method == "GET":
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return redirect(url_for("auth.login"))
    csrf.init_app(app)

    from app.models import User
    from app.auth import auth_bp
    from app.main import main_bp
    from app.admin import admin_bp
    from app.patient import patient_bp
    from app.ai import ai_bp
    from app.shop import shop_bp
    from app.doctor import doctor_bp
    from app import ui, services, seed

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(shop_bp)
    app.register_blueprint(doctor_bp, url_prefix="/dokter")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(patient_bp, url_prefix="/portal")
    app.register_blueprint(ai_bp, url_prefix="/ai")

    app.jinja_env.globals.update(
        icon=ui.icon, med_art=ui.art, chip=ui.chip, spark=ui.spark, safe_color=ui.safe_color,
        role_labels=ui.ROLE_LABELS, payment_methods=services.PAYMENT_METHODS,
    )
    app.jinja_env.filters.update(rupiah=ui.rupiah, tanggal=ui.tanggal, wib=ui.wib,
                                 mask_name=ui.mask_name, mask_rm=ui.mask_rm, umur=ui.umur)

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    @app.context_processor
    def inject_globals():
        # Semua pengguna yang login (termasuk pasien) memakai layout ber-sidebar yang bisa dibuka-tutup.
        shell, role, waiting = "layouts/site.html", None, 0
        if current_user.is_authenticated:
            role = services.primary_role(current_user)
            shell = "layouts/staff.html"
            if role == "dokter" and current_user.doctor_profile is not None:
                from app.models import Appointment
                from sqlalchemy import or_
                me = current_user.doctor_profile
                waiting = Appointment.query.filter(
                    Appointment.status == "Menunggu",
                    or_(Appointment.doctor_id == me.id, Appointment.doctor_id.is_(None))).count()
        return {
            "queue_waiting": waiting,
            "can_shop": role != "dokter",
            "app_name": "KlinikCare",
            "shell": shell,
            "user_role": role,
            "cart_count": services.cart_count(),
            "today_label": ui.hari_ini(),
        }

    with app.app_context():
        _init_database(app)

    return app


def _init_database(app):
    """Buat tabel + seed. Pakai advisory lock Postgres agar beberapa instance
    yang start bersamaan (Vercel) tidak berebut dan saling bikin error."""
    from sqlalchemy import text
    is_pg = db.engine.dialect.name == "postgresql"
    conn = None
    try:
        if is_pg:
            conn = db.engine.connect()
            conn.execute(text("SELECT pg_advisory_lock(727001)"))
        for attempt in range(3):
            try:
                db.create_all()
                seed.ensure_columns()
                seed.seed_roles()  # peran saja; tidak ada admin default
                seed.secure_legacy_demo_accounts()
                if app.config["SEED_DEMO_DATA"]:
                    seed.seed_demo()
                if os.getenv("SEED_DEMO_USERS", "false").lower() == "true":
                    seed.seed_demo_users()
                break
            except Exception:
                db.session.rollback()
                if attempt == 2:
                    raise
    finally:
        if conn is not None:
            try:
                conn.execute(text("SELECT pg_advisory_unlock(727001)"))
            finally:
                conn.close()
