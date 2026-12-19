from datetime import UTC, datetime, timedelta

from argon2 import PasswordHasher
from sqlalchemy import Engine

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.uow import SqlUnitOfWork
from tirasvakti.domain.models import Owner
from tirasvakti.services.auth import AuthService

NOW = datetime(2026, 12, 14, 9, tzinfo=UTC)


def test_owner_and_session_roundtrip(engine: Engine, seed: Seed) -> None:
    uow = SqlUnitOfWork(engine)
    with uow:
        owner_id = uow.owners.add("owner@example.com", "hash")
        uow.sessions.add(owner_id, b"live", NOW + timedelta(days=7))
        uow.sessions.add(owner_id, b"old", NOW - timedelta(seconds=1))
        uow.commit()
    with uow:
        owner = Owner(id=owner_id, email="owner@example.com", password_hash="hash")
        assert uow.owners.by_email("owner@example.com") == owner
        assert uow.owners.by_email("other@example.com") is None
        assert uow.sessions.owner_for(b"live", NOW) == owner
        assert uow.sessions.owner_for(b"old", NOW) is None
        uow.sessions.delete(b"live")
        uow.commit()
    with uow:
        assert uow.sessions.owner_for(b"live", NOW) is None


def test_auth_service_on_postgres(engine: Engine, seed: Seed) -> None:
    fast = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    auth = AuthService(lambda: SqlUnitOfWork(engine), lambda: NOW, hasher=fast)
    auth.create_owner("Owner@Example.com", "a long test password")
    token = auth.login("owner@example.com", "a long test password")
    assert auth.owner(token).email == "owner@example.com"


def test_extend_updates_only_when_a_day_old(engine: Engine, seed: Seed) -> None:
    uow = SqlUnitOfWork(engine)
    first = NOW + timedelta(days=7)
    with uow:
        owner_id = uow.owners.add("owner@example.com", "hash")
        uow.sessions.add(owner_id, b"tok", first)
        uow.sessions.extend(b"tok", first + timedelta(hours=23))
        uow.commit()
    with uow:
        assert uow.sessions.owner_for(b"tok", first - timedelta(seconds=1)) is not None
        assert uow.sessions.owner_for(b"tok", first) is None
        uow.sessions.extend(b"tok", first + timedelta(days=2))
        uow.commit()
    with uow:
        assert uow.sessions.owner_for(b"tok", first + timedelta(days=1)) is not None
