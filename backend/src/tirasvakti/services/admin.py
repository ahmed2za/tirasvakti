import unicodedata
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime

from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import ConflictingBookings, InvalidInput, NotFound
from tirasvakti.domain.models import Barber, Booking, ClosedDay, Service
from tirasvakti.domain.ports import UnitOfWork
from tirasvakti.domain.rules import normalize_name
from tirasvakti.domain.time import SHOP_TZ

NOTE_MAX = 80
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
            future = uow.bookings.future_active(self._clock(), barber_id=barber_id)
            # Owner-made bookings may sit outside hours on purpose, so only web bookings count.
            self._refuse_if_any([b for b in future if b.source == "web" and _outside(b, week)])
            uow.schedule.set_week(barber_id, week)
            uow.commit()

    def closed_days(self) -> list[ClosedDay]:
        with self._uow() as uow:
            return uow.schedule.closed_days()

    def add_closed_day(self, day: date, note: str | None) -> None:
        if note is not None:
            note = " ".join(note.split()) or None
            if note and len(note) > NOTE_MAX:
                raise InvalidInput(f"note must be at most {NOTE_MAX} characters")
        with self._uow() as uow:
            self._refuse_if_any(uow.bookings.future_active(self._clock(), day=day))
            uow.schedule.add_closed_day(day, note)
            uow.commit()

    def remove_closed_day(self, day: date) -> None:
        with self._uow() as uow:
            if not uow.schedule.remove_closed_day(day):
                raise NotFound("day is not closed")
            uow.commit()

    @staticmethod
    def _refuse_if_any(bookings: list[Booking]) -> None:
        if bookings:
            raise ConflictingBookings("cancel or move these bookings first", bookings)
