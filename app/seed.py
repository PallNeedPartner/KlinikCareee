"""Migrasi ringan + data dummy (obat, banner, artikel). Aman dijalankan berulang."""
from datetime import datetime, timedelta
from sqlalchemy import inspect, text
from app import db
from app.models import Medicine, Banner, Article, Role

ROLES = ["admin", "dokter", "perawat", "resepsionis", "kasir", "pasien"]

CATEGORIES = [
    ("Obat Demam & Nyeri", "🌡️"), ("Flu & Batuk", "🤧"), ("Alergi", "🌼"), ("Pencernaan", "🍃"),
    ("Vitamin & Suplemen", "🍊"), ("Perawatan Luka", "🩹"), ("Alat Kesehatan", "🩺"), ("Resep Dokter", "📋"),
]

# Kolom baru pada tabel medicines (db.create_all tidak menambah kolom ke tabel yang sudah ada).
MED_COLUMNS = {
    "price": "INTEGER NOT NULL DEFAULT 0",
    "packaging": "VARCHAR(80)",
    "manufacturer": "VARCHAR(120)",
    "description": "TEXT",
    "indications": "TEXT",
    "dosage": "TEXT",
    "side_effects": "TEXT",
    "warnings": "TEXT",
    "emoji": "VARCHAR(8)",
    "color": "VARCHAR(9)",
    "requires_prescription": "BOOLEAN NOT NULL DEFAULT FALSE",
    "is_active": "BOOLEAN NOT NULL DEFAULT TRUE",
}


USER_COLUMNS = {
    "failed_logins": "INTEGER NOT NULL DEFAULT 0",
    "locked_until": "TIMESTAMP",
    "ai_window_start": "TIMESTAMP",
    "ai_count": "INTEGER NOT NULL DEFAULT 0",
}


APPT_COLUMNS = {
    "rejection_reason": "TEXT",
    "handled_at": "TIMESTAMP",
}


def _add_missing(table, columns):
    insp = inspect(db.engine)
    if table not in insp.get_table_names():
        return
    existing = {c["name"] for c in insp.get_columns(table)}
    for name, ddl in columns.items():
        if name not in existing:
            db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
    db.session.commit()


def ensure_columns():
    _add_missing("medicines", MED_COLUMNS)
    _add_missing("appointments", APPT_COLUMNS)
    _add_missing("users", USER_COLUMNS)


def seed_roles():
    for r in ROLES:
        if not Role.query.filter_by(name=r).first():
            db.session.add(Role(name=r))
    db.session.commit()


GEN = "Produk dummy untuk pengembangan"
DISC = "Informasi bersifat umum. Ikuti petunjuk pada kemasan dan konsultasikan dengan dokter/apoteker bila ragu."

MEDS = [
    dict(name="Paracetamol 500 mg", category="Obat Demam & Nyeri", packaging="Strip • 10 tablet", unit="strip", price=6500, stock=120, minimum_stock=30,
         emoji="💊", color="#0EA5E9", manufacturer="Generik",
         description="Paracetamol adalah obat pereda nyeri dan penurun demam yang umum digunakan untuk keluhan ringan.",
         indications="Menurunkan demam dan meredakan nyeri ringan hingga sedang, seperti sakit kepala, sakit gigi, dan nyeri otot.",
         dosage="Dewasa: 1–2 tablet, 3–4 kali sehari bila diperlukan. Jangan melebihi 8 tablet (4 gram) dalam 24 jam. Anak: sesuai berat badan, tanyakan dokter/apoteker.",
         side_effects="Jarang terjadi. Dapat muncul ruam kulit atau reaksi alergi. Penggunaan berlebihan dapat merusak hati.",
         warnings="Hati-hati pada gangguan hati dan konsumsi alkohol rutin. Jangan dikombinasikan dengan obat lain yang juga mengandung paracetamol."),
    dict(name="Ibuprofen 400 mg", category="Obat Demam & Nyeri", packaging="Strip • 10 tablet", unit="strip", price=12000, stock=80, minimum_stock=20,
         emoji="💊", color="#F97316", manufacturer="Generik",
         description="Ibuprofen termasuk golongan antiinflamasi nonsteroid (OAINS) untuk meredakan nyeri dan peradangan.",
         indications="Meredakan nyeri ringan–sedang (sakit kepala, nyeri haid, nyeri sendi/otot) dan menurunkan demam.",
         dosage="Dewasa: 1 tablet, 3 kali sehari, diminum setelah makan. Gunakan dosis terkecil dalam waktu sesingkat mungkin.",
         side_effects="Nyeri ulu hati, mual, diare. Pada sebagian orang dapat memicu perdarahan lambung atau reaksi alergi.",
         warnings="Hindari bila memiliki tukak lambung, asma yang dipicu OAINS, gangguan ginjal berat, atau sedang hamil trimester 3. Konsultasikan dengan dokter untuk penggunaan jangka panjang."),
    dict(name="Sirup Obat Batuk OBH 100 ml", category="Flu & Batuk", packaging="Botol • 100 ml", unit="botol", price=18500, stock=45, minimum_stock=10,
         emoji="🧴", color="#B45309", manufacturer="Generik",
         description="Sirup herbal-kombinasi yang umum dipakai untuk membantu meredakan batuk berdahak dan tenggorokan tidak nyaman.",
         indications="Membantu meredakan batuk dan mengencerkan dahak pada flu atau pilek ringan.",
         dosage="Dewasa: 1 sendok makan (15 ml), 3 kali sehari. Anak: sesuai petunjuk kemasan atau anjuran dokter.",
         side_effects="Dapat menyebabkan mual atau rasa tidak nyaman di perut pada sebagian orang.",
         warnings="Kocok dahulu sebelum digunakan. Hentikan dan temui dokter bila batuk berlangsung lebih dari 7 hari atau disertai sesak napas."),
    dict(name="Loratadine 10 mg", category="Alergi", packaging="Strip • 10 tablet", unit="strip", price=14000, stock=60, minimum_stock=15,
         emoji="🌼", color="#8B5CF6", manufacturer="Generik",
         description="Antihistamin generasi kedua untuk meredakan gejala alergi dengan efek kantuk yang relatif ringan.",
         indications="Meredakan bersin, hidung berair, mata gatal/berair akibat alergi, serta gatal-gatal (urtikaria).",
         dosage="Dewasa dan anak ≥12 tahun: 1 tablet sekali sehari.",
         side_effects="Sakit kepala, mulut kering, atau mengantuk ringan.",
         warnings="Hati-hati pada gangguan hati/ginjal, ibu hamil, dan menyusui. Konsultasikan dengan dokter bila gejala tidak membaik."),
    dict(name="Vitamin C 500 mg", category="Vitamin & Suplemen", packaging="Botol • 30 tablet", unit="botol", price=32000, stock=90, minimum_stock=20,
         emoji="🍊", color="#F59E0B", manufacturer="Suplemen",
         description="Suplemen vitamin C untuk membantu memenuhi kebutuhan harian dan mendukung daya tahan tubuh.",
         indications="Membantu memenuhi kebutuhan vitamin C, terutama saat pola makan kurang buah dan sayur.",
         dosage="Dewasa: 1 tablet sehari setelah makan, atau sesuai petunjuk kemasan.",
         side_effects="Dosis tinggi dapat menyebabkan diare atau perut tidak nyaman.",
         warnings="Pada riwayat batu ginjal, konsultasikan dengan dokter sebelum mengonsumsi vitamin C dosis tinggi."),
    dict(name="Multivitamin & Mineral", category="Vitamin & Suplemen", packaging="Botol • 30 kaplet", unit="botol", price=55000, stock=50, minimum_stock=10,
         emoji="🌿", color="#16A34A", manufacturer="Suplemen",
         description="Kombinasi vitamin dan mineral harian untuk melengkapi kebutuhan gizi.",
         indications="Membantu melengkapi asupan vitamin dan mineral pada orang dewasa dengan pola makan kurang seimbang.",
         dosage="1 kaplet sehari setelah makan atau sesuai petunjuk kemasan.",
         side_effects="Mual ringan atau perubahan warna urin (umumnya tidak berbahaya).",
         warnings="Tidak menggantikan makanan bergizi. Konsultasikan dengan dokter bila sedang hamil atau mengonsumsi obat rutin."),
    dict(name="Vitamin D3 1000 IU", category="Vitamin & Suplemen", packaging="Botol • 30 kapsul", unit="botol", price=68000, stock=35, minimum_stock=10,
         emoji="☀️", color="#EAB308", manufacturer="Suplemen",
         description="Suplemen vitamin D3 untuk mendukung kesehatan tulang dan fungsi otot.",
         indications="Membantu memenuhi kebutuhan vitamin D, terutama bagi yang jarang terpapar sinar matahari.",
         dosage="1 kapsul sehari bersama makanan, atau sesuai anjuran dokter.",
         side_effects="Konsumsi berlebihan dapat menyebabkan kadar kalsium darah tinggi (mual, sering haus).",
         warnings="Jangan melebihi dosis anjuran. Konsultasikan dengan dokter bila memiliki gangguan ginjal atau batu ginjal."),
    dict(name="Zinc 20 mg", category="Vitamin & Suplemen", packaging="Strip • 10 tablet", unit="strip", price=28000, stock=70, minimum_stock=15,
         emoji="🛡️", color="#6366F1", manufacturer="Suplemen",
         description="Suplemen mineral zinc yang berperan dalam sistem imun dan penyembuhan luka.",
         indications="Membantu memenuhi kebutuhan zinc; pada diare anak, penggunaan zinc sesuai anjuran tenaga kesehatan.",
         dosage="1 tablet sehari setelah makan, atau sesuai anjuran dokter/apoteker.",
         side_effects="Mual atau rasa logam di mulut bila diminum saat perut kosong.",
         warnings="Jangan dikonsumsi bersamaan dengan antibiotik tertentu tanpa arahan apoteker."),
    dict(name="Antasida Tablet Kunyah", category="Pencernaan", packaging="Strip • 10 tablet", unit="strip", price=8000, stock=14, minimum_stock=20,
         emoji="🍃", color="#10B981", manufacturer="Generik",
         description="Antasida menetralkan asam lambung untuk meredakan keluhan maag ringan.",
         indications="Meredakan nyeri ulu hati, perih lambung, dan rasa penuh/kembung akibat asam lambung berlebih.",
         dosage="Dewasa: 1–2 tablet dikunyah, 3–4 kali sehari, 30–60 menit setelah makan dan sebelum tidur.",
         side_effects="Sembelit atau diare tergantung kandungan; sendawa.",
         warnings="Beri jeda 1–2 jam dengan obat lain. Temui dokter bila keluhan sering kambuh atau disertai muntah darah/BAB hitam."),
    dict(name="Oralit Rehidrasi (Sachet)", category="Pencernaan", packaging="Sachet • 1 bungkus", unit="sachet", price=3500, stock=200, minimum_stock=40,
         emoji="💧", color="#06B6D4", manufacturer="Generik",
         description="Garam rehidrasi oral untuk mengganti cairan dan elektrolit saat diare.",
         indications="Mencegah dan mengatasi dehidrasi akibat diare atau muntah.",
         dosage="Larutkan 1 sachet dalam jumlah air matang sesuai petunjuk kemasan. Minum sedikit demi sedikit, sering.",
         side_effects="Mual ringan pada awal konsumsi.",
         warnings="Gunakan air matang. Segera ke fasilitas kesehatan bila diare disertai demam tinggi, tinja berdarah, atau tanda dehidrasi berat."),
    dict(name="Povidone Iodine 10% 30 ml", category="Perawatan Luka", packaging="Botol • 30 ml", unit="botol", price=16000, stock=55, minimum_stock=10,
         emoji="🩹", color="#F43F5E", manufacturer="Generik",
         description="Antiseptik untuk membersihkan kulit di sekitar luka kecil untuk membantu mencegah infeksi.",
         indications="Antiseptik untuk luka kecil, lecet, dan goresan ringan.",
         dosage="Bersihkan luka terlebih dahulu, oleskan secukupnya 1–3 kali sehari.",
         side_effects="Iritasi atau rasa perih pada kulit sensitif.",
         warnings="Hanya untuk pemakaian luar. Hindari pada penderita gangguan tiroid atau alergi iodium. Jangan dipakai pada luka dalam/luas."),
    dict(name="Plester Luka (isi 10)", category="Perawatan Luka", packaging="Pak • 10 lembar", unit="pak", price=7500, stock=150, minimum_stock=30,
         emoji="🩹", color="#FB7185", manufacturer="Alat kesehatan",
         description="Plester perekat untuk menutup luka kecil agar tetap bersih.",
         indications="Menutup luka kecil, lecet, atau goresan ringan.",
         dosage="Bersihkan dan keringkan luka, lalu tempelkan. Ganti setiap hari atau bila basah/kotor.",
         side_effects="Iritasi kulit pada orang yang sensitif terhadap perekat.",
         warnings="Hentikan pemakaian bila timbul kemerahan atau gatal."),
    dict(name="Masker Medis 3 Ply (isi 50)", category="Alat Kesehatan", packaging="Box • 50 lembar", unit="box", price=25000, stock=100, minimum_stock=20,
         emoji="😷", color="#14B8A6", manufacturer="Alat kesehatan",
         description="Masker medis sekali pakai 3 lapis untuk membantu mengurangi penularan percikan pernapasan.",
         indications="Digunakan saat sakit pernapasan, di keramaian, atau area dengan polusi/debu.",
         dosage="Pakai menutup hidung dan mulut. Buang setelah sekali pakai atau bila basah/kotor.",
         side_effects="-",
         warnings="Tidak untuk dipakai ulang. Cuci tangan sebelum dan sesudah memegang masker."),
    dict(name="Termometer Digital", category="Alat Kesehatan", packaging="Unit • 1 pcs", unit="pcs", price=45000, stock=25, minimum_stock=5,
         emoji="🌡️", color="#EF4444", manufacturer="Alat kesehatan",
         description="Termometer digital untuk mengukur suhu tubuh di ketiak atau mulut.",
         indications="Memantau suhu tubuh saat demam.",
         dosage="Ikuti petunjuk penggunaan pada kemasan. Bersihkan dengan alkohol setelah dipakai.",
         side_effects="-",
         warnings="Suhu ≥38 °C yang berlangsung lebih dari 3 hari atau disertai gejala berat perlu pemeriksaan dokter."),
    dict(name="Amoxicillin 500 mg", category="Resep Dokter", packaging="Strip • 10 kapsul", unit="strip", price=22000, stock=40, minimum_stock=10,
         emoji="📋", color="#64748B", manufacturer="Generik", requires_prescription=True,
         description="Antibiotik golongan penisilin. Hanya boleh digunakan atas resep dan pengawasan dokter.",
         indications="Infeksi bakteri tertentu sesuai diagnosis dokter.",
         dosage="Sesuai resep dokter. Habiskan sesuai durasi yang diresepkan.",
         side_effects="Diare, mual, ruam kulit; reaksi alergi berat dapat terjadi.",
         warnings="Tidak untuk pembelian bebas. Jangan digunakan bila alergi penisilin. Penggunaan tanpa resep memicu resistensi antibiotik."),
    dict(name="Metformin 500 mg", category="Resep Dokter", packaging="Strip • 10 tablet", unit="strip", price=15000, stock=60, minimum_stock=10,
         emoji="📋", color="#64748B", manufacturer="Generik", requires_prescription=True,
         description="Obat antidiabetes oral. Hanya boleh digunakan atas resep dan pengawasan dokter.",
         indications="Pengendalian kadar gula darah pada diabetes melitus tipe 2 sesuai anjuran dokter.",
         dosage="Sesuai resep dokter, umumnya diminum bersama atau sesudah makan.",
         side_effects="Mual, diare, rasa logam di mulut.",
         warnings="Tidak untuk pembelian bebas. Gangguan ginjal/hati memerlukan penyesuaian oleh dokter."),
]

BANNERS = [
    dict(tag="Info Kesehatan", title="Jaga Imunitas Sepanjang Musim Hujan",
         subtitle="Cukup tidur, makan bergizi, dan tetap aktif bergerak. Lengkapi dengan vitamin pilihan untuk menunjang daya tahan tubuh.",
         cta_text="Lihat Vitamin", cta_url="/obat?kategori=Vitamin+%26+Suplemen", color_from="#0D9488", color_to="#0F2747", emoji="🍊"),
    dict(tag="Toko Obat", title="Demam & Flu? Kenali Dulu Obat yang Tepat",
         subtitle="Baca indikasi, aturan pakai, dan peringatan setiap obat sebelum membeli — semua tersedia di halaman detail.",
         cta_text="Jelajahi Toko Obat", cta_url="/obat", color_from="#4F46E5", color_to="#0EA5E9", emoji="💊"),
    dict(tag="Layanan Klinik", title="Ajukan Kunjungan Tanpa Antre Panjang",
         subtitle="Pilih jadwal dari rumah lewat portal pasien, lalu datang sesuai jam yang kamu ajukan.",
         cta_text="Buka Portal Pasien", cta_url="/portal", color_from="#E11D48", color_to="#F472B6", emoji="🩺"),
    dict(tag="Tips Sehat", title="Cukupi Cairan Tubuh Setiap Hari",
         subtitle="Air putih membantu pencernaan, suhu tubuh, dan konsentrasi. Yuk kenali tanda tubuh kekurangan cairan.",
         cta_text="Baca Artikel", cta_url="/artikel", color_from="#0891B2", color_to="#22D3EE", emoji="💧"),
    dict(tag="Asisten AI", title="Tanya KlinikCare AI Kapan Saja",
         subtitle="Dapatkan informasi umum seputar kesehatan dan layanan klinik. Bukan pengganti dokter.",
         cta_text="Mulai Bertanya", cta_url="/ai", color_from="#D97706", color_to="#F59E0B", emoji="✨"),
]

ARTICLES = [
    dict(slug="5-kebiasaan-menjaga-daya-tahan-tubuh", title="5 Kebiasaan Sederhana untuk Menjaga Daya Tahan Tubuh",
         category="Gaya Hidup", emoji="🛡️", color="#0D9488",
         summary="Tidak perlu rumit — kebiasaan kecil yang konsisten lebih berdampak bagi imunitas.",
         body="""Daya tahan tubuh dipengaruhi banyak hal, mulai dari pola tidur hingga asupan gizi. Berikut kebiasaan sederhana yang bisa kamu mulai hari ini.

1. Tidur cukup. Orang dewasa umumnya membutuhkan 7–9 jam tidur per malam. Kurang tidur dikaitkan dengan lebih mudahnya tubuh terserang infeksi.

2. Makan beragam. Perbanyak sayur, buah, protein, dan biji-bijian. Pola makan seimbang lebih penting daripada mengandalkan satu jenis suplemen.

3. Aktif bergerak. Aktivitas fisik sedang seperti jalan cepat selama 150 menit per minggu membantu menjaga kebugaran dan suasana hati.

4. Cuci tangan dengan sabun. Kebiasaan ini sederhana namun efektif menurunkan risiko penularan penyakit infeksi.

5. Kelola stres. Luangkan waktu istirahat, bersosialisasi, dan lakukan hal yang kamu nikmati.

Bila kamu sering sakit atau merasa mudah lelah tanpa sebab yang jelas, konsultasikan dengan dokter untuk pemeriksaan lebih lanjut."""),
    dict(slug="cara-aman-menggunakan-obat-penurun-demam", title="Cara Aman Menggunakan Obat Penurun Demam",
         category="Obat & Farmasi", emoji="💊", color="#0EA5E9",
         summary="Kenali dosis, jeda minum, dan kapan demam perlu diperiksakan ke dokter.",
         body="""Demam adalah respons tubuh terhadap infeksi atau peradangan. Obat penurun demam membantu meredakan ketidaknyamanan, bukan mengobati penyebabnya.

Baca label dengan teliti. Perhatikan kandungan, dosis, dan jarak minum antar dosis. Jangan menggabungkan beberapa obat flu yang sama-sama mengandung paracetamol karena risiko kelebihan dosis.

Jangan melebihi dosis harian maksimum. Untuk paracetamol dewasa, batas umum adalah 4 gram per 24 jam kecuali dokter menyarankan lain.

Perbanyak minum dan istirahat. Cairan yang cukup membantu tubuh pulih lebih cepat.

Segera ke dokter bila demam lebih dari 3 hari, suhu sangat tinggi, disertai kejang, sesak napas, ruam, atau penurunan kesadaran. Pada bayi dan anak kecil, pemberian obat sebaiknya mengikuti anjuran dokter atau apoteker."""),
    dict(slug="perbedaan-flu-pilek-dan-alergi", title="Mengenal Perbedaan Flu, Pilek, dan Alergi",
         category="Penyakit Umum", emoji="🤧", color="#8B5CF6",
         summary="Gejalanya mirip, tetapi penyebab dan penanganannya berbeda.",
         body="""Hidung tersumbat, bersin, dan batuk sering membuat kita bingung: ini flu, pilek, atau alergi?

Pilek (common cold) biasanya ringan dan bertahap: hidung meler, bersin, tenggorokan tidak nyaman, kadang demam ringan. Umumnya membaik dalam 7–10 hari.

Flu (influenza) cenderung datang tiba-tiba dengan demam, nyeri otot, lemas, dan batuk yang lebih berat.

Alergi dipicu paparan alergen seperti debu, serbuk sari, atau bulu hewan. Ciri khasnya adalah gatal di mata/hidung, bersin berulang, tanpa demam, dan gejala bertahan selama pemicu masih ada.

Penanganan berbeda-beda: istirahat dan cairan untuk pilek/flu, serta menghindari pemicu untuk alergi. Antihistamin dapat membantu meredakan gejala alergi.

Temui dokter bila gejala berat, tidak membaik dalam 10 hari, atau disertai sesak napas."""),
    dict(slug="cairan-tubuh-saat-diare", title="Mengapa Cairan Tubuh Penting Saat Diare?",
         category="Pencernaan", emoji="💧", color="#06B6D4",
         summary="Dehidrasi adalah risiko utama diare. Kenali tanda dan cara penanganannya.",
         body="""Pada diare, tubuh kehilangan banyak cairan dan elektrolit. Itulah mengapa dehidrasi menjadi risiko utama, terutama pada anak-anak dan lansia.

Tanda dehidrasi antara lain haus berlebihan, mulut kering, jarang buang air kecil, urin pekat, lemas, dan pusing.

Yang bisa dilakukan di rumah: minum cairan sedikit demi sedikit tetapi sering, gunakan larutan oralit sesuai petunjuk kemasan, dan tetap makan makanan yang mudah dicerna.

Segera cari pertolongan medis bila diare disertai demam tinggi, tinja berdarah, muntah terus-menerus, tidak bisa minum, atau tanda dehidrasi berat. Pada bayi dan anak kecil, jangan menunda ke fasilitas kesehatan."""),
    dict(slug="latihan-napas-meredakan-stres", title="Latihan Napas Dalam untuk Meredakan Stres Harian",
         category="Kesehatan Mental", emoji="🧘", color="#F59E0B",
         summary="Teknik sederhana 5 menit yang bisa dilakukan di mana saja.",
         body="""Stres adalah bagian dari hidup, tetapi stres yang menumpuk dapat memengaruhi tidur, mood, dan kesehatan fisik.

Latihan napas dalam adalah cara cepat untuk menenangkan sistem saraf. Coba langkah berikut: duduk nyaman dan tegakkan punggung, tarik napas perlahan lewat hidung selama 4 hitungan, tahan 2 hitungan, lalu embuskan perlahan lewat mulut selama 6 hitungan. Ulangi selama 5 menit.

Kombinasikan dengan tidur cukup, aktivitas fisik ringan, dan berbagi cerita dengan orang yang kamu percaya.

Bila stres atau kecemasan mengganggu aktivitas sehari-hari selama berminggu-minggu, atau muncul pikiran menyakiti diri sendiri, segera hubungi tenaga kesehatan jiwa atau orang terdekat."""),
    dict(slug="pertolongan-pertama-luka-kecil", title="Pertolongan Pertama pada Luka Kecil di Rumah",
         category="P3K", emoji="🩹", color="#F43F5E",
         summary="Langkah merawat lecet dan luka ringan agar tidak infeksi.",
         body="""Luka kecil seperti lecet atau teriris ringan bisa dirawat di rumah dengan langkah berikut.

1. Cuci tangan sebelum menyentuh luka.
2. Hentikan perdarahan dengan menekan lembut menggunakan kain bersih selama beberapa menit.
3. Bersihkan luka dengan air mengalir dan sabun lembut di sekitar luka.
4. Oleskan antiseptik secukupnya pada kulit di sekitar luka bila perlu.
5. Tutup dengan plester atau kasa bersih, ganti setiap hari atau bila basah/kotor.

Perhatikan tanda infeksi: bengkak, kemerahan yang meluas, nyeri bertambah, keluar nanah, atau demam. Segera periksakan ke dokter bila luka dalam, tidak berhenti berdarah, akibat gigitan hewan, atau terkena benda berkarat. Pastikan status vaksin tetanus kamu sesuai anjuran dokter."""),
]


def seed_demo():
    for i, d in enumerate(MEDS):
        if not Medicine.query.filter_by(name=d["name"]).first():
            d = dict(d)
            d.setdefault("requires_prescription", False)
            db.session.add(Medicine(expiry_date=(datetime.utcnow() + timedelta(days=540)).date(), **d))
    if Banner.query.count() == 0:
        for i, b in enumerate(BANNERS):
            db.session.add(Banner(sort_order=i, **b))
    if Article.query.count() == 0:
        for i, a in enumerate(ARTICLES):
            db.session.add(Article(published_at=datetime.utcnow() - timedelta(days=i * 3), **a))
    db.session.commit()


# Password lemah yang pernah dipakai akun demo. Akun yang masih memakainya diamankan otomatis (BUG-01).
_LEGACY_DEMO = {"admin@klinik.com": "admin123", "dokter@klinik.com": "dokter123", "pasien@klinik.com": "pasien123"}


def _demo_password():
    import os
    pw = os.getenv("DEMO_PASSWORD", "").strip()
    return pw if len(pw) >= 10 else None


def secure_legacy_demo_accounts():
    """Akun demo lama yang masih memakai password lemah: ganti ke DEMO_PASSWORD, atau nonaktifkan bila belum diatur."""
    from app.models import User
    new_pw = _demo_password()
    changed = False
    for email, weak in _LEGACY_DEMO.items():
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(weak):
            if new_pw:
                user.set_password(new_pw)
                user.is_active = True  # pulihkan akun yang sebelumnya dinonaktifkan otomatis
                user.failed_logins, user.locked_until = 0, None
            else:
                user.is_active = False
            changed = True
    if changed:
        db.session.commit()


def seed_demo_users():
    """Pastikan akun demo (admin/dokter/pasien) ada, aktif, dan memakai DEMO_PASSWORD.
    Hanya berjalan bila SEED_DEMO_USERS=true dan DEMO_PASSWORD (minimal 10 karakter) diatur.
    Hanya menyentuh tiga email demo; akun lain tidak diubah."""
    import secrets
    from app.models import User, PatientProfile, DoctorProfile
    pw = _demo_password()
    if not pw:
        return  # tanpa DEMO_PASSWORD yang kuat, akun demo tidak dibuat/dipulihkan
    demo = [
        ("Administrator", "admin@klinik.com", "admin"),
        ("dr. Budi Santoso", "dokter@klinik.com", "dokter"),
        ("Siti Pasien", "pasien@klinik.com", "pasien"),
    ]
    for name, email, role_name in demo:
        user = User.query.filter_by(email=email).first()
        if user is None:
            user = User(name=name, email=email, email_verified=True)
            db.session.add(user)
            user.set_password(pw)
        elif not user.check_password(pw):
            user.set_password(pw)
        user.is_active = True
        user.failed_logins, user.locked_until = 0, None
        role = Role.query.filter_by(name=role_name).first()
        if role not in user.roles:
            user.roles.append(role)
        db.session.flush()
        if role_name == "dokter" and user.doctor_profile is None:
            db.session.add(DoctorProfile(user_id=user.id, specialization="Dokter Umum", license_number="STR-0001"))
        if role_name == "pasien" and user.patient_profile is None:
            db.session.add(PatientProfile(user_id=user.id, medical_record_no="KC-" + secrets.token_hex(4).upper()))
    db.session.commit()