import hashlib
from datetime import UTC, datetime, timedelta

import pytest
from argon2 import PasswordHasher

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti.domain.errors import InvalidCredentials, InvalidInput, Unauthorized
from tirasvakti.services.auth import AuthService

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)
PASSWORD = "a long test password"
FAST = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


class Clock:
    now = NOW

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def uow() -> FakeUnitOfWork:
    return two_barber_shop()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def auth(uow: FakeUnitOfWork, clock: Clock) -> AuthService:
    service = AuthService(lambda: uow, clock, hasher=FAST)
    service.create_owner("  Owner@Example.com ", PASSWORD)
    return service


def test_owner_email_is_stored_lowercase(uow: FakeUnitOfWork, auth: AuthService) -> None:
    with uow:
        owner = uow.owners.by_email("owner@example.com")
    assert owner is not None
    assert owner.password_hash.startswith("$argon2id$")


def test_create_owner_rules(auth: AuthService) -> None:
    for email, password in (
        ("owner@example.com", PASSWORD),
        ("nobody", PASSWORD),
        ("a@b.c", "short"),
    ):
        with pytest.raises(InvalidInput):
            auth.create_owner(email, password)


def test_login_stores_only_the_token_hash(uow: FakeUnitOfWork, auth: AuthService) -> None:
    token = auth.login("OWNER@example.com", PASSWORD)
    stored = list(uow.state.sessions)
    assert stored == [hashlib.sha256(token.encode()).digest()]
    assert auth.owner(token).email == "owner@example.com"


def test_wrong_password_and_unknown_email_look_the_same(auth: AuthService) -> None:
    with pytest.raises(InvalidCredentials) as wrong:
        auth.login("owner@example.com", "wrong password!!")
    with pytest.raises(InvalidCredentials) as unknown:
        auth.login("ghost@example.com", PASSWORD)
    with pytest.raises(InvalidCredentials):
        auth.login("not an email", PASSWORD)
    assert str(wrong.value) == str(unknown.value)


def test_logout_ends_the_session(auth: AuthService) -> None:
    token = auth.login("owner@example.com", PASSWORD)
    auth.logout(token)
    with pytest.raises(Unauthorized):
        auth.owner(token)
    with pytest.raises(Unauthorized):
        auth.owner("made-up")


def test_login_clears_expired_sessions(
    uow: FakeUnitOfWork, auth: AuthService, clock: Clock
) -> None:
    auth.login("owner@example.com", PASSWORD)
    clock.now = NOW + timedelta(days=8)
    auth.login("owner@example.com", PASSWORD)
    assert len(uow.state.sessions) == 1


def test_owner_extends_session_after_a_day(auth: AuthService, clock: Clock) -> None:
    token = auth.login("owner@example.com", PASSWORD)
    clock.now = NOW + timedelta(days=1, seconds=1)
    auth.owner(token)
    clock.now = NOW + timedelta(days=8)
    assert auth.owner(token).email == "owner@example.com"


def test_owner_does_not_extend_within_a_day(
    uow: FakeUnitOfWork, auth: AuthService, clock: Clock
) -> None:
    token = auth.login("owner@example.com", PASSWORD)
    clock.now = NOW + timedelta(hours=23)
    auth.owner(token)
    key = hashlib.sha256(token.encode()).digest()
    assert uow.state.sessions[key][1] == NOW + timedelta(days=7)


def test_session_expires_after_seven_idle_days(auth: AuthService, clock: Clock) -> None:
    token = auth.login("owner@example.com", PASSWORD)
    clock.now = NOW + timedelta(days=7)
    with pytest.raises(Unauthorized):
        auth.owner(token)
