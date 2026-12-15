from datetime import UTC, date, datetime, time

import pytest

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import ConflictingBookings, InvalidInput, NotFound
from tirasvakti.domain.models import ClosedDay
from tirasvakti.domain.time import SHOP_TZ
from tirasvakti.services.admin import AdminService
from tirasvakti.services.booking import BookingService

DAY = date(2026, 12, 14)  # a Monday
NOW = datetime.combine(DAY, time(8), tzinfo=SHOP_TZ).astimezone(UTC)
NINE_TO_SIX = WorkingHours(time(9), time(18))


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return two_barber_shop()


@pytest.fixture
def admin(uow: FakeUnitOfWork) -> AdminService:
    return AdminService(lambda: uow, lambda: NOW)


def book_at_ten(uow: FakeUnitOfWork, barber_id: int = 1) -> None:
    start = datetime.combine(DAY, time(10), tzinfo=SHOP_TZ)
    BookingService(lambda: uow, lambda: NOW).book(1, barber_id, start, "Ali Kaya", "05551112233")


def test_lists_include_inactive(admin: AdminService) -> None:
    assert [b.id for b in admin.barbers()] == [1, 2, 3]
    assert [s.id for s in admin.services()] == [1, 2]


def test_add_and_update_barber(admin: AdminService) -> None:
    added = admin.add_barber("  Can   Usta ")
    assert (added.name, added.is_active, added.position) == ("Can Usta", True, 3)
    changed = admin.update_barber(added.id, name="Can", position=0)
    assert (changed.name, changed.position) == ("Can", 0)
    with pytest.raises(NotFound):
        admin.update_barber(99, name="X Y")
    with pytest.raises(InvalidInput):
        admin.add_barber("C")


def test_service_rules(admin: AdminService) -> None:
    added = admin.add_service("Sakal", "Beard", 15, 150)
    assert (added.duration_min, added.price_try, added.is_active) == (15, 150, True)
    for duration, price in ((10, 100), (255, 100), (30, -1)):
        with pytest.raises(InvalidInput):
            admin.add_service("Sakal", "Beard", duration, price)
    with pytest.raises(InvalidInput):
        admin.add_service(" ", "Beard", 15, 100)
    assert admin.update_service(added.id, price_try=175).price_try == 175
    with pytest.raises(InvalidInput):
        admin.update_service(added.id, duration_min=20)
    with pytest.raises(NotFound):
        admin.update_service(99, price_try=1)


def test_deactivating_with_future_bookings_conflicts(
    uow: FakeUnitOfWork, admin: AdminService
) -> None:
    book_at_ten(uow)
    with pytest.raises(ConflictingBookings) as caught:
        admin.update_barber(1, is_active=False)
    assert len(caught.value.bookings) == 1
    with pytest.raises(ConflictingBookings):
        admin.update_service(1, is_active=False)
    assert admin.update_barber(2, is_active=False).is_active is False
    assert all(b.is_active for b in admin.barbers() if b.id == 1)


def test_hours_replace_the_week(admin: AdminService) -> None:
    week = {0: WorkingHours(time(10), time(16)), 5: NINE_TO_SIX}
    admin.set_hours(1, week)
    assert admin.hours(1) == week
    with pytest.raises(InvalidInput):
        admin.set_hours(1, {7: NINE_TO_SIX})
    with pytest.raises(InvalidInput):
        admin.set_hours(1, {0: WorkingHours(time(18), time(9))})
    with pytest.raises(NotFound):
        admin.hours(99)


def test_shrinking_hours_under_a_booking_conflicts(
    uow: FakeUnitOfWork, admin: AdminService
) -> None:
    book_at_ten(uow)
    with pytest.raises(ConflictingBookings):
        admin.set_hours(1, {0: WorkingHours(time(11), time(18))})
    with pytest.raises(ConflictingBookings):
        admin.set_hours(1, {1: NINE_TO_SIX})
    assert admin.hours(1)[0] == NINE_TO_SIX
    admin.set_hours(1, {0: WorkingHours(time(10), time(10, 30))})


def test_closed_days(uow: FakeUnitOfWork, admin: AdminService) -> None:
    admin.add_closed_day(date(2026, 12, 25), "Bayram")
    assert admin.closed_days() == [ClosedDay(date(2026, 12, 25), "Bayram")]
    admin.remove_closed_day(date(2026, 12, 25))
    assert admin.closed_days() == []
    with pytest.raises(NotFound):
        admin.remove_closed_day(date(2026, 12, 25))
    book_at_ten(uow)
    with pytest.raises(ConflictingBookings):
        admin.add_closed_day(DAY, None)
    with pytest.raises(InvalidInput):
        admin.add_closed_day(date(2026, 12, 26), "x" * 81)


def test_blank_note_is_stored_as_none(admin: AdminService) -> None:
    admin.add_closed_day(date(2026, 12, 31), "   ")
    assert admin.closed_days() == [ClosedDay(date(2026, 12, 31), None)]
