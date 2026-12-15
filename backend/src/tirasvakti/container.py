from datetime import UTC, datetime, timedelta

from fastapi import FastAPI
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.adapters.http.app import create_app
from tirasvakti.adapters.http.ratelimit import RateLimiter
from tirasvakti.logging import configure_logging
from tirasvakti.services.admin import AdminService
from tirasvakti.services.auth import AuthService
from tirasvakti.services.booking import BookingService
from tirasvakti.settings import load_settings

BOOKINGS_PER_IP_PER_HOUR = 10
FAILED_LOGINS_PER_IP = 5


def now() -> datetime:
    return datetime.now(UTC)


def make_engine(url: str) -> Engine:
    # Without hide_parameters a failed INSERT would put names and phones in error logs.
    return create_engine(url, pool_pre_ping=True, hide_parameters=True)


def create_app_from_env() -> FastAPI:
    """The only place that wires real adapters together. Used by uvicorn --factory."""
    configure_logging()
    settings = load_settings()
    engine = make_engine(settings.database_url)

    def db_ok() -> bool:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return False
        return True

    return create_app(
        service=BookingService(lambda: SqlUnitOfWork(engine), now),
        db_ok=db_ok,
        shop=settings.shop,
        limiter=RateLimiter(BOOKINGS_PER_IP_PER_HOUR, timedelta(hours=1), now),
        trusted_proxies=settings.trusted_proxies,
        auth=AuthService(lambda: SqlUnitOfWork(engine), now),
        admin=AdminService(lambda: SqlUnitOfWork(engine), now),
        login_limiter=RateLimiter(FAILED_LOGINS_PER_IP, timedelta(minutes=15), now),
        cookie_secure=settings.cookie_secure,
    )
