from datetime import date, datetime
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from tirasvakti.domain.models import Barber, Booking, Service


class BookingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    service_id: int
    barber_id: int | None = None
    start: AwareDatetime
    name: str = Field(max_length=200)
    phone: str = Field(max_length=40)


class TokenIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=200)


class ShopOut(BaseModel):
    name: str
    address: str
    phone: str
    demo: bool


class ServiceOut(BaseModel):
    id: int
    name_tr: str
    name_en: str
    duration_min: int
    price_try: int

    @classmethod
    def of(cls, service: Service) -> ServiceOut:
        return cls(
            id=service.id,
            name_tr=service.name_tr,
            name_en=service.name_en,
            duration_min=service.duration_min,
            price_try=service.price_try,
        )


class BarberOut(BaseModel):
    id: int
    name: str

    @classmethod
    def of(cls, barber: Barber) -> BarberOut:
        return cls(id=barber.id, name=barber.name)


class AvailabilityOut(BaseModel):
    date: date
    starts: list[datetime]


class BookingOut(BaseModel):
    """Never carries the customer's name or phone."""

    id: UUID
    barber_id: int
    service_id: int | None
    start: datetime
    end: datetime
    status: str

    @classmethod
    def of(cls, booking: Booking) -> BookingOut:
        return cls(
            id=booking.id,
            barber_id=booking.barber_id,
            service_id=booking.service_id,
            start=booking.span.start,
            end=booking.span.end,
            status=booking.status,
        )


class BookingEnvelope(BaseModel):
    booking: BookingOut


class CreatedOut(BookingEnvelope):
    cancel_token: str


class ConflictItem(BaseModel):
    id: UUID
    barber_id: int
    start: datetime
    end: datetime


class ConflictOut(BaseModel):
    error: str
    message: str
    bookings: list[ConflictItem]
