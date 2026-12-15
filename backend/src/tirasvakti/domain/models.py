from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from tirasvakti.domain.time import TimeRange


@dataclass(frozen=True)
class Barber:
    id: int
    name: str
    is_active: bool
    position: int


@dataclass(frozen=True)
class Service:
    id: int
    name_tr: str
    name_en: str
    duration_min: int
    price_try: int
    is_active: bool
    position: int

    @property
    def duration(self) -> timedelta:
        return timedelta(minutes=self.duration_min)


@dataclass(frozen=True)
class Booking:
    id: UUID
    barber_id: int
    service_id: int | None
    customer_name: str | None
    customer_phone: str | None
    span: TimeRange
    local_day: date
    status: Literal["active", "cancelled"]
    source: Literal["web", "owner"]
    # A "block" is the owner's break (Mola): no service, no customer.
    kind: Literal["customer", "block"] = "customer"
    note: str | None = None


@dataclass(frozen=True)
class Owner:
    id: int
    email: str
    password_hash: str


@dataclass(frozen=True)
class ClosedDay:
    day: date
    note: str | None
