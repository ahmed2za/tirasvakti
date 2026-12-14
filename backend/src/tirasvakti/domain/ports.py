from datetime import date, datetime
from types import TracebackType
from typing import Protocol, Self
from uuid import UUID

from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.models import Barber, Booking, Owner, Service
from tirasvakti.domain.time import TimeRange


class BarberRepo(Protocol):
    def active(self) -> list[Barber]: ...
    def get(self, barber_id: int) -> Barber | None: ...


class ServiceRepo(Protocol):
    def active(self) -> list[Service]: ...
    def get(self, service_id: int) -> Service | None: ...


class ScheduleRepo(Protocol):
    def hours(self, barber_id: int, weekday: int) -> WorkingHours | None: ...
    def is_closed(self, day: date) -> bool: ...


class BookingRepo(Protocol):
    def busy(self, barber_id: int, window: TimeRange) -> list[TimeRange]:
        """Active bookings and blocks of the barber that overlap `window`."""
        ...

    def count_active(self, barber_id: int, day: date) -> int: ...

    def add(self, booking: Booking, token_hash: bytes) -> None:
        """Raises SlotUnavailable on overlap and DailyLimitReached on the phone rule."""
        ...

    def get(self, booking_id: UUID) -> tuple[Booking, bytes | None] | None:
        """Customer bookings only; a block id gives None."""
        ...

    def cancel(self, booking_id: UUID, at: datetime) -> None: ...


class OwnerRepo(Protocol):
    def by_email(self, email: str) -> Owner | None: ...
    def add(self, email: str, password_hash: str) -> int: ...


class SessionRepo(Protocol):
    def add(self, owner_id: int, token_hash: bytes, expires_at: datetime) -> None: ...

    def owner_for(self, token_hash: bytes, now: datetime) -> Owner | None:
        """Only sessions that have not expired at `now`."""
        ...

    def delete(self, token_hash: bytes) -> None: ...


class UnitOfWork(Protocol):
    # Read-only, so an adapter may expose its own repository classes.
    @property
    def barbers(self) -> BarberRepo: ...
    @property
    def services(self) -> ServiceRepo: ...
    @property
    def schedule(self) -> ScheduleRepo: ...
    @property
    def bookings(self) -> BookingRepo: ...
    @property
    def owners(self) -> OwnerRepo: ...
    @property
    def sessions(self) -> SessionRepo: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Rolls back whatever was not committed."""
        ...

    def commit(self) -> None: ...
