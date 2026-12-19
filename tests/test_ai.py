"""AI assistant: wajib login, validasi input, kuota 20 pesan/jam. Pemanggilan Gemini di-mock (tanpa jaringan)."""


def _mock(monkeypatch):
    monkeypatch.setattr("app.ai.ask_gemini", lambda message, history=None: "jawaban uji")


def test_ai_wajib_login(app):
    assert app.test_client().post("/ai/chat", json={"message": "halo"}).status_code == 401


def test_ai_pesan_kosong_ditolak(make_user, login, monkeypatch):
    _mock(monkeypatch)
    assert login(make_user("pasien")).post("/ai/chat", json={"message": "   "}).status_code == 400


def test_ai_pesan_terlalu_panjang_ditolak(make_user, login, monkeypatch):
    _mock(monkeypatch)
    assert login(make_user("pasien")).post("/ai/chat", json={"message": "a" * 4001}).status_code == 400


def test_ai_kuota_20_pesan_per_jam(make_user, login, monkeypatch):
    _mock(monkeypatch)
    c = login(make_user("pasien"))
    for _ in range(20):
        assert c.post("/ai/chat", json={"message": "tanya"}).status_code == 200
    assert c.post("/ai/chat", json={"message": "tanya"}).status_code == 429


def test_ai_error_produksi_tidak_membocorkan_detail(make_user, login, monkeypatch):
    def boom(message, history=None):
        raise RuntimeError("DETAIL-INTERNAL-RAHASIA")
    monkeypatch.setattr("app.ai.ask_gemini", boom)
    r = login(make_user("pasien")).post("/ai/chat", json={"message": "halo"})
    assert r.status_code == 502 and b"DETAIL-INTERNAL-RAHASIA" not in r.data
