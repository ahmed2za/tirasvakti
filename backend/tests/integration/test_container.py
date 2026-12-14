from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from tests.integration.conftest import Seed
from tests.test_settings import SHOP_ENV
from tirasvakti.container import create_app_from_env
from tirasvakti.domain.time import SHOP_TZ


def test_app_from_env_talks_to_postgres(
    database_url: str, seed: Seed, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key, value in SHOP_ENV.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("DATABASE_URL", database_url)
    client = TestClient(create_app_from_env())
    assert client.get("/api/health").json() == {"status": "ok"}
    assert [b["name"] for b in client.get("/api/barbers").json()] == ["Ahmet", "Mehmet"]
    today = datetime.now(SHOP_TZ).date().isoformat()
    params: dict[str, str | int] = {"service_id": seed.service, "date": today}
    assert client.get("/api/availability", params=params).json()["starts"] == []
