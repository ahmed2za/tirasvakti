import unicodedata
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import ConflictingBookings, InvalidInput, NotFound
from tirasvakti.domain.models import Barber, Booking, ClosedDay, Service
from tirasvakti.domain.ports import UnitOfWork
from tirasvakti.domain.rules import normalize_name, normalize_phone
from tirasvakti.domain.time import SHOP_TZ, TimeRange, local_day, require_aware

NOTE_MAX = 80
# Owner bookings: fix yesterday's entries, plan up to a year ahead.
OWNER_PAST = timedelta(days=1)
OWNER_AHEAD = timedelta(days=365)
BLOCK_MAX_MIN = 720
LABEL_MAX = 60


def _label(raw: str, field: str) -> str:
    text = " ".join(raw.split())
    if not 1 <= len(text) <= LABEL_MAX or any(unicodedata.category(c)[0] == "C" for c in text):
        raise InvalidInput(f"{field} must be 1 to {LABEL_MAX} plain characters")
    return text


def _check_service(duration_min: int, price_try: int) -> None:
    if duration_min % 15 or not 15 <= duration_min <= 240:
        raise InvalidInput("duration must be 15 to 240 minutes in steps of 15")
    if price_try < 0:
        raise InvalidInput("price cannot be negative")


def _outside(booking: Booking, week: dict[int, WorkingHours]) -> bool:
    hours = week.get(booking.local_day.weekday())
    if hours is None:
        return True
    opens = datetime.combine(booking.local_day, hours.opens_at, tzinfo=SHOP_TZ)
    closes = datetime.combine(booking.local_day, hours.closes_at, tzinfo=SHOP_TZ)
    return booking.span.start < opens or booking.span.end > closes


def _lock_all(uow: UnitOfWork) -> None:
    # Same order everywhere, so two owner requests cannot deadlock.
    for barber in sorted(uow.barbers.all(), key=lambda b: b.id):
        uow.barbers.lock(barber.id)


def _note(raw: str | None) -> str | None:
    if raw is None:
        return None
    note = " ".join(raw.split()) or None
    if note and (len(note) > NOTE_MAX or any(unicodedata.category(c)[0] == "C" for c in note)):
        raise InvalidInput(f"note must be at most {NOTE_MAX} plain characters")
    return note


class AdminService:
    """Owner-only changes. Anything that would strand a future booking is refused, not applied."""

    def __init__(self, uow: Callable[[], UnitOfWork], clock: Callable[[], datetime]) -> None:
        self._uow = uow
        self._clock = clock

    def barbers(self) -> list[Barber]:
        with self._uow() as uow:
            return uow.barbers.all()

    def services(self) -> list[Service]:
        with self._uow() as uow:
            return uow.services.all()

    def add_barber(self, name: str) -> Barber:
        name = normalize_name(name)
        with self._uow() as uow:
            barber = uow.barbers.add(name)
            uow.commit()
        return barber

    def update_barber(
        self,
        barber_id: int,
        name: str | None = None,
        is_active: bool | None = None,
        position: int | None = None,
    ) -> Barber:
        with self._uow() as uow:
            barber = uow.barbers.get(barber_id)
            if barber is None:
                raise NotFound("barber not found")
            if barber.is_active and is_active is False:
                uow.barbers.lock(barber_id)
                self._refuse_if_any(uow.bookings.future_active(self._clock(), barber_id=barber_id))
            barber = replace(
                barber,
                name=barber.name if name is None else normalize_name(name),
                is_active=barber.is_active if is_active is None else is_active,
                position=barber.position if position is None else position,
            )
            uow.barbers.update(barber)
            uow.commit()
        return barber

    def add_service(self, name_tr: str, name_en: str, duration_min: int, price_try: int) -> Service:
        name_tr, name_en = _label(name_tr, "name_tr"), _label(name_en, "name_en")
        _check_service(duration_min, price_try)
        with self._uow() as uow:
            service = uow.services.add(name_tr, name_en, duration_min, price_try)
            uow.commit()
        return service

    def update_service(
        self,
        service_id: int,
        name_tr: str | None = None,
        name_en: str | None = None,
        duration_min: int | None = None,
        price_try: int | None = None,
        is_active: bool | None = None,
        position: int | None = None,
    ) -> Service:
        with self._uow() as uow:
            service = uow.services.get(service_id)
            if service is None:
                raise NotFound("service not found")
            if service.is_active and is_active is False:
                _lock_all(uow)
                found = uow.bookings.future_active(self._clock(), service_id=service_id)
                self._refuse_if_any(found)
            # Existing bookings keep their own length, so a new duration only affects new ones.
            service = replace(
                service,
                name_tr=service.name_tr if name_tr is None else _label(name_tr, "name_tr"),
                name_en=service.name_en if name_en is None else _label(name_en, "name_en"),
                duration_min=service.duration_min if duration_min is None else duration_min,
                price_try=service.price_try if price_try is None else price_try,
                is_active=service.is_active if is_active is None else is_active,
                position=service.position if position is None else position,
            )
            _check_service(service.duration_min, service.price_try)
            uow.services.update(service)
            uow.commit()
        return service

    def hours(self, barber_id: int) -> dict[int, WorkingHours]:
        with self._uow() as uow:
            if uow.barbers.get(barber_id) is None:
                raise NotFound("barber not found")
            return uow.schedule.week(barber_id)

    def set_hours(self, barber_id: int, week: dict[int, WorkingHours]) -> None:
        for weekday, hours in week.items():
            if not 0 <= weekday <= 6:
                raise InvalidInput("weekday must be 0 (Monday) to 6")
            if hours.opens_at >= hours.closes_at:
                raise InvalidInput("opening time must be before closing time")
        with self._uow() as uow:
            if uow.barbers.get(barber_id) is None:
                raise NotFound("barber not found")
            uow.barbers.lock(barber_id)
            future = uow.bookings.future_active(self._clock(), barber_id=barber_id)
            # Owner-made bookings may sit outside hours on purpose, so only web bookings count.
            self._refuse_if_any([b for b in future if b.source == "web" and _outside(b, week)])
            uow.schedule.set_week(barber_id, week)
            uow.commit()

    def closed_days(self) -> list[ClosedDay]:
        with self._uow() as uow:
            return uow.schedule.closed_days()

    def add_closed_day(self, day: date, note: str | None) -> ClosedDay:
        note = _note(note)
        with self._uow() as uow:
            _lock_all(uow)
            self._refuse_if_any(uow.bookings.future_active(self._clock(), day=day))
            uow.schedule.add_closed_day(day, note)
            uow.commit()
        return ClosedDay(day=day, note=note)

    def remove_closed_day(self, day: date) -> None:
        with self._uow() as uow:
            if not uow.schedule.remove_closed_day(day):
                raise NotFound("day is not closed")
            uow.commit()

    def bookings(self, day: date) -> list[Booking]:
        with self._uow() as uow:
            return uow.bookings.on_day(day)

    def add_booking(
        self,
        barber_id: int,
        start: datetime,
        kind: str,
        service_id: int | None = None,
        name: str | None = None,
        phone: str | None = None,
        minutes: int | None = None,
        note: str | None = None,
    ) -> Booking:
        """The owner may book outside working hours; overlaps are still refused by the database."""
        if kind not in ("customer", "block"):
            raise InvalidInput("kind must be customer or block")
        require_aware(start, "start")
        try:
            start = start.astimezone(UTC)
        except OverflowError as error:
            raise InvalidInput("start is out of range") from error
        now = self._clock()
        if not now - OWNER_PAST <= start <= now + OWNER_AHEAD:
            raise InvalidInput("start must be between yesterday and one year ahead")
        wall = start.astimezone(SHOP_TZ)
        if wall.minute % 15 or wall.second or wall.microsecond:
            raise InvalidInput("start must be on a 15 minute step")
        if kind == "customer" and (note is not None or minutes is not None):
            raise InvalidInput(
                "a customer booking takes its length from the service, without a note"
            )
        if kind == "block" and not (service_id is None and name is None and phone is None):
            raise InvalidInput("a block has no service, name or phone")
        if kind == "customer":
            if name is None or phone is None:
                raise InvalidInput("a customer booking needs a name and a phone")
            name, phone = normalize_name(name), normalize_phone(phone)
        else:
            if minutes is None or minutes % 15 or not 15 <= minutes <= BLOCK_MAX_MIN:
                raise InvalidInput(f"a block lasts 15 to {BLOCK_MAX_MIN} minutes in steps of 15")
            note = _note(note)
        with self._uow() as uow:
            barber = uow.barbers.get(barber_id)
            if barber is None or not barber.is_active:
                raise NotFound("barber not found")
            length = timedelta(minutes=minutes or 0)
            if kind == "customer":
                service = uow.services.get(service_id) if service_id is not None else None
                if service is None or not service.is_active:
                    raise NotFound("service not found")
                length = service.duration
            booking = Booking(
                id=uuid4(),
                barber_id=barber_id,
                service_id=service_id if kind == "customer" else None,
                customer_name=name if kind == "customer" else None,
                customer_phone=phone if kind == "customer" else None,
                span=TimeRange(start=start, end=start + length),
                local_day=local_day(start),
                status="active",
                source="owner",
                kind="customer" if kind == "customer" else "block",
                note=note if kind == "block" else None,
            )
            uow.bookings.add(booking, None)
            uow.commit()
        return booking

    def cancel_booking(self, booking_id: UUID) -> Booking:
        with self._uow() as uow:
            booking = uow.bookings.by_id(booking_id)
            if booking is None:
                raise NotFound("booking not found")
            if booking.status == "active":
                uow.bookings.cancel(booking_id, self._clock())
                uow.commit()
        return replace(booking, status="cancelled")

    @staticmethod
    def _refuse_if_any(bookings: list[Booking]) -> None:
        if bookings:
            raise ConflictingBookings("cancel or move these bookings first", bookings)
