from datetime import UTC, date, datetime, time

import pytest
from sqlalchemy import Engine

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.domain.errors import SlotUnavailable
from tirasvakti.domain.time import SHOP_TZ
from tirasvakti.services.admin import AdminService

DAY = date(2026, 12, 14)
NOW = datetime.combine(DAY, time(8), tzinfo=SHOP_TZ).astimezone(UTC)


def local(hour: int) -> datetime:
    return datetime.combine(DAY, time(hour), tzinfo=SHOP_TZ)


def test_owner_bookings_on_postgres(engine: Engine, seed: Seed) -> None:
    admin = AdminService(lambda: SqlUnitOfWork(engine), lambda: NOW)
    customer = admin.add_booking(
        seed.barber_1,
        local(20),
        "customer",
        service_id=seed.service,
        name="Ali",
        phone="05551112233",
    )
    block = admin.add_booking(seed.barber_1, local(12), "block", minutes=45, note="Mola")
    with pytest.raises(SlotUnavailable):
        admin.add_booking(seed.barber_1, local(12), "block", minutes=15)
    day = admin.bookings(DAY)
    assert [b.id for b in day] == [block.id, customer.id]
    assert day[0] == block
    assert admin.cancel_booking(block.id).status == "cancelled"
    assert [b.status for b in admin.bookings(DAY)] == ["cancelled", "active"]
