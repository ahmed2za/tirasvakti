from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import Engine, insert, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.tables import barbers, bookings, closed_days, working_hours
from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import DailyLimitReached, SlotUnavailable
from tirasvakti.domain.models import Booking
from tirasvakti.domain.time import SHOP_TZ, TimeRange
from tirasvakti.services.booking import BookingService, hash_token

DAY = date(2026, 12, 14)


def span(hour: int, minutes: int = 30) -> TimeRange:
    start = datetime.combine(DAY, time(hour), tzinfo=SHOP_TZ).astimezone(UTC)
    return TimeRange(start=start, end=start + timedelta(minutes=minutes))


def booking(seed: Seed, barber: int, at: TimeRange, phone: str = "+905551112233") -> Booking:
    return Booking(
        id=uuid4(),
        barber_id=barber,
        service_id=seed.service,
        customer_name="Ali Kaya",
        customer_phone=phone,
        span=at,
        local_day=DAY,
        status="active",
        source="web",
    )


def add_block(engine: Engine, barber: int, at: TimeRange) -> None:
    with engine.begin() as conn:
        conn.execute(
            insert(bookings).values(
                barber_id=barber,
                kind="block",
                during=Range(at.start, at.end, bounds="[)"),
                local_day=DAY,
                source="owner",
            )
        )


@pytest.fixture
def uow(engine: Engine, seed: Seed) -> SqlUnitOfWork:
    with engine.begin() as conn:
        conn.execute(
            insert(working_hours),
            [
                {"barber_id": b, "weekday": d, "opens_at": time(9), "closes_at": time(18)}
                for b in (seed.barber_1, seed.barber_2)
                for d in range(7)
            ],
        )
        conn.execute(insert(closed_days).values(day=date(2026, 12, 25), note="Kapalı"))
    return SqlUnitOfWork(engine)


def test_active_barbers_and_services_ordered(
    engine: Engine, seed: Seed, uow: SqlUnitOfWork
) -> None:
    with engine.begin() as conn:
        conn.execute(update(barbers).where(barbers.c.id == seed.barber_1).values(position=5))
        conn.execute(insert(barbers).values(name="Eski", is_active=False))
    with uow:
        assert [b.id for b in uow.barbers.active()] == [seed.barber_2, seed.barber_1]
        old = uow.barbers.get(3)
        assert old is not None and not old.is_active
        assert uow.barbers.get(99) is None
        haircut = uow.services.get(seed.service)
        assert haircut is not None and haircut.duration == timedelta(minutes=30)
        assert [s.id for s in uow.services.active()] == [seed.service]
        assert uow.services.get(99) is None


def test_hours_and_closed_day(seed: Seed, uow: SqlUnitOfWork) -> None:
    with uow:
        assert uow.schedule.hours(seed.barber_1, 0) == WorkingHours(time(9), time(18))
        assert uow.schedule.hours(99, 0) is None
        assert uow.schedule.is_closed(date(2026, 12, 25))
        assert not uow.schedule.is_closed(DAY)


def test_add_then_get_roundtrip(seed: Seed, uow: SqlUnitOfWork) -> None:
    new = booking(seed, seed.barber_1, span(10))
    with uow:
        uow.bookings.add(new, b"hash")
        uow.commit()
    with uow:
        assert uow.bookings.get(new.id) == (new, b"hash")
        assert uow.bookings.get(uuid4()) is None


def test_add_overlap_raises_slot_unavailable(seed: Seed, uow: SqlUnitOfWork) -> None:
    with uow:
        uow.bookings.add(booking(seed, seed.barber_1, span(10)), b"x")
        uow.commit()
    with pytest.raises(SlotUnavailable), uow:
        uow.bookings.add(booking(seed, seed.barber_1, span(10), "+905550000000"), b"x")


def test_add_same_phone_same_day_raises_daily_limit(seed: Seed, uow: SqlUnitOfWork) -> None:
    with uow:
        uow.bookings.add(booking(seed, seed.barber_1, span(10)), b"x")
        uow.commit()
    with pytest.raises(DailyLimitReached), uow:
        uow.bookings.add(booking(seed, seed.barber_2, span(15)), b"x")


def test_busy_includes_blocks_excludes_cancelled(
    engine: Engine, seed: Seed, uow: SqlUnitOfWork
) -> None:
    add_block(engine, seed.barber_1, span(13, 60))
    gone = booking(seed, seed.barber_1, span(10))
    with uow:
        uow.bookings.add(gone, b"x")
        uow.bookings.cancel(gone.id, datetime.now(UTC))
        uow.commit()
    whole_day = TimeRange(span(0).start, span(0).start + timedelta(days=1))
    with uow:
        assert uow.bookings.busy(seed.barber_1, whole_day) == [span(13, 60)]
        assert uow.bookings.busy(seed.barber_2, whole_day) == []


def test_count_active_counts_customers_only(engine: Engine, seed: Seed, uow: SqlUnitOfWork) -> None:
    add_block(engine, seed.barber_1, span(13))
    gone = booking(seed, seed.barber_1, span(11), "+905550000000")
    with uow:
        uow.bookings.add(booking(seed, seed.barber_1, span(10)), b"x")
        uow.bookings.add(gone, b"x")
        uow.bookings.cancel(gone.id, datetime.now(UTC))
        uow.commit()
        assert uow.bookings.count_active(seed.barber_1, DAY) == 1


def test_cancel_sets_status_and_time(engine: Engine, seed: Seed, uow: SqlUnitOfWork) -> None:
    new = booking(seed, seed.barber_1, span(10))
    at = datetime(2026, 12, 14, 5, tzinfo=UTC)
    with uow:
        uow.bookings.add(new, b"x")
        uow.bookings.cancel(new.id, at)
        uow.commit()
    with uow:
        assert uow.bookings.get(new.id) == (replace(new, status="cancelled"), b"x")
    with engine.connect() as conn:
        assert conn.execute(select(bookings.c.cancelled_at)).scalar_one() == at


def test_block_is_not_returned_by_get(engine: Engine, seed: Seed, uow: SqlUnitOfWork) -> None:
    add_block(engine, seed.barber_1, span(13))
    with engine.connect() as conn:
        block_id = conn.execute(select(bookings.c.id)).scalar_one()
    with uow:
        assert uow.bookings.get(block_id) is None


def test_leaving_without_commit_rolls_back(seed: Seed, uow: SqlUnitOfWork) -> None:
    new = booking(seed, seed.barber_1, span(10))
    with uow:
        uow.bookings.add(new, b"x")
    with uow:
        assert uow.bookings.get(new.id) is None


def test_service_end_to_end_on_postgres(engine: Engine, seed: Seed, uow: SqlUnitOfWork) -> None:
    clock = lambda: datetime.combine(DAY, time(8), tzinfo=SHOP_TZ)  # noqa: E731
    service = BookingService(lambda: SqlUnitOfWork(engine), clock)
    starts = service.availability(seed.service, DAY, None)
    assert starts[0] == span(9).start
    created = service.book(seed.service, None, span(12).start, "Ali Kaya", "0555 111 22 33")
    assert service.view(created.booking.id, created.cancel_token) == created.booking
    with uow:
        stored = uow.bookings.get(created.booking.id)
    assert stored is not None and stored[1] == hash_token(created.cancel_token)
    assert service.cancel(created.booking.id, created.cancel_token).status == "cancelled"


def test_other_integrity_errors_are_not_hidden(seed: Seed, uow: SqlUnitOfWork) -> None:
    unknown_service = replace(booking(seed, seed.barber_1, span(10)), service_id=999)
    with pytest.raises(IntegrityError), uow:
        uow.bookings.add(unknown_service, b"x")


def test_database_errors_do_not_carry_personal_data(database_url: str, seed: Seed) -> None:
    from tirasvakti.container import make_engine

    engine = make_engine(database_url)
    unknown_service = replace(booking(seed, seed.barber_1, span(10)), service_id=999)
    with pytest.raises(IntegrityError) as caught, SqlUnitOfWork(engine) as uow:
        uow.bookings.add(unknown_service, b"x")
    assert "5551112233" not in str(caught.value)
    assert "Ali Kaya" not in str(caught.value)
    engine.dispose()
