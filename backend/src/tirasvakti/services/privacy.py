from collections.abc import Callable
from datetime import datetime, timedelta

from tirasvakti.domain.ports import UnitOfWork

# KVKK: keep a customer's name and phone only as long as the appointment needs them.
RETENTION = timedelta(days=30)


def purge_personal_data(uow: Callable[[], UnitOfWork], now: datetime) -> int:
    with uow() as work:
        count = work.bookings.erase_personal_data(now - RETENTION, now)
        work.commit()
    return count
