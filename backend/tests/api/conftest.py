from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta

import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti.adapters.http.app import create_app
from tirasvakti.adapters.http.ratelimit import RateLimiter
from tirasvakti.domain.time import SHOP_TZ
from tirasvakti.services.admin import AdminService
from tirasvakti.services.auth import AuthService
from tirasvakti.services.booking import BookingService
from tirasvakti.settings import ShopInfo

NOW = datetime(2026, 12, 14, 8, tzinfo=SHOP_TZ).astimezone(UTC)
SHOP = ShopInfo(name="Usta Berber", address="Fevzipaşa Cd. 12, Erzincan", phone="+904460000000")

ADMIN_EMAIL = "owner@example.com"
ADMIN_PASSWORD = "a long test password"
FAST_HASHER = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)

MakeClient = Callable[..., TestClient]


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return two_barber_shop()


@pytest.fixture
def make_client(uow: FakeUnitOfWork) -> MakeClient:
    def make(
        db_ok: bool = True,
        trusted_proxies: frozenset[str] = frozenset(),
        service: BookingService | None = None,
        cookie_secure: bool = True,
    ) -> TestClient:
        auth = AuthService(lambda: uow, lambda: NOW, hasher=FAST_HASHER)
        if not uow.state.owners:
            auth.create_owner(ADMIN_EMAIL, ADMIN_PASSWORD)
        app = create_app(
            service=service or BookingService(lambda: uow, lambda: NOW),
            db_ok=lambda: db_ok,
            shop=SHOP,
            limiter=RateLimiter(limit=10, window=timedelta(hours=1), clock=lambda: NOW),
            trusted_proxies=trusted_proxies,
            auth=auth,
            admin=AdminService(lambda: uow, lambda: NOW),
            login_limiter=RateLimiter(limit=5, window=timedelta(minutes=15), clock=lambda: NOW),
            cookie_secure=cookie_secure,
        )
        return TestClient(app, raise_server_exceptions=False)

    return make


@pytest.fixture
def client(make_client: MakeClient) -> TestClient:
    return make_client()


def local(hour: int, minute: int = 0) -> str:
    return datetime.combine(NOW.date(), time(hour, minute), tzinfo=SHOP_TZ).isoformat()
