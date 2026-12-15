import hashlib
import hmac
import secrets
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from tirasvakti.domain.availability import free_starts
from tirasvakti.domain.errors import CancelWindowClosed, InvalidInput, NotFound, SlotUnavailable
from tirasvakti.domain.models import Barber, Booking, Service
from tirasvakti.domain.ports import UnitOfWork
from tirasvakti.domain.rules import normalize_name, normalize_phone
from tirasvakti.domain.time import SHOP_TZ, TimeRange, local_day, require_aware

CANCEL_CUTOFF = timedelta(hours=2)


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _day_window(day: date) -> TimeRange:
    start = datetime.combine(day, datetime.min.time(), tzinfo=SHOP_TZ)
    end = datetime.combine(day + timedelta(days=1), datetime.min.time(), tzinfo=SHOP_TZ)
    return TimeRange(start=start, end=end)


@dataclass(frozen=True)
class Created:
    booking: Booking
    cancel_token: str


class BookingService:
    def __init__(
        self,
        uow: Callable[[], UnitOfWork],
        clock: Callable[[], datetime],
        new_token: Callable[[], str] = lambda: secrets.token_urlsafe(32),
    ) -> None:
        self._uow = uow
        self._clock = clock
        self._new_token = new_token

    def services(self) -> list[Service]:
        with self._uow() as uow:
            return uow.services.active()

    def barbers(self) -> list[Barber]:
        with self._uow() as uow:
            return uow.barbers.active()

    def availability(self, service_id: int, day: date, barber_id: int | None) -> list[datetime]:
        with self._uow() as uow:
            service, barbers = self._service_and_barbers(uow, service_id, barber_id)
            starts: set[datetime] = set()
            for barber in barbers:
                starts.update(self._free(uow, barber, service, day))
        return sorted(starts)

    def book(
        self, service_id: int, barber_id: int | None, start: datetime, name: str, phone: str
    ) -> Created:
        name, phone = normalize_name(name), normalize_phone(phone)
        require_aware(start, "start")
        try:
            start = start.astimezone(UTC)
        except OverflowError as error:
            raise InvalidInput("start is out of range") from error
        day = local_day(start)
        with self._uow() as uow:
            service, barbers = self._service_and_barbers(uow, service_id, barber_id)
            free = [b for b in barbers if start in self._free(uow, b, service, day)]
            # "Fark etmez": spread the work, least busy barber first.
            free.sort(key=lambda b: (uow.bookings.count_active(b.id, day), b.position, b.id))
        token = self._new_token()
        for barber in free:
            booking = Booking(
                id=uuid4(),
                barber_id=barber.id,
                service_id=service.id,
                customer_name=name,
                customer_phone=phone,
                span=TimeRange(start=start, end=start + service.duration),
                local_day=day,
                status="active",
                source="web",
            )
            try:
                with self._uow() as uow:
                    uow.barbers.lock(barber.id)
                    # The owner may have changed the barber, service, hours or closed days since
                    # the check above; look again while holding the barber's lock.
                    if not self._still_free(uow, barber.id, service.id, start, day):
                        continue
                    uow.bookings.add(booking, hash_token(token))
                    uow.commit()
            except SlotUnavailable:
                continue  # someone else took this barber in the meantime
            return Created(booking=booking, cancel_token=token)
        raise SlotUnavailable("this time is no longer free")

    def _still_free(
        self, uow: UnitOfWork, barber_id: int, service_id: int, start: datetime, day: date
    ) -> bool:
        barber, service = uow.barbers.get(barber_id), uow.services.get(service_id)
        if barber is None or not barber.is_active or service is None or not service.is_active:
            return False
        return start in self._free(uow, barber, service, day)

    def view(self, booking_id: UUID, token: str) -> Booking:
        with self._uow() as uow:
            return self._owned(uow, booking_id, token)

    def cancel(self, booking_id: UUID, token: str) -> Booking:
        with self._uow() as uow:
            booking = self._owned(uow, booking_id, token)
            if booking.status == "cancelled":
                return booking
            now = self._clock()
            if now > booking.span.start - CANCEL_CUTOFF:
                raise CancelWindowClosed("bookings can be cancelled until 2 hours before")
            uow.bookings.cancel(booking_id, now)
            uow.commit()
        return replace(booking, status="cancelled")

    def _service_and_barbers(
        self, uow: UnitOfWork, service_id: int, barber_id: int | None
    ) -> tuple[Service, list[Barber]]:
        service = uow.services.get(service_id)
        if service is None or not service.is_active:
            raise NotFound("service not found")
        if barber_id is None:
            return service, uow.barbers.active()
        barber = uow.barbers.get(barber_id)
        if barber is None or not barber.is_active:
            raise NotFound("barber not found")
        return service, [barber]

    def _free(self, uow: UnitOfWork, barber: Barber, service: Service, day: date) -> list[datetime]:
        return free_starts(
            day=day,
            duration=service.duration,
            hours=uow.schedule.hours(barber.id, day.weekday()),
            busy=uow.bookings.busy(barber.id, _day_window(day)),
            shop_closed=uow.schedule.is_closed(day),
            now=self._clock(),
        )

    def _owned(self, uow: UnitOfWork, booking_id: UUID, token: str) -> Booking:
        found = uow.bookings.get(booking_id)
        # Same answer for a wrong id and a wrong token, so ids cannot be probed.
        if (
            found is None
            or found[1] is None
            or not hmac.compare_digest(found[1], hash_token(token))
        ):
            raise NotFound("booking not found")
        return found[0]
