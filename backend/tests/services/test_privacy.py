from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti.domain.models import Booking
from tirasvakti.domain.time import TimeRange, local_day
from tirasvakti.services.privacy import RETENTION, purge_personal_data

NOW = datetime(2027, 3, 1, 12, tzinfo=UTC)


def old(uow: FakeUnitOfWork, ended_ago: timedelta, kind: str = "customer") -> Booking:
    end = NOW - ended_ago
    customer = kind == "customer"
    booking = Booking(
        id=uuid4(),
        barber_id=1,
        service_id=1 if customer else None,
        customer_name="Ali Kaya" if customer else None,
        customer_phone="+905551112233" if customer else None,
        span=TimeRange(end - timedelta(minutes=30), end),
        local_day=local_day(end),
        status="active",
        source="owner",
        kind="customer" if customer else "block",
    )
    uow.state.bookings[booking.id] = (booking, None)
    return booking


def test_erases_only_bookings_older_than_thirty_days() -> None:
    uow = two_barber_shop()
    gone = old(uow, RETENTION + timedelta(days=1))
    kept = old(uow, RETENTION - timedelta(days=1))
    block = old(uow, RETENTION + timedelta(days=5), kind="block")
    assert purge_personal_data(lambda: uow, NOW) == 1
    with uow:
        erased = uow.bookings.by_id(gone.id)
        assert erased is not None
        assert (erased.customer_name, erased.customer_phone) == (None, None)
        assert erased.span == gone.span
        assert uow.bookings.by_id(kept.id) == kept
        assert uow.bookings.by_id(block.id) == block
    assert purge_personal_data(lambda: uow, NOW) == 0
    assert timedelta(days=30) == RETENTION
    assert isinstance(gone.local_day, date)
