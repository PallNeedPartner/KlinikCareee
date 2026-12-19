"""Logika bersama: peran utama, keranjang, pesanan, stok."""
import secrets
from datetime import datetime, timedelta
from flask import session
from app import db
from app.models import Medicine, Order

ROLE_PRIORITY = ["admin", "dokter", "perawat", "kasir", "resepsionis", "pasien"]
MAX_QTY = 10
FREE_SHIPPING_MIN = 100_000
SHIPPING_FEE = 10_000
ORDER_TTL_HOURS = 24

PAYMENT_METHODS = {
    "qris": {"label": "QRIS", "desc": "Scan dari e-wallet / mobile banking apa pun", "icon": "wallet"},
    "va_bca": {"label": "BCA Virtual Account", "desc": "Transfer lewat ATM, m-banking, atau internet banking", "icon": "card"},
    "va_mandiri": {"label": "Mandiri Virtual Account", "desc": "Transfer lewat ATM, Livin', atau internet banking", "icon": "card"},
    "va_bni": {"label": "BNI Virtual Account", "desc": "Transfer lewat ATM, BNI Mobile, atau internet banking", "icon": "card"},
    "gopay": {"label": "GoPay", "desc": "Bayar langsung dari aplikasi e-wallet", "icon": "phone"},
    "klinik": {"label": "Bayar di Kasir Klinik", "desc": "Tunjukkan kode pesanan ke kasir, bayar tunai/kartu", "icon": "receipt"},
}
VA_PREFIX = {"va_bca": "39011", "va_mandiri": "88608", "va_bni": "8808"}

# Alur status pesanan yang boleh dilakukan staf
TRANSITIONS = {
    "Menunggu Pembayaran": ["Dibayar", "Dibatalkan"],
    "Dibayar": ["Diproses", "Dibatalkan"],
    "Diproses": ["Selesai", "Dibatalkan"],
}


# Alur status keluhan / kunjungan pasien (dikelola dokter)
#   Menunggu -> Dipanggil -> Diperiksa -> Selesai      |  Menunggu/Dipanggil -> Ditolak
APPT_FLOW = ["Menunggu", "Dipanggil", "Diperiksa", "Selesai"]
APPT_ACTIVE = ("Menunggu", "Dipanggil", "Diperiksa")
APPT_TRANSITIONS = {
    "Menunggu": ["Dipanggil", "Ditolak"],
    "Dipanggil": ["Diperiksa", "Ditolak"],
    "Diperiksa": ["Selesai"],
}
APPT_HELP = {
    "Menunggu": "Menunggu konfirmasi dokter",
    "Dipanggil": "Dokter menerima keluhan — silakan datang ke klinik",
    "Diperiksa": "Sedang diperiksa dokter",
    "Selesai": "Konsultasi selesai",
    "Ditolak": "Keluhan tidak dapat diproses",
}


def primary_role(user):
    names = {r.name for r in user.roles}
    for r in ROLE_PRIORITY:
        if r in names:
            return r
    return "pasien"


# ---------- Keranjang (disimpan di session) ----------
def get_cart():
    cart = session.get("cart")
    return cart if isinstance(cart, dict) else {}


def cart_count():
    return sum(int(v) for v in get_cart().values() if isinstance(v, int))


def cart_lines():
    cart = get_cart()
    ids = [int(k) for k in cart if str(k).isdigit()]
    meds = {m.id: m for m in Medicine.query.filter(Medicine.id.in_(ids)).all()} if ids else {}
    lines, subtotal = [], 0
    for k, q in cart.items():
        m = meds.get(int(k)) if str(k).isdigit() else None
        if not m or not m.is_active:
            continue
        qty = max(1, min(int(q), MAX_QTY))
        ok = m.purchasable and qty <= m.stock
        total = m.price * qty
        lines.append({"m": m, "qty": qty, "total": total, "ok": ok})
        if ok:
            subtotal += total
    return lines, subtotal


def shipping_for(delivery, subtotal):
    if delivery != "antar" or subtotal >= FREE_SHIPPING_MIN:
        return 0
    return SHIPPING_FEE


# ---------- Pesanan ----------
def new_order_code():
    return f"KC-{datetime.utcnow():%y%m%d}-{secrets.token_hex(3).upper()}"


def new_payment_ref(method, code):
    if method in VA_PREFIX:
        return VA_PREFIX[method] + "".join(secrets.choice("0123456789") for _ in range(10))
    if method == "qris":
        return "QRIS-" + code
    if method == "gopay":
        return "GP-" + secrets.token_hex(4).upper()
    return None


def new_order_expiry():
    return datetime.utcnow() + timedelta(hours=ORDER_TTL_HOURS)


def cancel_order(order):
    """Batalkan pesanan dan kembalikan stok (belum commit).

    Baris pesanan dikunci + dimuat ulang agar pembatalan ganda (klik dua kali / bersamaan dengan kedaluwarsa)
    tidak mengembalikan stok dua kali; stok dikembalikan lewat UPDATE atomik di database.
    """
    locked = (db.session.query(Order).filter(Order.id == order.id)
              .with_for_update().populate_existing().one())
    if locked.status in ("Selesai", "Dibatalkan"):
        return False
    for item in locked.items:
        if item.medicine_id is not None:
            (Medicine.query.filter(Medicine.id == item.medicine_id)
             .update({Medicine.stock: Medicine.stock + item.quantity}, synchronize_session=False))
    locked.status = "Dibatalkan"
    return True


def expire_stale_orders():
    stale = Order.query.filter(Order.status == "Menunggu Pembayaran", Order.expires_at < datetime.utcnow()).all()
    for o in stale:
        cancel_order(o)
    if stale:
        db.session.commit()
