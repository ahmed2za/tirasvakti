import copy
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from types import TracebackType
from typing import Self
from uuid import UUID, uuid4

from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import DailyLimitReached, SlotUnavailable
from tirasvakti.domain.models import Barber, Booking, ClosedDay, Owner, Service
from tirasvakti.domain.time import TimeRange, local_day


@dataclass
class State:
    barbers: list[Barber]
    services: list[Service]
    hours: dict[tuple[int, int], WorkingHours]
    closed_days: dict[date, str | None]
    bookings: dict[UUID, tuple[Booking, bytes | None]] = field(default_factory=dict)
    owners: list[Owner] = field(default_factory=list)
    sessions: dict[bytes, tuple[int, datetime]] = field(default_factory=dict)


class FakeBarbers:
    def __init__(self, uow: FakeUnitOfWork) -> None:
        self.uow = uow

    def lock(self, barber_id: int) -> None:
        pass  # one thread, nothing to serialize

    def active(self) -> list[Barber]:
        found = [b for b in self.uow.state.barbers if b.is_active]
        return sorted(found, key=lambda b: (b.position, b.id))

    def get(self, barber_id: int) -> Barber | None:
        return next((b for b in self.uow.state.barbers if b.id == barber_id), None)

    def all(self) -> list[Barber]:
        return sorted(self.uow.state.barbers, key=lambda b: (b.position, b.id))

    def add(self, name: str) -> Barber:
        found = self.uow.state.barbers
        barber = Barber(max((b.id for b in found), default=0) + 1, name, True, len(found))
        found.append(barber)
        return barber

    def update(self, barber: Barber) -> None:
        found = self.uow.state.barbers
        found[:] = [barber if b.id == barber.id else b for b in found]


class FakeServices:
    def __init__(self, uow: FakeUnitOfWork) -> None:
        self.uow = uow

    def active(self) -> list[Service]:
        found = [s for s in self.uow.state.services if s.is_active]
        return sorted(found, key=lambda s: (s.position, s.id))

    def get(self, service_id: int) -> Service | None:
        return next((s for s in self.uow.state.services if s.id == service_id), None)

    def all(self) -> list[Service]:
        return sorted(self.uow.state.services, key=lambda s: (s.position, s.id))

    def add(self, name_tr: str, name_en: str, duration_min: int, price_try: int) -> Service:
        found = self.uow.state.services
        new_id = max((s.id for s in found), default=0) + 1
        service = Service(new_id, name_tr, name_en, duration_min, price_try, True, len(found))
        found.append(service)
        return service

    def update(self, service: Service) -> None:
        found = self.uow.state.services
        found[:] = [service if s.id == service.id else s for s in found]


class FakeSchedule:
    def __init__(self, uow: FakeUnitOfWork) -> None:
        self.uow = uow

    def hours(self, barber_id: int, weekday: int) -> WorkingHours | None:
        return self.uow.state.hours.get((barber_id, weekday))

    def is_closed(self, day: date) -> bool:
        return day in self.uow.state.closed_days

    def week(self, barber_id: int) -> dict[int, WorkingHours]:
        return {d: h for (b, d), h in self.uow.state.hours.items() if b == barber_id}

    def set_week(self, barber_id: int, week: dict[int, WorkingHours]) -> None:
        hours = self.uow.state.hours
        for key in [k for k in hours if k[0] == barber_id]:
            del hours[key]
        hours.update({(barber_id, d): h for d, h in week.items()})

    def closed_days(self) -> list[ClosedDay]:
        return [ClosedDay(d, n) for d, n in sorted(self.uow.state.closed_days.items())]

    def add_closed_day(self, day: date, note: str | None) -> None:
        self.uow.state.closed_days[day] = note

    def remove_closed_day(self, day: date) -> bool:
        if day not in self.uow.state.closed_days:
            return False
        del self.uow.state.closed_days[day]
        return True


class FakeBookings:
    """Applies the same overlap and phone rules as migration 0001."""

    def __init__(self, uow: FakeUnitOfWork) -> None:
        self.uow = uow

    def _active(self, kind: str | None = "customer") -> list[Booking]:
        return [
            b
            for b, _ in self.uow.state.bookings.values()
            if b.status == "active" and kind in (None, b.kind)
        ]

    def busy(self, barber_id: int, window: TimeRange) -> list[TimeRange]:
        spans = [b.span for b in self._active(None) if b.barber_id == barber_id]
        return sorted((s for s in spans if s.overlaps(window)), key=lambda s: s.start)

    def count_active(self, barber_id: int, day: date) -> int:
        return sum(1 for b in self._active() if b.barber_id == barber_id and b.local_day == day)

    def by_id(self, booking_id: UUID) -> Booking | None:
        found = self.uow.state.bookings.get(booking_id)
        return None if found is None else found[0]

    def erase_personal_data(self, ended_before: datetime, at: datetime) -> int:
        rows = self.uow.state.bookings
        found = [
            (b, h)
            for b, h in rows.values()
            if b.kind == "customer" and b.customer_name is not None and b.span.end < ended_before
        ]
        for b, h in found:
            rows[b.id] = (replace(b, customer_name=None, customer_phone=None), h)
        return len(found)

    def on_day(self, day: date) -> list[Booking]:
        found = [b for b, _ in self.uow.state.bookings.values() if b.local_day == day]
        return sorted(found, key=lambda b: b.span.start)

    def future_active(
        self,
        now: datetime,
        barber_id: int | None = None,
        service_id: int | None = None,
        day: date | None = None,
    ) -> list[Booking]:
        found = [
            b
            for b in self._active()
            if b.span.end > now
            and barber_id in (None, b.barber_id)
            and service_id in (None, b.service_id)
            and day in (None, b.local_day)
        ]
        return sorted(found, key=lambda b: b.span.start)

    def add(self, booking: Booking, token_hash: bytes | None) -> None:
        if booking.barber_id in self.uow.fail_next_add_for:
            self.uow.fail_next_add_for.discard(booking.barber_id)
            raise SlotUnavailable("lost the race")
        if self.busy(booking.barber_id, booking.span):
            raise SlotUnavailable("time is taken")
        if booking.source == "web" and any(
            b.source == "web"
            and b.customer_phone == booking.customer_phone
            and b.local_day == booking.local_day
            for b in self._active()
        ):
            raise DailyLimitReached("one booking per phone per day")
        self.uow.state.bookings[booking.id] = (booking, token_hash)

    def get(self, booking_id: UUID) -> tuple[Booking, bytes | None] | None:
        found = self.uow.state.bookings.get(booking_id)
        return found if found is not None and found[0].kind == "customer" else None

    def cancel(self, booking_id: UUID, at: datetime) -> None:
        booking, token_hash = self.uow.state.bookings[booking_id]
        self.uow.state.bookings[booking_id] = (replace(booking, status="cancelled"), token_hash)


class FakeOwners:
    def __init__(self, uow: FakeUnitOfWork) -> None:
        self.uow = uow

    def by_email(self, email: str) -> Owner | None:
        return next((o for o in self.uow.state.owners if o.email == email), None)

    def add(self, email: str, password_hash: str) -> int:
        owner = Owner(id=len(self.uow.state.owners) + 1, email=email, password_hash=password_hash)
        self.uow.state.owners.append(owner)
        return owner.id


class FakeSessions:
    def __init__(self, uow: FakeUnitOfWork) -> None:
        self.uow = uow

    def add(self, owner_id: int, token_hash: bytes, expires_at: datetime) -> None:
        self.uow.state.sessions[token_hash] = (owner_id, expires_at)

    def owner_for(self, token_hash: bytes, now: datetime) -> Owner | None:
        found = self.uow.state.sessions.get(token_hash)
        if found is None or found[1] <= now:
            return None
        return next(o for o in self.uow.state.owners if o.id == found[0])

    def extend(self, token_hash: bytes, expires_at: datetime) -> None:
        found = self.uow.state.sessions.get(token_hash)
        if found is not None and found[1] < expires_at - timedelta(days=1):
            self.uow.state.sessions[token_hash] = (found[0], expires_at)

    def delete(self, token_hash: bytes) -> None:
        self.uow.state.sessions.pop(token_hash, None)

    def delete_expired(self, now: datetime) -> None:
        for key in [k for k, (_, exp) in self.uow.state.sessions.items() if exp <= now]:
            del self.uow.state.sessions[key]


class FakeUnitOfWork:
    def __init__(
        self,
        barbers: list[Barber],
        services: list[Service],
        hours: dict[tuple[int, int], WorkingHours],
        closed_days: set[date] | None = None,
        blocks: list[tuple[int, TimeRange]] | None = None,
    ) -> None:
        closed = dict.fromkeys(closed_days or set())
        self._committed = State(barbers, services, hours, closed)
        for barber_id, span in blocks or []:
            block = Booking(
                id=uuid4(),
                barber_id=barber_id,
                service_id=None,
                customer_name=None,
                customer_phone=None,
                span=span,
                local_day=local_day(span.start),
                status="active",
                source="owner",
                kind="block",
            )
            self._committed.bookings[block.id] = (block, None)
        self.state = self._committed
        self.fail_next_add_for: set[int] = set()
        self.barbers = FakeBarbers(self)
        self.services = FakeServices(self)
        self.schedule = FakeSchedule(self)
        self.bookings = FakeBookings(self)
        self.owners = FakeOwners(self)
        self.sessions = FakeSessions(self)

    def __enter__(self) -> Self:
        self.state = copy.deepcopy(self._committed)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.state = self._committed

    def commit(self) -> None:
        self._committed = copy.deepcopy(self.state)


def two_barber_shop() -> FakeUnitOfWork:
    """Ahmet and Mehmet work 09:00 to 18:00 every day; one active 30 minute haircut."""
    nine_to_six = WorkingHours(opens_at=time(9), closes_at=time(18))
    return FakeUnitOfWork(
        barbers=[
            Barber(id=1, name="Ahmet", is_active=True, position=0),
            Barber(id=2, name="Mehmet", is_active=True, position=1),
            Barber(id=3, name="Eski", is_active=False, position=2),
        ],
        services=[
            Service(1, "Saç kesimi", "Haircut", 30, 250, is_active=True, position=0),
            Service(2, "Eski", "Old", 30, 100, is_active=False, position=1),
        ],
        hours={(b, d): nine_to_six for b in (1, 2) for d in range(7)},
    )
