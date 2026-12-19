from collections.abc import Callable
from datetime import date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from tirasvakti.adapters.http.ratelimit import RateLimiter
from tirasvakti.domain.availability import WorkingHours
from tirasvakti.domain.errors import (
    InvalidInput,
    Unauthorized,
    UnsupportedMediaType,
)
from tirasvakti.domain.models import Barber, Booking, Owner, Service
from tirasvakti.services.admin import AdminService
from tirasvakti.services.auth import SESSION_DAYS, AuthService

COOKIE = "tv_session"


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class MeOut(BaseModel):
    email: str


class TokenOut(BaseModel):
    token: str


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BarberIn(Strict):
    name: str = Field(max_length=200)


class BarberPatch(Strict):
    name: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None
    position: int | None = Field(default=None, ge=0, le=1000)


class AdminBarberOut(BaseModel):
    id: int
    name: str
    is_active: bool
    position: int

    @classmethod
    def of(cls, b: Barber) -> AdminBarberOut:
        return cls(id=b.id, name=b.name, is_active=b.is_active, position=b.position)


class ServiceIn(Strict):
    name_tr: str = Field(max_length=200)
    name_en: str = Field(max_length=200)
    duration_min: int
    price_try: int = Field(le=1_000_000)


class ServicePatch(Strict):
    name_tr: str | None = Field(default=None, max_length=200)
    name_en: str | None = Field(default=None, max_length=200)
    duration_min: int | None = None
    price_try: int | None = Field(default=None, le=1_000_000)
    is_active: bool | None = None
    position: int | None = Field(default=None, ge=0, le=1000)


class AdminServiceOut(BaseModel):
    id: int
    name_tr: str
    name_en: str
    duration_min: int
    price_try: int
    is_active: bool
    position: int

    @classmethod
    def of(cls, s: Service) -> AdminServiceOut:
        return cls(
            id=s.id,
            name_tr=s.name_tr,
            name_en=s.name_en,
            duration_min=s.duration_min,
            price_try=s.price_try,
            is_active=s.is_active,
            position=s.position,
        )


class DayHours(Strict):
    weekday: int
    opens_at: time
    closes_at: time


class Week(Strict):
    days: list[DayHours] = Field(max_length=7)


class AdminBookingIn(Strict):
    barber_id: int
    start: AwareDatetime
    kind: Literal["customer", "block"]
    service_id: int | None = None
    name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    minutes: int | None = None
    note: str | None = Field(default=None, max_length=200)


class AdminBookingOut(BaseModel):
    """For the owner only: carries the customer's name and phone."""

    id: UUID
    barber_id: int
    service_id: int | None
    kind: str
    status: str
    source: str
    start: datetime
    end: datetime
    customer_name: str | None
    customer_phone: str | None
    note: str | None

    @classmethod
    def of(cls, b: Booking) -> AdminBookingOut:
        return cls(
            id=b.id,
            barber_id=b.barber_id,
            service_id=b.service_id,
            kind=b.kind,
            status=b.status,
            source=b.source,
            start=b.span.start,
            end=b.span.end,
            customer_name=b.customer_name,
            customer_phone=b.customer_phone,
            note=b.note,
        )


def no_store(response: Response) -> None:
    # Admin answers hold names and phones; browsers and proxies must not keep them.
    response.headers["Cache-Control"] = "no-store"


class ClosedDayIO(Strict):
    day: date
    note: str | None = Field(default=None, max_length=200)


def token_of(request: Request) -> str | None:
    # The phone sends a Bearer header; the browser sends the cookie. The header wins.
    header = request.headers.get("authorization")
    if header is not None:
        scheme, _, value = header.partition(" ")
        return value.strip() if scheme.lower() == "bearer" else ""
    return request.cookies.get(COOKIE)


def require_json(request: Request) -> None:
    # A cross-site HTML form cannot send application/json, so this blocks CSRF by forms.
    if request.method in {"POST", "PUT", "PATCH"}:
        media = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if media != "application/json":
            raise UnsupportedMediaType("send JSON")


def admin_router(
    auth: AuthService,
    admin: AdminService,
    login_limiter: RateLimiter,
    cookie_secure: bool,
    ip_of: Callable[[Request], str],
) -> APIRouter:
    router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_json), Depends(no_store)])

    def current_owner(request: Request) -> Owner:
        token = token_of(request)
        if not token:
            raise Unauthorized("sign in first")
        return auth.owner(token)

    def sign_in(body: LoginIn, request: Request) -> str | None:
        """The new session token, or None when this address is over the limit."""
        ip = ip_of(request)
        # Count before verifying, so parallel guesses cannot all slip past the limit.
        if not login_limiter.hit(ip):
            return None
        token = auth.login(body.email, body.password)
        login_limiter.undo(ip)
        return token

    def rate_limited() -> JSONResponse:
        return JSONResponse(
            {"error": "rate_limited", "message": "too many failed sign-ins, try later"},
            status_code=429,
        )

    @router.post("/tokens", response_model=None)
    def tokens(body: LoginIn, request: Request) -> TokenOut | JSONResponse:
        token = sign_in(body, request)
        return rate_limited() if token is None else TokenOut(token=token)

    @router.post("/login", status_code=204, response_model=None)
    def login(body: LoginIn, request: Request, response: Response) -> Response | None:
        token = sign_in(body, request)
        if token is None:
            return rate_limited()
        response.set_cookie(
            COOKIE,
            token,
            max_age=SESSION_DAYS * 24 * 3600,
            path="/api/admin",
            httponly=True,
            secure=cookie_secure,
            samesite="strict",
        )
        return None

    @router.post("/logout", status_code=204)
    def logout(request: Request, response: Response) -> None:
        token = token_of(request)
        if token:
            auth.logout(token)
        response.delete_cookie(
            COOKIE, path="/api/admin", httponly=True, secure=cookie_secure, samesite="strict"
        )

    @router.get("/me")
    def me(owner: Annotated[Owner, Depends(current_owner)]) -> MeOut:
        return MeOut(email=owner.email)

    owner_only = APIRouter(dependencies=[Depends(current_owner)])

    @owner_only.get("/bookings")
    def day_bookings(date: date) -> list[AdminBookingOut]:
        return [AdminBookingOut.of(b) for b in admin.bookings(date)]

    @owner_only.post("/bookings", status_code=201)
    def add_booking(body: AdminBookingIn) -> AdminBookingOut:
        return AdminBookingOut.of(admin.add_booking(**body.model_dump()))

    @owner_only.post("/bookings/{booking_id}/cancel")
    def cancel_booking(booking_id: UUID) -> AdminBookingOut:
        return AdminBookingOut.of(admin.cancel_booking(booking_id))

    @owner_only.get("/barbers")
    def list_barbers() -> list[AdminBarberOut]:
        return [AdminBarberOut.of(b) for b in admin.barbers()]

    @owner_only.post("/barbers", status_code=201)
    def add_barber(body: BarberIn) -> AdminBarberOut:
        return AdminBarberOut.of(admin.add_barber(body.name))

    @owner_only.patch("/barbers/{barber_id}")
    def update_barber(barber_id: int, body: BarberPatch) -> AdminBarberOut:
        return AdminBarberOut.of(admin.update_barber(barber_id, **body.model_dump()))

    @owner_only.get("/services")
    def list_services() -> list[AdminServiceOut]:
        return [AdminServiceOut.of(s) for s in admin.services()]

    @owner_only.post("/services", status_code=201)
    def add_service(body: ServiceIn) -> AdminServiceOut:
        return AdminServiceOut.of(admin.add_service(**body.model_dump()))

    @owner_only.patch("/services/{service_id}")
    def update_service(service_id: int, body: ServicePatch) -> AdminServiceOut:
        return AdminServiceOut.of(admin.update_service(service_id, **body.model_dump()))

    @owner_only.get("/barbers/{barber_id}/hours")
    def get_hours(barber_id: int) -> Week:
        week = admin.hours(barber_id)
        days = [
            DayHours(weekday=d, opens_at=h.opens_at, closes_at=h.closes_at) for d, h in week.items()
        ]
        return Week(days=sorted(days, key=lambda d: d.weekday))

    @owner_only.put("/barbers/{barber_id}/hours")
    def set_hours(barber_id: int, body: Week) -> Week:
        week = {d.weekday: WorkingHours(d.opens_at, d.closes_at) for d in body.days}
        if len(week) != len(body.days):
            raise InvalidInput("each weekday may appear once")
        admin.set_hours(barber_id, week)
        return get_hours(barber_id)

    @owner_only.get("/closed-days")
    def list_closed_days() -> list[ClosedDayIO]:
        return [ClosedDayIO(day=c.day, note=c.note) for c in admin.closed_days()]

    @owner_only.post("/closed-days", status_code=201)
    def add_closed_day(body: ClosedDayIO) -> ClosedDayIO:
        saved = admin.add_closed_day(body.day, body.note)
        return ClosedDayIO(day=saved.day, note=saved.note)

    @owner_only.delete("/closed-days/{day}", status_code=204)
    def remove_closed_day(day: date) -> None:
        admin.remove_closed_day(day)

    router.include_router(owner_only)
    return router
