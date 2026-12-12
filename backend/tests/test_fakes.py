from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest

from tests.fakes import FakeUnitOfWork
from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import DailyLimitReached, SlotUnavailable
from tirasvakti.domain.models import Barber, Booking, Service
from tirasvakti.domain.ports import UnitOfWork
from tirasvakti.domain.time import TimeRange

DAY = date(2026, 12, 14)


def span(start_hour: int, minutes: int = 30) -> TimeRange:
    start = datetime(2026, 12, 14, start_hour - 3, 0, tzinfo=UTC)
    return TimeRange(start=start, end=start.replace(minute=minutes))


def booking(barber_id: int, at: TimeRange, phone: str = "+905551112233") -> Booking:
    return Booking(
        id=uuid4(),
        barber_id=barber_id,
        service_id=1,
        customer_name="Ali Kaya",
        customer_phone=phone,
        span=at,
        local_day=DAY,
        status="active",
        source="web",
    )


def make_uow() -> FakeUnitOfWork:
    return FakeUnitOfWork(
        barbers=[
            Barber(id=2, name="Mehmet", is_active=True, position=1),
            Barber(id=1, name="Ahmet", is_active=True, position=0),
            Barber(id=3, name="Eski", is_active=False, position=2),
        ],
        services=[
            Service(
                id=1,
                name_tr="Saç kesimi",
                name_en="Haircut",
                duration_min=30,
                price_try=250,
                is_active=True,
                position=0,
            )
        ],
        hours={(1, 0): WorkingHours(opens_at=time(9), closes_at=time(18))},
        closed_days={date(2026, 12, 25)},
        blocks=[(1, span(13, 59))],
    )


def test_fake_reads() -> None:
    # Annotated with the port so mypy checks the fake matches it.
    uow: UnitOfWork = make_uow()
    with uow:
        assert [b.id for b in uow.barbers.active()] == [1, 2]
        assert uow.barbers.get(3) is not None
        assert uow.services.get(9) is None
        haircut = uow.services.get(1)
        assert haircut is not None and haircut.duration == timedelta(minutes=30)
        assert uow.schedule.hours(1, 0) == WorkingHours(opens_at=time(9), closes_at=time(18))
        assert uow.schedule.hours(1, 1) is None
        assert uow.schedule.is_closed(date(2026, 12, 25))
        whole_day = TimeRange(
            start=datetime(2026, 12, 13, 21, tzinfo=UTC), end=datetime(2026, 12, 14, 21, tzinfo=UTC)
        )
        assert uow.bookings.busy(1, whole_day) == [span(13, 59)]
        assert uow.bookings.busy(2, whole_day) == []


def test_fake_add_rejects_overlap_and_daily_limit() -> None:
    uow = make_uow()
    first = booking(1, span(10))
    with uow:
        uow.bookings.add(first, b"hash")
        with pytest.raises(SlotUnavailable):
            uow.bookings.add(booking(1, span(10), "+905550000000"), b"x")
        with pytest.raises(DailyLimitReached):
            uow.bookings.add(booking(2, span(15)), b"x")
        uow.bookings.add(replace(booking(2, span(15)), source="owner"), b"x")
        uow.bookings.cancel(first.id, datetime(2026, 12, 14, 6, tzinfo=UTC))
        uow.bookings.add(booking(1, span(10), "+905550000000"), b"x")
        assert uow.bookings.count_active(1, DAY) == 1
        stored = uow.bookings.get(first.id)
        assert stored is not None and stored[0].status == "cancelled"
        assert stored[1] == b"hash"


def test_fake_lost_race_hook() -> None:
    uow = make_uow()
    uow.fail_next_add_for = {2}
    with uow:
        with pytest.raises(SlotUnavailable):
            uow.bookings.add(booking(2, span(10)), b"x")
        uow.bookings.add(booking(2, span(10)), b"x")


def test_fake_uncommitted_changes_are_dropped() -> None:
    uow = make_uow()
    kept, dropped = booking(1, span(10)), booking(2, span(11), "+905550000000")
    with uow:
        uow.bookings.add(kept, b"x")
        uow.commit()
    with uow:
        uow.bookings.add(dropped, b"x")
    with uow:
        assert uow.bookings.get(kept.id) is not None
        assert uow.bookings.get(dropped.id) is None
