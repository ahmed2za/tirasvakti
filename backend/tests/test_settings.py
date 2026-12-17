import pytest

from tirasvakti.settings import ShopInfo, database_url, load_settings


def test_missing_database_url_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        database_url()


def test_database_url_comes_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1/db")
    assert database_url() == "postgresql+psycopg://u:p@127.0.0.1/db"


SHOP_ENV = {
    "DATABASE_URL": "postgresql+psycopg://u:p@127.0.0.1/db",
    "SHOP_NAME": "Usta Berber",
    "SHOP_ADDRESS": "Erzincan",
    "SHOP_PHONE": "+904460000000",
}


def test_load_settings_reads_shop_and_proxies(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SHOP_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("TRUSTED_PROXIES", " 172.18.0.5 ,10.0.0.1,")
    settings = load_settings()
    assert settings.shop == ShopInfo("Usta Berber", "Erzincan", "+904460000000")
    assert settings.trusted_proxies == frozenset({"172.18.0.5", "10.0.0.1"})
    monkeypatch.delenv("TRUSTED_PROXIES")
    assert load_settings().trusted_proxies == frozenset()
    assert load_settings().cookie_secure
    monkeypatch.setenv("COOKIE_SECURE", "false")
    assert not load_settings().cookie_secure


def test_missing_shop_setting_fails_loudly(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SHOP_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("SHOP_NAME")
    with pytest.raises(RuntimeError, match="SHOP_NAME"):
        load_settings()


def test_demo_is_off_unless_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SHOP_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("DEMO", raising=False)
    assert load_settings().shop.demo is False
    monkeypatch.setenv("DEMO", "true")
    assert load_settings().shop.demo is True
