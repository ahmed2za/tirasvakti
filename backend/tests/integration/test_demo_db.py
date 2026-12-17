from datetime import UTC, datetime

from argon2 import PasswordHasher
from sqlalchemy import Engine, func, select

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.tables import barbers, bookings, owners
from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.demo import seed_demo, wipe_all

NOW = datetime(2026, 12, 13, 10, tzinfo=UTC)


def count(engine: Engine, table: object) -> int:
    with engine.connect() as conn:
        return int(conn.execute(select(func.count()).select_from(table)).scalar_one())  # type: ignore[arg-type]


def test_wipe_then_seed_on_postgres(engine: Engine, seed: Seed) -> None:
    wipe_all(engine)
    assert count(engine, barbers) == 0
    fast = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    seed_demo(lambda: SqlUnitOfWork(engine), lambda: NOW, hasher=fast)
    assert count(engine, barbers) == 2
    assert count(engine, owners) == 1
    assert count(engine, bookings) > 0
    # Twice in a row works: the ids start again from 1.
    wipe_all(engine)
    seed_demo(lambda: SqlUnitOfWork(engine), lambda: NOW, hasher=fast)
    with engine.connect() as conn:
        assert conn.execute(select(func.min(barbers.c.id))).scalar_one() == 1
