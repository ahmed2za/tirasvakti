from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, select, text
from sqlalchemy.exc import IntegrityError

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.tables import bookings
from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.domain.models import Booking
from tirasvakti.domain.time import TimeRange, local_day
from tirasvakti.services.privacy import purge_personal_data

NOW = datetime(2027, 3, 1, 12, tzinfo=UTC)


def add(engine: Engine, seed: Seed, days_ago: int, phone: str) -> Booking:
    end = NOW - timedelta(days=days_ago)
    booking = Booking(
        id=uuid4(),
        barber_id=seed.barber_1,
        service_id=seed.service,
        customer_name="Ali Kaya",
        customer_phone=phone,
        span=TimeRange(end - timedelta(minutes=30), end),
        local_day=local_day(end),
        status="active",
        source="web",
    )
    with SqlUnitOfWork(engine) as uow:
        uow.bookings.add(booking, b"x")
        uow.commit()
    return booking


def test_purge_on_postgres(engine: Engine, seed: Seed) -> None:
    gone = add(engine, seed, 31, "+905550000001")
    kept = add(engine, seed, 29, "+905550000002")
    assert purge_personal_data(lambda: SqlUnitOfWork(engine), NOW) == 1
    assert purge_personal_data(lambda: SqlUnitOfWork(engine), NOW) == 0
    with engine.connect() as conn:
        rows = {r.id: r for r in conn.execute(select(bookings))}
    assert rows[gone.id].customer_name is None
    assert rows[gone.id].customer_phone is None
    assert rows[gone.id].erased_at == NOW
    assert rows[kept.id].customer_phone == "+905550000002"


def test_only_erased_customers_may_lack_name(engine: Engine, seed: Seed) -> None:
    booking = add(engine, seed, 1, "+905550000003")
    with pytest.raises(IntegrityError), engine.begin() as conn:
        conn.execute(
            text("UPDATE bookings SET customer_name = NULL WHERE id = :id"), {"id": booking.id}
        )
