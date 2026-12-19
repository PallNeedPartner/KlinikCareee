"""Konfigurasi rilis: tidak ada fallback secret di production."""
import pytest


def _env(monkeypatch, tmp_path, secret=None, production=True, db=True):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    if secret is not None:
        monkeypatch.setenv("SECRET_KEY", secret)
    monkeypatch.setenv("SEED_DEMO_DATA", "false")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    if db:
        monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'cfg.db'}")
    if production:
        monkeypatch.setenv("APP_ENV", "production")
    else:
        monkeypatch.delenv("APP_ENV", raising=False)
        monkeypatch.delenv("VERCEL", raising=False)


@pytest.mark.parametrize("bad", [None, "", "change-this-secret", "ganti-dengan-string-acak-panjang", "pendek"])
def test_production_menolak_secret_kosong_atau_lemah(monkeypatch, tmp_path, bad):
    _env(monkeypatch, tmp_path, secret=bad)
    from app import create_app
    with pytest.raises(RuntimeError):
        create_app()


def test_production_menolak_tanpa_database_url(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, secret="k" * 40, db=False)
    from app import create_app
    with pytest.raises(RuntimeError):
        create_app()


def test_production_menerima_secret_kuat(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, secret="k" * 40)
    from app import create_app
    assert create_app().config["SECRET_KEY"] == "k" * 40


def test_dev_tanpa_secret_tidak_memakai_nilai_tertanam(monkeypatch, tmp_path):
    _env(monkeypatch, tmp_path, secret=None, production=False)
    from app import create_app
    key = create_app().config["SECRET_KEY"]
    assert key != "change-this-secret" and len(key) >= 32


def test_cookie_session_httponly_dan_samesite(app):
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
