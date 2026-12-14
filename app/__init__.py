import os
from flask import Flask, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect
from dotenv import load_dotenv
from werkzeug.middleware.proxy_fix import ProxyFix

load_dotenv()
db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()

def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-this-secret")
    db_url = os.getenv(
        "DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/klinikcare"
    )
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
    app.jinja_env.filters.update(rupiah=ui.rupiah, tanggal=ui.tanggal, wib=ui.wib)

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
