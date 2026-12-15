from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

import pytest

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti.domain.errors import InvalidInput, NotFound, SlotUnavailable
from tirasvakti.domain.time import SHOP_TZ
from tirasvakti.services.admin import AdminService
from tirasvakti.services.booking import BookingService

DAY = date(2026, 12, 14)
NOW = datetime.combine(DAY, time(8), tzinfo=SHOP_TZ).astimezone(UTC)


def local(hour: int, minute: int = 0) -> datetime:
    return datetime.combine(DAY, time(hour, minute), tzinfo=SHOP_TZ)


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return two_barber_shop()


@pytest.fixture
def admin(uow: FakeUnitOfWork) -> AdminService:
    return AdminService(lambda: uow, lambda: NOW)


def test_day_list_has_both_kinds_in_order(uow: FakeUnitOfWork, admin: AdminService) -> None:
    BookingService(lambda: uow, lambda: NOW).book(1, 1, local(11), "Ali Kaya", "05551112233")
    admin.add_booking(1, local(13), "block", minutes=60, note="Mola")
    admin.add_booking(2, local(9), "customer", service_id=1, name="Veli", phone="05550000000")
    day = admin.bookings(DAY)
    assert [(b.kind, b.barber_id) for b in day] == [("customer", 2), ("customer", 1), ("block", 1)]
    block = day[2]
    assert (block.note, block.customer_name, block.service_id, block.source) == (
        "Mola",
        None,
        None,
        "owner",
    )
    assert block.span.end - block.span.start == timedelta(hours=1)
    assert admin.bookings(DAY + timedelta(days=1)) == []


def test_block_over_a_booking_is_unavailable(uow: FakeUnitOfWork, admin: AdminService) -> None:
    BookingService(lambda: uow, lambda: NOW).book(1, 1, local(11), "Ali Kaya", "05551112233")
    with pytest.raises(SlotUnavailable):
        admin.add_booking(1, local(10, 45), "block", minutes=30)
    admin.add_booking(1, local(11, 30), "block", minutes=15)


def test_owner_may_book_outside_hours_and_past_the_phone_limit(admin: AdminService) -> None:
    admin.add_booking(1, local(20), "customer", service_id=1, name="Ali Kaya", phone="05551112233")
    admin.add_booking(2, local(21), "customer", service_id=1, name="Ali Kaya", phone="05551112233")
    assert len(admin.bookings(DAY)) == 2


def test_owner_booking_rules(admin: AdminService) -> None:
    bad = [
        dict(barber_id=1, start=local(10, 5), kind="block", minutes=15),
        dict(barber_id=1, start=local(10), kind="block", minutes=10),
        dict(barber_id=1, start=local(10), kind="block", minutes=735),
        dict(barber_id=1, start=local(10), kind="block", minutes=15, note="x" * 81),
        dict(
            barber_id=1,
            start=local(10),
            kind="customer",
            service_id=1,
            name="A",
            phone="05551112233",
        ),
        dict(barber_id=1, start=local(10), kind="customer", service_id=1, name="Ali", phone=None),
        dict(barber_id=1, start=local(10), kind="other", minutes=15),
    ]
    for kwargs in bad:
        with pytest.raises(InvalidInput):
            admin.add_booking(**kwargs)  # type: ignore[arg-type]
    with pytest.raises(NotFound):
        admin.add_booking(9, local(10), "block", minutes=15)
    with pytest.raises(NotFound):
        admin.add_booking(
            1, local(10), "customer", service_id=2, name="Ali Kaya", phone="05551112233"
        )


def test_owner_cancels_any_time(uow: FakeUnitOfWork, admin: AdminService) -> None:
    created = BookingService(lambda: uow, lambda: NOW).book(
        1, 1, local(9), "Ali Kaya", "05551112233"
    )
    cancelled = admin.cancel_booking(created.booking.id)
    assert cancelled.status == "cancelled"
    assert admin.cancel_booking(created.booking.id).status == "cancelled"
    block = admin.add_booking(1, local(9), "block", minutes=15)
    assert admin.cancel_booking(block.id).kind == "block"
    with pytest.raises(NotFound):
        admin.cancel_booking(uuid4())


def test_set_hours_for_unknown_barber(admin: AdminService) -> None:
    with pytest.raises(NotFound):
        admin.set_hours(99, {})


def test_out_of_range_start_is_invalid(admin: AdminService) -> None:
    from datetime import timezone

    extreme = datetime(9999, 12, 31, 23, 45, tzinfo=timezone(timedelta(hours=-14)))
    with pytest.raises(InvalidInput):
        admin.add_booking(1, extreme, "block", minutes=15)


def test_owner_booking_date_bounds(admin: AdminService) -> None:
    for start in (
        datetime(9999, 12, 31, 23, 45, tzinfo=UTC),
        NOW - timedelta(days=2),
        NOW + timedelta(days=400),
    ):
        with pytest.raises(InvalidInput):
            admin.add_booking(
                1, start.replace(minute=0, second=0, microsecond=0), "block", minutes=720
            )
    admin.add_booking(1, local(7), "block", minutes=15)


def test_fields_must_match_the_kind(admin: AdminService) -> None:
    with pytest.raises(InvalidInput):
        admin.add_booking(1, local(10), "block", minutes=15, name="Ali Kaya")
    with pytest.raises(InvalidInput):
        admin.add_booking(1, local(10), "block", minutes=15, service_id=1)
    with pytest.raises(InvalidInput):
        admin.add_booking(
            1, local(10), "customer", service_id=1, name="Ali Kaya", phone="05551112233", note="x"
        )
    with pytest.raises(InvalidInput):
        admin.add_booking(
            1, local(10), "customer", service_id=1, name="Ali Kaya", phone="05551112233", minutes=15
        )


def test_closed_day_returns_what_was_stored(admin: AdminService) -> None:
    assert admin.add_closed_day(date(2026, 12, 31), "  Yıl   başı ").note == "Yıl başı"
