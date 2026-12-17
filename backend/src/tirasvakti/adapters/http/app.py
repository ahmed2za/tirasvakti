import logging
import time
from collections.abc import Awaitable, Callable
from datetime import date
from uuid import UUID

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from tirasvakti.adapters.http.admin import admin_router
from tirasvakti.adapters.http.ratelimit import RateLimiter, client_ip
from tirasvakti.adapters.http.schemas import (
    AvailabilityOut,
    BarberOut,
    BookingEnvelope,
    BookingIn,
    BookingOut,
    ConflictItem,
    ConflictOut,
    CreatedOut,
    ServiceOut,
    ShopOut,
    TokenIn,
)
from tirasvakti.domain.errors import ConflictingBookings, DomainError
from tirasvakti.services.admin import AdminService
from tirasvakti.services.auth import AuthService
from tirasvakti.services.booking import BookingService
from tirasvakti.settings import ShopInfo

STATUS = {
    "not_found": 404,
    "invalid_input": 422,
    "slot_unavailable": 409,
    "daily_limit": 409,
    "cancel_window_closed": 409,
    "unauthorized": 401,
    "invalid_credentials": 401,
    "unsupported_media_type": 415,
    "conflicting_bookings": 409,
}
HTTP_CODES = {404: "not_found", 405: "method_not_allowed"}

request_log = logging.getLogger("tirasvakti.request")
error_log = logging.getLogger("tirasvakti.error")


def error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"error": code, "message": message}, status_code=status)


def create_app(
    service: BookingService,
    db_ok: Callable[[], bool],
    shop: ShopInfo,
    limiter: RateLimiter,
    trusted_proxies: frozenset[str],
    auth: AuthService,
    admin: AdminService,
    login_limiter: RateLimiter,
    cookie_secure: bool,
) -> FastAPI:
    app = FastAPI(title="tirasvakti", docs_url=None, redoc_url=None, openapi_url=None)

    def ip_of(request: Request) -> str:
        peer = request.client.host if request.client else None
        return client_ip(peer, request.headers.get("x-forwarded-for"), trusted_proxies)

    @app.middleware("http")
    async def log_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            request_log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
        response = error(STATUS.get(exc.code, 400), exc.code, str(exc))
        if isinstance(exc, ConflictingBookings):
            body = ConflictOut(
                error=exc.code,
                message=str(exc),
                bookings=[
                    ConflictItem(id=b.id, barber_id=b.barber_id, start=b.span.start, end=b.span.end)
                    for b in exc.bookings
                ],
            )
            response = JSONResponse(body.model_dump(mode="json"), status_code=409)
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        parts = [
            ".".join(str(p) for p in e["loc"][1:]) + ": " + str(e["msg"]) for e in exc.errors()
        ]
        return error(422, "invalid_input", "; ".join(parts))

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        return error(
            exc.status_code, HTTP_CODES.get(exc.status_code, "http_error"), str(exc.detail)
        )

    @app.exception_handler(Exception)
    async def crash(_: Request, exc: Exception) -> JSONResponse:
        error_log.error("unhandled error", exc_info=exc)
        return error(500, "internal_error", "something went wrong")

    @app.get("/api/health")
    def health() -> JSONResponse:
        if db_ok():
            return JSONResponse({"status": "ok"})
        return JSONResponse({"status": "unavailable"}, status_code=503)

    @app.get("/api/shop")
    def shop_info() -> ShopOut:
        return ShopOut(name=shop.name, address=shop.address, phone=shop.phone, demo=shop.demo)

    @app.get("/api/services")
    def list_services() -> list[ServiceOut]:
        return [ServiceOut.of(s) for s in service.services()]

    @app.get("/api/barbers")
    def list_barbers() -> list[BarberOut]:
        return [BarberOut.of(b) for b in service.barbers()]

    @app.get("/api/availability")
    def availability(service_id: int, date: date, barber_id: int | None = None) -> AvailabilityOut:
        return AvailabilityOut(date=date, starts=service.availability(service_id, date, barber_id))

    @app.post("/api/bookings", status_code=201, response_model=CreatedOut)
    def create_booking(
        body: BookingIn, request: Request, response: Response
    ) -> CreatedOut | JSONResponse:
        if not limiter.hit(ip_of(request)):
            return error(429, "rate_limited", "too many bookings from this address, try later")
        # The token is shown once; keep it out of browser and proxy caches.
        response.headers["Cache-Control"] = "no-store"
        created = service.book(body.service_id, body.barber_id, body.start, body.name, body.phone)
        return CreatedOut(booking=BookingOut.of(created.booking), cancel_token=created.cancel_token)

    @app.post("/api/bookings/{booking_id}/view")
    def view_booking(booking_id: UUID, body: TokenIn) -> BookingEnvelope:
        return BookingEnvelope(booking=BookingOut.of(service.view(booking_id, body.token)))

    @app.post("/api/bookings/{booking_id}/cancel")
    def cancel_booking(booking_id: UUID, body: TokenIn) -> BookingEnvelope:
        return BookingEnvelope(booking=BookingOut.of(service.cancel(booking_id, body.token)))

    app.include_router(admin_router(auth, admin, login_limiter, cookie_secure, ip_of))
    return app
