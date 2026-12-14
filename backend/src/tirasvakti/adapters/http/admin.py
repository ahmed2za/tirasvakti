from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from tirasvakti.adapters.http.ratelimit import RateLimiter
from tirasvakti.domain.errors import InvalidCredentials, Unauthorized, UnsupportedMediaType
from tirasvakti.domain.models import Owner
from tirasvakti.services.auth import SESSION_DAYS, AuthService

COOKIE = "tv_session"


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(max_length=254)
    password: str = Field(max_length=1024)


class MeOut(BaseModel):
    email: str


def require_json(request: Request) -> None:
    # A cross-site HTML form cannot send application/json, so this blocks CSRF by forms.
    if request.method in {"POST", "PUT", "PATCH"}:
        media = request.headers.get("content-type", "").split(";")[0].strip().lower()
        if media != "application/json":
            raise UnsupportedMediaType("send JSON")


def admin_router(
    auth: AuthService,
    login_limiter: RateLimiter,
    cookie_secure: bool,
    ip_of: Callable[[Request], str],
) -> APIRouter:
    router = APIRouter(prefix="/api/admin", dependencies=[Depends(require_json)])

    def current_owner(tv_session: Annotated[str | None, Cookie()] = None) -> Owner:
        if not tv_session:
            raise Unauthorized("sign in first")
        return auth.owner(tv_session)

    @router.post("/login", status_code=204, response_model=None)
    def login(body: LoginIn, request: Request, response: Response) -> Response | None:
        ip = ip_of(request)
        if login_limiter.full(ip):
            return JSONResponse(
                {"error": "rate_limited", "message": "too many failed sign-ins, try later"},
                status_code=429,
            )
        try:
            token = auth.login(body.email, body.password)
        except InvalidCredentials:
            login_limiter.hit(ip)
            raise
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
    def logout(response: Response, tv_session: Annotated[str | None, Cookie()] = None) -> None:
        if tv_session:
            auth.logout(tv_session)
        response.delete_cookie(
            COOKIE, path="/api/admin", httponly=True, secure=cookie_secure, samesite="strict"
        )

    @router.get("/me")
    def me(owner: Annotated[Owner, Depends(current_owner)]) -> MeOut:
        return MeOut(email=owner.email)

    return router
