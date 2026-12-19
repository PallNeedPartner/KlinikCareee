"""Keranjang, checkout, pembatalan, dan isolasi pesanan."""
FORM = {"name": "Penerima Uji", "phone": "081234567890", "delivery": "ambil", "address": "", "notes": "", "payment": "klinik"}


def _beli(client, med_id, qty=1):
    client.post(f"/keranjang/tambah/{med_id}", data={"qty": str(qty)})
    return client.post("/checkout", data=FORM)


def test_checkout_mengurangi_stok_dan_membuat_pesanan(make_user, make_medicine, login, db):
    from app.models import Medicine, Order
    med = make_medicine(stock=10, price=5000)
    r = _beli(login(make_user("pasien")), med, qty=3)
    assert r.status_code == 302
    o = Order.query.one()
    assert o.total == 15000 and o.status == "Menunggu Pembayaran"
    assert db.session.get(Medicine, med).stock == 7


def test_pembatalan_mengembalikan_stok(make_user, make_medicine, login, db):
    from app.models import Medicine, Order
    med = make_medicine(stock=10)
    c = login(make_user("pasien"))
    _beli(c, med, qty=4)
    code = Order.query.one().code
    assert c.post(f"/pesanan/{code}/batal").status_code == 302
    db.session.expire_all()
    assert db.session.get(Medicine, med).stock == 10
    assert Order.query.one().status == "Dibatalkan"


def test_pesanan_milik_user_lain_tidak_bisa_dibuka(make_user, make_medicine, login, db):
    from app.models import Order
    med = make_medicine()
    _beli(login(make_user("pasien")), med)
    code = Order.query.one().code
    assert login(make_user("pasien")).get(f"/pesanan/{code}").status_code == 404


def test_obat_resep_tidak_bisa_masuk_keranjang(make_user, make_medicine, login):
    med = make_medicine(rx=True)
    c = login(make_user("pasien"))
    c.post(f"/keranjang/tambah/{med}", data={"qty": "1"})
    with c.session_transaction() as s:
        assert not s.get("cart")


def test_stok_habis_tidak_bisa_dibeli(make_user, make_medicine, login, db):
    from app.models import Order
    med = make_medicine(stock=0)
    r = _beli(login(make_user("pasien")), med)
    assert Order.query.count() == 0


def test_kasir_bisa_batalkan_dan_stok_kembali(make_user, make_medicine, login, db):
    from app.models import Medicine, Order
    med = make_medicine(stock=5)
    _beli(login(make_user("pasien")), med, qty=2)
    oid = Order.query.one().id
    r = login(make_user("kasir")).post(f"/admin/orders/{oid}/status", data={"status": "Dibatalkan"})
    assert r.status_code == 302
    db.session.expire_all()
    assert db.session.get(Medicine, med).stock == 5


def test_status_pesanan_tidak_boleh_loncat(make_user, make_medicine, login, db):
    from app.models import Order
    med = make_medicine()
    _beli(login(make_user("pasien")), med)
    oid = Order.query.one().id
    login(make_user("kasir")).post(f"/admin/orders/{oid}/status", data={"status": "Selesai"})
    db.session.expire_all()
    assert Order.query.one().status == "Menunggu Pembayaran"
