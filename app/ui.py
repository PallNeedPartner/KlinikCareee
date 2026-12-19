"""Helper tampilan (ikon SVG, format rupiah/tanggal, chip status, ilustrasi produk)."""
import re
from datetime import datetime, timedelta
from markupsafe import Markup, escape

ICONS = {
    "home": '<path d="M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.5 3-6 6.5-6s6.5 2.5 6.5 6M16 5a3.5 3.5 0 010 7M18.5 14.5c2 .8 3 2.7 3 5.5"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 3.6-6 8-6s8 2 8 6"/>',
    "pill": '<path d="M10.5 20.5l-7-7a4.95 4.95 0 017-7l7 7a4.95 4.95 0 01-7 7zM8.5 8.5l7 7"/>',
    "cart": '<path d="M3 4h2l2.4 11h10.2L20 7H6.2"/><circle cx="9" cy="19" r="1.4"/><circle cx="17" cy="19" r="1.4"/>',
    "shield": '<path d="M12 3l8 3v6c0 4.5-3.2 7.8-8 9-4.8-1.2-8-4.5-8-9V6l8-3z"/><path d="M9 12l2 2 4-4"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M21 16l-5-5-8 8"/>',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3zM19 16l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7.7-2z"/>',
    "logout": '<path d="M9 4H5a2 2 0 00-2 2v12a2 2 0 002 2h4M16 8l4 4-4 4M20 12H9"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
    "menu": '<path d="M4 6h16M4 12h16M4 18h16"/>',
    "heart": '<path d="M12 20s-7-4.4-9-9a5 5 0 019-3 5 5 0 019 3c-2 4.6-9 9-9 9z"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "check": '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "minus": '<path d="M5 12h14"/>',
    "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "arrow-up-right": '<path d="M7 17L17 7M8 7h9v9"/>',
    "receipt": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3zM9 8h6M9 12h6"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "box": '<path d="M3 7l9-4 9 4v10l-9 4-9-4V7zM3 7l9 4 9-4M12 11v10"/>',
    "chevron-left": '<path d="M15 6l-6 6 6 6"/>',
    "chevron-right": '<path d="M9 6l6 6-6 6"/>',
    "chevron-down": '<path d="M6 9l6 6 6-6"/>',
    "map-pin": '<path d="M12 21s7-6 7-11a7 7 0 10-14 0c0 5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "x": '<path d="M6 6l12 12M18 6L6 18"/>',
    "card": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 10h18M7 15h3"/>',
    "truck": '<path d="M3 6h11v10H3zM14 9h4l3 3v4h-7"/><circle cx="7" cy="18" r="1.6"/><circle cx="17" cy="18" r="1.6"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.01"/>',
    "alert": '<path d="M12 4l9 16H3L12 4zM12 10v4M12 17v.01"/>',
    "chat": '<path d="M4 5h16v11H9l-5 4V5z"/>',
    "wallet": '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M16 12h5v4h-5a2 2 0 010-4z"/>',
    "activity": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "doc": '<path d="M7 3h8l4 4v14H7V3zM14 3v5h5"/>',
    "star": '<path d="M12 3l2.8 5.8 6.2.9-4.5 4.4 1 6.2L12 17.3 6.5 20.3l1-6.2L3 9.7l6.2-.9L12 3z"/>',
    "stethoscope": '<path d="M6 3v6a4 4 0 008 0V3M10 13v2a5 5 0 0010 0v-2"/><circle cx="20" cy="11" r="2"/>',
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16v4zM13.5 6.5l4 4"/>',
    "eye": '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "lock": '<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 018 0v3"/>',
    "panel": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
    "clipboard": '<rect x="6" y="4" width="12" height="17" rx="2"/><path d="M9 4h6v3H9zM9 12h6M9 16h4"/>',
    "history": '<path d="M3 12a9 9 0 109-9 9 9 0 00-6.4 2.6L3 8M3 3v5h5M12 7v5l3 2"/>',
    "queue": '<circle cx="6" cy="8" r="2.5"/><circle cx="14" cy="8" r="2.5"/><path d="M1.5 19c0-3 2-5 4.5-5s4.5 2 4.5 5M12 14c3 0 5 2 5 5M18 6h4M18 10h4"/>',
    "phone": '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 005 5L15 13l5 2v4a2 2 0 01-2 2A16 16 0 013 6a2 2 0 012-2z"/>',
}


def icon(name, cls="w-5 h-5"):
    body = ICONS.get(name, ICONS["info"])
    return Markup(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" class="%s" aria-hidden="true">%s</svg>'
        % (escape(cls), body)
    )


def rupiah(value):
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        n = 0
    return "Rp " + f"{n:,}".replace(",", ".")


_MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]
_DAYS = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]


def wib(dt):
    """Konversi waktu UTC (disimpan di DB) ke WIB (UTC+7)."""
    return dt + timedelta(hours=7) if dt else None


def tanggal(dt, with_time=False, convert=True):
    if not dt:
        return "-"
    if convert:
        dt = wib(dt)
    out = f"{dt.day} {_MONTHS[dt.month - 1]} {dt.year}"
    if with_time:
        out += f", {dt:%H:%M}"
    return out


def hari_ini():
    now = wib(datetime.utcnow())
    return f"{_DAYS[now.weekday()]}, {now.day} {_MONTHS[now.month - 1]} {now.year}"


def day_label(d):
    return _DAYS[d.weekday()]


_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def safe_color(c, default="#0D9488"):
    return c if c and _HEX.match(c) else default


_ART_SIZE = {"text-xl": "w-5 h-5", "text-2xl": "w-6 h-6", "text-4xl": "w-9 h-9", "text-5xl": "w-11 h-11",
             "text-6xl": "w-12 h-12", "text-[7rem]": "w-24 h-24", "text-[8rem]": "w-24 h-24"}


def art(obj, cls="h-40", emoji_cls="text-6xl"):
    """Placeholder produk/artikel: permukaan netral + ikon garis (tanpa gambar, emoji, atau gradasi)."""
    name = "doc" if hasattr(obj, "title") else "pill"
    size = _ART_SIZE.get(emoji_cls, "w-10 h-10")
    return Markup(
        '<div class="grid place-items-center rounded-xl bg-[#EFE9DF] text-[#8A8175] %s">%s</div>'
        % (escape(cls), icon(name, size))
    )


_CHIPS = {
    "Menunggu Pembayaran": "bg-amber-50 text-amber-700",
    "Dibayar": "bg-sky-50 text-sky-700",
    "Diproses": "bg-indigo-50 text-indigo-700",
    "Selesai": "bg-emerald-50 text-emerald-700",
    "Dibatalkan": "bg-rose-50 text-rose-700",
    "Ditolak": "bg-rose-50 text-rose-700",
    "Menunggu": "bg-amber-50 text-amber-700",
    "Dipanggil": "bg-sky-50 text-sky-700",
    "Diperiksa": "bg-indigo-50 text-indigo-700",
}


def chip(status):
    cls = _CHIPS.get(status, "bg-slate-100 text-slate-600")
    return Markup('<span class="inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold %s">%s</span>'
                  % (cls, escape(status)))


def spark(values, color="#0D9488", w=120, h=36):
    """Sparkline SVG kecil untuk kartu statistik."""
    vals = list(values) or [0]
    if len(vals) < 2:
        vals = vals * 2
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    step = w / (len(vals) - 1)
    pts = " ".join(f"{i * step:.1f},{h - 4 - (v - lo) / span * (h - 8):.1f}" for i, v in enumerate(vals))
    return Markup(
        f'<svg viewBox="0 0 {w} {h}" class="w-full h-9" preserveAspectRatio="none" aria-hidden="true">'
        f'<polyline points="{pts}" fill="none" stroke="{escape(color)}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


ROLE_LABELS = {
    "admin": "Admin Klinik", "dokter": "Dokter", "perawat": "Perawat / Farmasi",
    "resepsionis": "Resepsionis", "kasir": "Kasir", "pasien": "Pasien",
}


def mask_name(name):
    """Samarkan nama untuk keluhan yang belum diterima dokter: 'Siti Pasien' -> 'S. P.'"""
    parts = [w for w in (name or "").split() if w]
    return " ".join(w[0].upper() + "." for w in parts) or "-"


def mask_rm(rm):
    """Samarkan No. RM: 'KC-E53C755A' -> 'KC-******5A' (hanya awalan dan 2 karakter terakhir)."""
    rm = rm or ""
    if len(rm) <= 5:
        return "*" * len(rm)
    return rm[:3] + "*" * (len(rm) - 5) + rm[-2:]


def umur(birth_date):
    """Umur dalam tahun (None bila tanggal lahir tidak ada)."""
    if not birth_date:
        return None
    from datetime import date
    t = date.today()
    return t.year - birth_date.year - ((t.month, t.day) < (birth_date.month, birth_date.day))
