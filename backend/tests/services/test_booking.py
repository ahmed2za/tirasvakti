import hashlib
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, time, timedelta, timezone
from uuid import uuid4

import pytest

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti.domain.errors import (
    CancelWindowClosed,
    DailyLimitReached,
    InvalidInput,
    NotFound,
    SlotUnavailable,
)
from tirasvakti.domain.time import SHOP_TZ
from tirasvakti.services.booking import BookingService

DAY = date(2026, 12, 14)
PHONE = "0555 111 22 33"


def local(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=SHOP_TZ)


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return two_barber_shop()


@pytest.fixture
def clock() -> Clock:
    return Clock(local(8))


@pytest.fixture
def service(uow: FakeUnitOfWork, clock: Clock) -> BookingService:
    tokens = iter(f"token-{n}" for n in range(100))
    return BookingService(lambda: uow, clock, new_token=lambda: next(tokens))


def test_lists_only_active_services_and_barbers(service: BookingService) -> None:
    assert [s.id for s in service.services()] == [1]
    assert [b.id for b in service.barbers()] == [1, 2]


def test_availability_for_one_barber(service: BookingService) -> None:
    assert service.availability(1, DAY, 1)[0] == local(9).astimezone(UTC)


def test_availability_any_barber_is_union(service: BookingService) -> None:
    service.book(1, 1, local(9), "Ali Kaya", PHONE)
    assert local(9).astimezone(UTC) not in service.availability(1, DAY, 1)
    starts = service.availability(1, DAY, None)
    assert starts.count(local(9).astimezone(UTC)) == 1
    assert starts == sorted(starts)


def test_availability_unknown_or_inactive_gives_not_found(service: BookingService) -> None:
    for service_id, barber_id in ((9, 1), (2, 1), (1, 3), (1, 9)):
        with pytest.raises(NotFound):
            service.availability(service_id, DAY, barber_id)


def test_availability_respects_closed_day(uow: FakeUnitOfWork, service: BookingService) -> None:
    uow.state.closed_days[DAY] = None
    assert service.availability(1, DAY, None) == []


def test_book_returns_token_and_stores_hash(service: BookingService, uow: FakeUnitOfWork) -> None:
    created = service.book(1, 1, local(10), "  Ali   Kaya ", PHONE)
    with uow:
        stored = uow.bookings.get(created.booking.id)
    assert stored is not None
    booking, token_hash = stored
    assert token_hash == hashlib.sha256(created.cancel_token.encode()).digest()
    assert booking.customer_name == "Ali Kaya"
    assert booking.customer_phone == "+905551112233"
    assert booking.local_day == DAY
    assert booking.status == "active"
    assert booking.span.end - booking.span.start == timedelta(minutes=30)


def test_book_rejects_bad_input_before_anything_else(service: BookingService) -> None:
    with pytest.raises(InvalidInput):
        service.book(1, 1, local(10), "A", PHONE)
    with pytest.raises(InvalidInput):
        service.book(1, 1, local(10), "Ali Kaya", "0312 111 22 33")


def test_book_off_grid_start_is_unavailable(service: BookingService) -> None:
    with pytest.raises(SlotUnavailable):
        service.book(1, 1, local(10, 7), "Ali Kaya", PHONE)


def test_book_taken_start_is_unavailable(service: BookingService) -> None:
    service.book(1, 1, local(10), "Ali Kaya", PHONE)
    with pytest.raises(SlotUnavailable):
        service.book(1, 1, local(10), "Veli Demir", "0555 000 00 00")


def test_book_inactive_barber_or_service_not_found(service: BookingService) -> None:
    with pytest.raises(NotFound):
        service.book(2, 1, local(10), "Ali Kaya", PHONE)
    with pytest.raises(NotFound):
        service.book(1, 3, local(10), "Ali Kaya", PHONE)


def test_any_barber_picks_least_busy(service: BookingService) -> None:
    service.book(1, 1, local(11), "Ali Kaya", "0555 000 00 01")
    service.book(1, 1, local(12), "Veli Demir", "0555 000 00 02")
    created = service.book(1, None, local(10), "Can Ak", PHONE)
    assert created.booking.barber_id == 2


def test_any_barber_retries_after_lost_race(service: BookingService, uow: FakeUnitOfWork) -> None:
    service.book(1, 1, local(11), "Ali Kaya", "0555 000 00 01")
    uow.fail_next_add_for = {2}
    created = service.book(1, None, local(10), "Can Ak", PHONE)
    assert created.booking.barber_id == 1


def test_any_barber_all_lost_is_unavailable(service: BookingService, uow: FakeUnitOfWork) -> None:
    uow.fail_next_add_for = {1, 2}
    with pytest.raises(SlotUnavailable):
        service.book(1, None, local(10), "Can Ak", PHONE)


def test_any_barber_with_nobody_free_is_unavailable(service: BookingService) -> None:
    service.book(1, 1, local(10), "Ali Kaya", "0555 000 00 01")
    service.book(1, 2, local(10), "Veli Demir", "0555 000 00 02")
    with pytest.raises(SlotUnavailable):
        service.book(1, None, local(10), "Can Ak", PHONE)


def test_daily_limit_not_retried(service: BookingService, uow: FakeUnitOfWork) -> None:
    service.book(1, 1, local(10), "Ali Kaya", PHONE)
    with pytest.raises(DailyLimitReached):
        service.book(1, None, local(15), "Ali Kaya", PHONE)


def test_view_with_right_token(service: BookingService) -> None:
    created = service.book(1, 1, local(10), "Ali Kaya", PHONE)
    assert service.view(created.booking.id, created.cancel_token) == created.booking


def test_view_wrong_token_or_other_id_is_not_found(service: BookingService) -> None:
    a = service.book(1, 1, local(10), "Ali Kaya", PHONE)
    b = service.book(1, 1, local(11), "Veli Demir", "0555 000 00 00")
    with pytest.raises(NotFound):
        service.view(b.booking.id, a.cancel_token)
    with pytest.raises(NotFound):
        service.view(uuid4(), a.cancel_token)


def test_cancel_before_window(service: BookingService) -> None:
    created = service.book(1, 1, local(12), "Ali Kaya", PHONE)
    cancelled = service.cancel(created.booking.id, created.cancel_token)
    assert cancelled.status == "cancelled"
    assert local(12).astimezone(UTC) in service.availability(1, DAY, 1)


def test_cancel_inside_two_hours_refused(service: BookingService, clock: Clock) -> None:
    created = service.book(1, 1, local(12), "Ali Kaya", PHONE)
    clock.now = local(10, 1)
    with pytest.raises(CancelWindowClosed):
        service.cancel(created.booking.id, created.cancel_token)
    clock.now = local(10)
    assert service.cancel(created.booking.id, created.cancel_token).status == "cancelled"


def test_cancel_twice_is_idempotent(service: BookingService, clock: Clock) -> None:
    created = service.book(1, 1, local(12), "Ali Kaya", PHONE)
    service.cancel(created.booking.id, created.cancel_token)
    clock.now = local(11, 30)
    again = service.cancel(created.booking.id, created.cancel_token)
    assert again.status == "cancelled"


def test_book_far_out_of_range_start_is_invalid(service: BookingService) -> None:
    extreme = datetime(9999, 12, 31, 23, 59, tzinfo=timezone(timedelta(hours=-14)))
    with pytest.raises(InvalidInput):
        service.book(1, 1, extreme, "Ali Kaya", PHONE)


def test_owner_change_between_check_and_insert_wins(uow: FakeUnitOfWork, clock: Clock) -> None:
    from tirasvakti.services.admin import AdminService

    admin = AdminService(lambda: uow, clock)
    changes: Iterator[Callable[[], object]] = iter(
        [
            lambda: admin.update_barber(1, is_active=False),
            lambda: admin.add_closed_day(DAY, None),
        ]
    )

    def token_after_owner_change() -> str:
        next(changes)()
        return "token"

    racing = BookingService(lambda: uow, clock, new_token=token_after_owner_change)
    with pytest.raises(SlotUnavailable):
        racing.book(1, 1, local(10), "Ali Kaya", PHONE)
    with pytest.raises(SlotUnavailable):
        racing.book(1, None, local(10), "Ali Kaya", PHONE)
    with uow:
        assert uow.bookings.on_day(DAY) == []
