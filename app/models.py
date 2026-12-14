from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app import db

user_roles = db.Table(
    "user_roles",
    db.Column("user_id", db.Integer, db.ForeignKey("users.id"), primary_key=True),
    db.Column("role_id", db.Integer, db.ForeignKey("roles.id"), primary_key=True),
)

class Role(db.Model):
    __tablename__ = "roles"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(40), unique=True, nullable=False)

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    email_verified = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    # Pembatasan percobaan login & kuota AI (BUG-02)
    failed_logins = db.Column(db.Integer, default=0, nullable=False, server_default="0")
    locked_until = db.Column(db.DateTime)
    ai_window_start = db.Column(db.DateTime)
    ai_count = db.Column(db.Integer, default=0, nullable=False, server_default="0")
    roles = db.relationship("Role", secondary=user_roles, lazy="joined")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return self.password_hash is not None and check_password_hash(self.password_hash, password)

    def has_role(self, *names):
        return any(role.name in names for role in self.roles)

class PatientProfile(db.Model):
    __tablename__ = "patient_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    medical_record_no = db.Column(db.String(32), unique=True, nullable=False)
    phone = db.Column(db.String(30))
    address = db.Column(db.Text)
    birth_date = db.Column(db.Date)
    gender = db.Column(db.String(20))
    user = db.relationship("User", backref=db.backref("patient_profile", uselist=False))

class DoctorProfile(db.Model):
    __tablename__ = "doctor_profiles"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True, nullable=False)
    specialization = db.Column(db.String(120))
    license_number = db.Column(db.String(100))
    user = db.relationship("User", backref=db.backref("doctor_profile", uselist=False))

class Appointment(db.Model):
    __tablename__ = "appointments"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"))
    appointment_at = db.Column(db.DateTime, nullable=False)
    complaint = db.Column(db.Text)
    status = db.Column(db.String(30), default="Menunggu", nullable=False)
    rejection_reason = db.Column(db.Text)      # alasan bila ditolak dokter
    handled_at = db.Column(db.DateTime)        # kapan terakhir diproses dokter
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    patient = db.relationship("PatientProfile", backref="appointments")
    doctor = db.relationship("DoctorProfile")

class Medicine(db.Model):
    __tablename__ = "medicines"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(100))
    unit = db.Column(db.String(40), default="strip")
    stock = db.Column(db.Integer, default=0, nullable=False)
    minimum_stock = db.Column(db.Integer, default=5, nullable=False)
    expiry_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # --- katalog toko obat ---
    price = db.Column(db.Integer, default=0, nullable=False)  # rupiah
    packaging = db.Column(db.String(80))
    manufacturer = db.Column(db.String(120))
    description = db.Column(db.Text)
    indications = db.Column(db.Text)
    dosage = db.Column(db.Text)
    side_effects = db.Column(db.Text)
    warnings = db.Column(db.Text)
    emoji = db.Column(db.String(8))
    color = db.Column(db.String(9))
    requires_prescription = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    @property
    def is_low(self):
        return self.stock <= self.minimum_stock

    @property
    def purchasable(self):
        return bool(self.is_active and not self.requires_prescription and self.price > 0 and self.stock > 0)


class Banner(db.Model):
    __tablename__ = "banners"
    id = db.Column(db.Integer, primary_key=True)
    tag = db.Column(db.String(60))
    title = db.Column(db.String(160), nullable=False)
    subtitle = db.Column(db.String(300))
    cta_text = db.Column(db.String(60))
    cta_url = db.Column(db.String(200))
    color_from = db.Column(db.String(9), default="#0D9488")
    color_to = db.Column(db.String(9), default="#0F2747")
    emoji = db.Column(db.String(8), default="✨")
    sort_order = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)


class Article(db.Model):
    __tablename__ = "articles"
    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(160), unique=True, nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(80))
    summary = db.Column(db.String(300))
    body = db.Column(db.Text, nullable=False)
    emoji = db.Column(db.String(8))
    color = db.Column(db.String(9))
    is_published = db.Column(db.Boolean, default=True, nullable=False)
    published_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Order(db.Model):
    __tablename__ = "orders"
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(24), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(30), default="Menunggu Pembayaran", nullable=False)
    delivery_method = db.Column(db.String(20), default="ambil", nullable=False)  # ambil | antar
    payment_method = db.Column(db.String(30), nullable=False)
    payment_ref = db.Column(db.String(60))
    recipient_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30))
    address = db.Column(db.Text)
    notes = db.Column(db.Text)
    subtotal = db.Column(db.Integer, default=0, nullable=False)
    shipping_fee = db.Column(db.Integer, default=0, nullable=False)
    total = db.Column(db.Integer, default=0, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime)
    paid_at = db.Column(db.DateTime)
    user = db.relationship("User", backref=db.backref("orders", lazy="dynamic"))
    items = db.relationship("OrderItem", backref="order", cascade="all, delete-orphan")


class OrderItem(db.Model):
    __tablename__ = "order_items"
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id"), nullable=False)
    medicine_id = db.Column(db.Integer, db.ForeignKey("medicines.id"))
    name = db.Column(db.String(160), nullable=False)  # snapshot nama saat dibeli
    price = db.Column(db.Integer, nullable=False)  # snapshot harga saat dibeli
    quantity = db.Column(db.Integer, nullable=False)
    medicine = db.relationship("Medicine")

    @property
    def subtotal(self):
        return self.price * self.quantity


class MedicalRecord(db.Model):
    __tablename__ = "medical_records"
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patient_profiles.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("doctor_profiles.id"), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"))
    complaint = db.Column(db.Text)
    vital_signs = db.Column(db.JSON)
    diagnosis = db.Column(db.Text)
    treatment = db.Column(db.Text)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    patient = db.relationship("PatientProfile", backref="medical_records")
    doctor = db.relationship("DoctorProfile")
