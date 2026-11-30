from datetime import datetime, timedelta
from flask import Blueprint, render_template, redirect, url_for, current_app
from flask_login import login_required, current_user
from sqlalchemy import func
from app import db
from app.models import (User, PatientProfile, DoctorProfile, Appointment, Medicine, Banner, Article, Order)
from app.seed import CATEGORIES
from app.services import primary_role, expire_stale_orders
from app.ui import wib, day_label

main_bp = Blueprint("main", __name__)

PAID = ("Dibayar", "Diproses", "Selesai")


@main_bp.route("/favicon.ico")
@main_bp.route("/favicon.png")
def favicon():
    # Browser selalu meminta /favicon.ico di root domain; arahkan ke file statis.
    return current_app.send_static_file("favicon.ico")


@main_bp.route("/")
def root():
    # Buka http://127.0.0.1:5000/ langsung ke halaman login
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return redirect(url_for("auth.login"))


@main_bp.route("/beranda")
def index():
    if current_user.is_authenticated and primary_role(current_user) == "dokter":
        return redirect(url_for("doctor.overview"))   # beranda berisi etalase obat
    banners = Banner.query.filter_by(is_active=True).order_by(Banner.sort_order, Banner.id).all()
    meds = Medicine.query.filter_by(is_active=True).order_by(Medicine.name).all()
    featured = [m for m in meds if m.price > 0][:12]
    cats = [(c, e) for c, e in CATEGORIES if any(m.category == c for m in featured)]
    articles = Article.query.filter_by(is_published=True).order_by(Article.published_at.desc()).limit(4).all()
    return render_template("home/index.html", banners=banners, featured=featured, cats=cats, articles=articles)


@main_bp.route("/artikel")
def articles():
    items = Article.query.filter_by(is_published=True).order_by(Article.published_at.desc()).all()
    return render_template("home/articles.html", items=items)


@main_bp.route("/artikel/<slug>")
def article(slug):
    a = Article.query.filter_by(slug=slug, is_published=True).first_or_404()
    more = Article.query.filter(Article.id != a.id, Article.is_published.is_(True)).order_by(Article.published_at.desc()).limit(3).all()
    return render_template("home/article.html", a=a, more=more, paragraphs=[p.strip() for p in a.body.split("\n\n") if p.strip()])


@main_bp.route("/dashboard")
@login_required
def dashboard():
    role = primary_role(current_user)
    if role == "pasien":
        return redirect(url_for("patient.home"))
    if role == "dokter":
        return redirect(url_for("doctor.overview"))
    expire_stale_orders()

    today = wib(datetime.utcnow()).date()
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    start = datetime.combine(days[0], datetime.min.time()) - timedelta(hours=7)

    visits = {d: 0 for d in days}
    for (at,) in db.session.query(Appointment.appointment_at).filter(Appointment.appointment_at >= datetime.combine(days[0], datetime.min.time())):
        if at.date() in visits:
            visits[at.date()] += 1
    orders_by, revenue_by = {d: 0 for d in days}, {d: 0 for d in days}
    for o in Order.query.filter(Order.created_at >= start).all():
        d = wib(o.created_at).date()
        if d in orders_by:
            orders_by[d] += 1
            if o.status in PAID:
                revenue_by[d] += o.total
    chart = {
        "labels": [day_label(d) for d in days],
        "visits": list(visits.values()), "orders": list(orders_by.values()), "revenue": list(revenue_by.values()),
    }

    revenue_total = db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(Order.status.in_(PAID)).scalar()
    stats = {
        "patients": PatientProfile.query.count(),
        "doctors": DoctorProfile.query.count(),
        "queue": Appointment.query.filter(Appointment.status.in_(("Menunggu", "Dipanggil"))).count(),
        "appointments": Appointment.query.count(),
        "revenue": revenue_total,
        "to_process": Order.query.filter_by(status="Dibayar").count(),
        "pending_pay": Order.query.filter_by(status="Menunggu Pembayaran").count(),
    }
    low = Medicine.query.filter(Medicine.is_active.is_(True), Medicine.stock <= Medicine.minimum_stock).order_by(Medicine.stock).limit(3).all()
    low_count = Medicine.query.filter(Medicine.is_active.is_(True), Medicine.stock <= Medicine.minimum_stock).count()
    recent = Appointment.query.order_by(Appointment.created_at.desc()).limit(5).all()
    doctors = DoctorProfile.query.limit(4).all()

    events = []
    for o in Order.query.order_by(Order.created_at.desc()).limit(5).all():
        events.append((o.created_at, "pill", f"Pesanan {o.code} dari {o.recipient_name}", f"{o.status} • Rp {o.total:,}".replace(",", ".")))
    for a in Appointment.query.order_by(Appointment.created_at.desc()).limit(5).all():
        events.append((a.created_at, "calendar", f"Pengajuan kunjungan dari {a.patient.user.name}", a.status))
    for u in User.query.order_by(User.created_at.desc()).limit(5).all():
        events.append((u.created_at, "users", f"Akun baru terdaftar: {u.name}", ", ".join(r.name for r in u.roles)))
    events.sort(key=lambda e: e[0], reverse=True)

    return render_template("dashboard/index.html", stats=stats, chart=chart, low=low, low_count=low_count,
                           recent=recent, doctors=doctors, events=events[:6], role=role)