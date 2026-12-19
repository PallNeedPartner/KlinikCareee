"""Toko obat: katalog, detail, keranjang, checkout, pembayaran, dan pesanan."""
import re
from datetime import datetime
from flask import (Blueprint, render_template, request, redirect, url_for, flash,
                   session, abort, current_app)
from flask_login import login_required, current_user
from sqlalchemy import or_
from app import db
from app.models import Medicine, Order, OrderItem
from app.seed import CATEGORIES
from app.services import (MAX_QTY, PAYMENT_METHODS, FREE_SHIPPING_MIN, SHIPPING_FEE, cart_lines, get_cart,
                          shipping_for, new_order_code, new_payment_ref, new_order_expiry,
                          cancel_order, expire_stale_orders)

shop_bp = Blueprint("shop", __name__)


@shop_bp.before_request
def _block_doctors():
    """Role dokter tidak dapat membeli obat: seluruh toko, keranjang, checkout, dan pesanan ditutup."""
    from app.services import primary_role
    if current_user.is_authenticated and primary_role(current_user) == "dokter":
        flash("Role dokter tidak memiliki akses ke toko obat. Gunakan menu Antrean, Keluhan, dan Riwayat Pasien.", "error")
        return redirect(url_for("doctor.overview"))


def _safe_next(default):
    nxt = request.form.get("next") or ""
    return nxt if nxt.startswith("/") and not nxt.startswith("//") else default


def _qty(raw, default=1):
    try:
        return max(0, min(int(raw), MAX_QTY))
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------ Katalog
@shop_bp.route("/obat")
def catalog():
    q = request.args.get("q", "").strip()
    cat = request.args.get("kategori", "").strip()
    sort = request.args.get("urut", "nama")
    query = Medicine.query.filter_by(is_active=True)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Medicine.name.ilike(like), Medicine.category.ilike(like),
                                 Medicine.indications.ilike(like), Medicine.description.ilike(like)))
    if cat:
        query = query.filter(Medicine.category == cat)
    order = {"termurah": Medicine.price.asc(), "termahal": Medicine.price.desc()}.get(sort, Medicine.name.asc())
    medicines = query.order_by(order).all()
    counts = {c: Medicine.query.filter_by(is_active=True, category=c).count() for c, _ in CATEGORIES}
    return render_template("shop/catalog.html", medicines=medicines, categories=CATEGORIES, counts=counts,
                           q=q, cat=cat, sort=sort)


@shop_bp.route("/obat/<int:med_id>")
def detail(med_id):
    m = db.get_or_404(Medicine, med_id)
    if not m.is_active:
        abort(404)
    related = (Medicine.query.filter(Medicine.is_active.is_(True), Medicine.category == m.category, Medicine.id != m.id)
               .limit(4).all())
    return render_template("shop/detail.html", m=m, related=related, max_qty=MAX_QTY)


# ------------------------------------------------------------------ Keranjang
@shop_bp.post("/keranjang/tambah/<int:med_id>")
def cart_add(med_id):
    m = db.get_or_404(Medicine, med_id)
    if not m.purchasable:
        flash("Produk ini tidak dapat dibeli secara online (stok habis atau memerlukan resep dokter).", "error")
        return redirect(_safe_next(url_for("shop.detail", med_id=m.id)))
    cart = dict(get_cart())
    key = str(m.id)
    new_qty = min(cart.get(key, 0) + (_qty(request.form.get("qty"), 1) or 1), MAX_QTY, m.stock)
    cart[key] = new_qty
    session["cart"] = cart
    if request.form.get("buy_now"):
        return redirect(url_for("shop.cart"))
    flash(f"{m.name} ditambahkan ke keranjang.", "success")
    return redirect(_safe_next(url_for("shop.cart")))


@shop_bp.get("/keranjang")
def cart():
    lines, subtotal = cart_lines()
    return render_template("shop/cart.html", lines=lines, subtotal=subtotal, max_qty=MAX_QTY,
                           can_checkout=bool(lines) and all(l["ok"] for l in lines),
                           free_min=FREE_SHIPPING_MIN)


@shop_bp.post("/keranjang/ubah/<int:med_id>")
def cart_update(med_id):
    cart = dict(get_cart())
    qty = _qty(request.form.get("qty"), 1)
    if qty <= 0:
        cart.pop(str(med_id), None)
    elif str(med_id) in cart:
        cart[str(med_id)] = qty
    session["cart"] = cart
    return redirect(url_for("shop.cart"))


@shop_bp.post("/keranjang/hapus/<int:med_id>")
def cart_remove(med_id):
    cart = dict(get_cart())
    cart.pop(str(med_id), None)
    session["cart"] = cart
    return redirect(url_for("shop.cart"))


# ------------------------------------------------------------------ Checkout
@shop_bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    lines, subtotal = cart_lines()
    if not lines:
        flash("Keranjang kamu masih kosong.", "error")
        return redirect(url_for("shop.catalog"))
    if not all(l["ok"] for l in lines):
        flash("Beberapa produk di keranjang tidak tersedia. Periksa kembali keranjang kamu.", "error")
        return redirect(url_for("shop.cart"))

    profile = getattr(current_user, "patient_profile", None)
    form = {
        "name": current_user.name, "phone": (profile.phone if profile else "") or "",
        "delivery": "ambil", "address": (profile.address if profile else "") or "",
        "notes": "", "payment": "qris",
    }
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("name", "phone", "delivery", "address", "notes", "payment")}
        error = None
        if not form["name"]:
            error = "Nama penerima wajib diisi."
        elif not re.match(r"^[0-9+\-\s]{8,20}$", form["phone"]):
            error = "Nomor telepon tidak valid."
        elif form["delivery"] not in ("ambil", "antar"):
            error = "Metode pengambilan tidak valid."
        elif form["delivery"] == "antar" and len(form["address"]) < 10:
            error = "Alamat pengantaran wajib diisi lengkap."
        elif form["payment"] not in PAYMENT_METHODS:
            error = "Pilih metode pembayaran."
        if error:
            flash(error, "error")
        else:
            # Kunci baris obat agar stok tidak minus saat checkout bersamaan.
            ids = [l["m"].id for l in lines]
            # populate_existing(): paksa muat ulang stok TERBARU setelah lock didapat. Tanpa ini, objek Medicine yang
            # sudah ada di identity map (dimuat cart_lines) membawa stok lama -> dua pembeli bisa lolos untuk 1 stok terakhir.
            locked = {m.id: m for m in (Medicine.query.filter(Medicine.id.in_(ids))
                                        .order_by(Medicine.id).with_for_update().populate_existing().all())}
            for l in lines:
                m = locked[l["m"].id]
                if not m.purchasable or m.stock < l["qty"]:
                    db.session.rollback()
                    flash(f"Stok {m.name} tidak mencukupi.", "error")
                    return redirect(url_for("shop.cart"))
            shipping = shipping_for(form["delivery"], subtotal)
            code = new_order_code()
            order = Order(
                code=code, user_id=current_user.id, delivery_method=form["delivery"],
                payment_method=form["payment"], payment_ref=new_payment_ref(form["payment"], code),
                recipient_name=form["name"][:120], phone=form["phone"],
                address=form["address"] if form["delivery"] == "antar" else None,
                notes=form["notes"][:500] or None, subtotal=subtotal, shipping_fee=shipping,
                total=subtotal + shipping, expires_at=new_order_expiry(),
            )
            for l in lines:
                m = locked[l["m"].id]
                m.stock -= l["qty"]
                order.items.append(OrderItem(medicine_id=m.id, name=m.name, price=m.price, quantity=l["qty"]))
            db.session.add(order)
            db.session.commit()
            session.pop("cart", None)
            flash("Pesanan dibuat. Selesaikan pembayaran sebelum batas waktu.", "success")
            return redirect(url_for("shop.order_detail", code=order.code))

    return render_template("shop/checkout.html", lines=lines, subtotal=subtotal, form=form,
                           ship_fee=SHIPPING_FEE, free_min=FREE_SHIPPING_MIN)


# ------------------------------------------------------------------ Pesanan
def _get_order(code):
    order = Order.query.filter_by(code=code).first_or_404()
    if order.user_id != current_user.id and not current_user.has_role("admin", "kasir"):
        abort(404)
    return order


@shop_bp.get("/pesanan")
@login_required
def orders():
    expire_stale_orders()
    my = Order.query.filter_by(user_id=current_user.id).order_by(Order.created_at.desc()).all()
    return render_template("shop/orders.html", orders=my)


@shop_bp.get("/pesanan/<code>")
@login_required
def order_detail(code):
    expire_stale_orders()
    order = _get_order(code)
    steps = ["Menunggu Pembayaran", "Dibayar", "Diproses", "Selesai"]
    step_idx = steps.index(order.status) if order.status in steps else -1
    return render_template("shop/order.html", o=order, steps=steps, step_idx=step_idx,
                           simulation=current_app.config["PAYMENT_MODE"] == "simulation",
                           method=PAYMENT_METHODS.get(order.payment_method, {}))


@shop_bp.post("/pesanan/<code>/bayar")
@login_required
def order_pay(code):
    """SIMULASI pembayaran. Pada produksi ganti dengan webhook payment gateway (mis. Midtrans/Xendit)
    yang memverifikasi signature lalu mengubah status pesanan."""
    if current_app.config["PAYMENT_MODE"] != "simulation":
        abort(404)
    order = _get_order(code)
    if order.user_id != current_user.id:
        abort(403)
    if order.status != "Menunggu Pembayaran" or order.payment_method == "klinik":
        flash("Pesanan ini tidak dapat dibayar dengan cara tersebut.", "error")
    elif order.expires_at and order.expires_at < datetime.utcnow():
        expire_stale_orders()
        flash("Batas waktu pembayaran sudah lewat.", "error")
    else:
        order.status = "Dibayar"
        order.paid_at = datetime.utcnow()
        db.session.commit()
        flash("Pembayaran berhasil (simulasi). Pesanan kamu akan segera diproses.", "success")
    return redirect(url_for("shop.order_detail", code=order.code))


@shop_bp.post("/pesanan/<code>/batal")
@login_required
def order_cancel(code):
    order = _get_order(code)
    if order.user_id != current_user.id:
        abort(403)
    if order.status != "Menunggu Pembayaran":
        flash("Hanya pesanan yang belum dibayar yang dapat dibatalkan.", "error")
    else:
        cancel_order(order)
        db.session.commit()
        flash("Pesanan dibatalkan dan stok dikembalikan.", "success")
    return redirect(url_for("shop.order_detail", code=order.code))
