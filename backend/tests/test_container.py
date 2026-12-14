import pytest
from fastapi.testclient import TestClient

from tests.test_settings import SHOP_ENV
from tirasvakti.container import create_app_from_env


def test_health_reports_unreachable_database(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in SHOP_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:1/db?connect_timeout=2")
    response = TestClient(create_app_from_env()).get("/api/health")
    assert response.status_code == 503
