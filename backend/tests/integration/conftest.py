import os
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, insert, text

from tirasvakti.adapters.db.tables import barbers, services

BACKEND_DIR = Path(__file__).resolve().parents[2]


def alembic_config() -> Config:
    return Config(str(BACKEND_DIR / "alembic.ini"))


@pytest.fixture(scope="session")
def database_url() -> Iterator[str]:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set; integration tests need PostgreSQL")
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = url
    command.upgrade(alembic_config(), "head")
    yield url
    command.downgrade(alembic_config(), "base")
    if previous is None:
        del os.environ["DATABASE_URL"]
    else:
        os.environ["DATABASE_URL"] = previous


@pytest.fixture(scope="session")
def engine(database_url: str) -> Iterator[Engine]:
    engine = create_engine(database_url)
    yield engine
    engine.dispose()


@dataclass(frozen=True)
class Seed:
    barber_1: int
    barber_2: int
    service: int


@pytest.fixture
def seed(engine: Engine) -> Seed:
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE bookings, working_hours, closed_days, services, barbers, "
                "sessions, owners RESTART IDENTITY CASCADE"
            )
        )
        ids = conn.execute(
            insert(barbers).returning(barbers.c.id), [{"name": "Ahmet"}, {"name": "Mehmet"}]
        ).scalars()
        b1, b2 = list(ids)
        service = conn.execute(
            insert(services)
            .values(name_tr="Saç kesimi", name_en="Haircut", duration_min=30, price_try=250)
            .returning(services.c.id)
        ).scalar_one()
    return Seed(barber_1=b1, barber_2=b2, service=service)
