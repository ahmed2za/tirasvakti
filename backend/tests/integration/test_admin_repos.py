from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import Engine

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.models import ClosedDay
from tirasvakti.domain.time import SHOP_TZ
from tirasvakti.services.admin import AdminService
from tirasvakti.services.booking import BookingService

DAY = date(2026, 12, 14)
NOW = datetime.combine(DAY, time(8), tzinfo=SHOP_TZ).astimezone(UTC)


def test_admin_catalog_on_postgres(engine: Engine, seed: Seed) -> None:
    admin = AdminService(lambda: SqlUnitOfWork(engine), lambda: NOW)
    can = admin.add_barber("Can")
    assert can.position == 2
    assert admin.update_barber(can.id, is_active=False, name="Can Usta").name == "Can Usta"
    assert [b.name for b in admin.barbers()] == ["Ahmet", "Mehmet", "Can Usta"]
    beard = admin.add_service("Sakal", "Beard", 15, 150)
    assert admin.update_service(beard.id, name_en="Beard trim").name_en == "Beard trim"
    assert len(admin.services()) == 2
    week = {d: WorkingHours(time(9), time(18)) for d in range(6)}
    admin.set_hours(seed.barber_1, week)
    admin.set_hours(seed.barber_1, week)
    assert admin.hours(seed.barber_1) == week
    admin.add_closed_day(date(2026, 12, 25), "Bayram")
    admin.add_closed_day(date(2026, 12, 25), "Tatil")
    assert admin.closed_days() == [ClosedDay(date(2026, 12, 25), "Tatil")]
    admin.remove_closed_day(date(2026, 12, 25))
    assert admin.closed_days() == []


def test_future_active_on_postgres(engine: Engine, seed: Seed) -> None:
    admin = AdminService(lambda: SqlUnitOfWork(engine), lambda: NOW)
    admin.set_hours(seed.barber_1, {0: WorkingHours(time(9), time(18))})
    booking = BookingService(lambda: SqlUnitOfWork(engine), lambda: NOW)
    start = datetime.combine(DAY, time(10), tzinfo=SHOP_TZ)
    booking.book(seed.service, seed.barber_1, start, "Ali Kaya", "05551112233")
    with SqlUnitOfWork(engine) as uow:
        assert len(uow.bookings.future_active(NOW, barber_id=seed.barber_1)) == 1
        assert uow.bookings.future_active(NOW, barber_id=seed.barber_2) == []
        assert len(uow.bookings.future_active(NOW, service_id=seed.service, day=DAY)) == 1
        later = NOW + timedelta(days=1)
        assert uow.bookings.future_active(later) == []
