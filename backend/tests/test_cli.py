import getpass
from collections.abc import Iterator
from datetime import UTC

import pytest
from argon2 import PasswordHasher

from tests.fakes import FakeUnitOfWork, two_barber_shop
from tirasvakti import cli
from tirasvakti.services.auth import AuthService


@pytest.fixture
def uow(monkeypatch: pytest.MonkeyPatch) -> FakeUnitOfWork:
    uow = two_barber_shop()
    fast = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)
    monkeypatch.setattr(cli, "build_auth", lambda: AuthService(lambda: uow, cli.now, hasher=fast))
    return uow


def answers(monkeypatch: pytest.MonkeyPatch, *values: str) -> None:
    replies: Iterator[str] = iter(values)
    monkeypatch.setattr(getpass, "getpass", lambda prompt="": next(replies))


def test_create_owner(
    uow: FakeUnitOfWork, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers(monkeypatch, "a long test password", "a long test password")
    assert cli.main(["create-owner", "Owner@Example.com"]) == 0
    assert [o.email for o in uow.state.owners] == ["owner@example.com"]
    assert "created" in capsys.readouterr().out


def test_create_owner_refuses_mismatch_and_short(
    uow: FakeUnitOfWork, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers(monkeypatch, "a long test password", "a different password")
    assert cli.main(["create-owner", "owner@example.com"]) == 1
    answers(monkeypatch, "short", "short")
    assert cli.main(["create-owner", "owner@example.com"]) == 1
    assert uow.state.owners == []
    assert "do not match" in capsys.readouterr().err


def test_clock_is_utc() -> None:
    assert cli.now().tzinfo is UTC


def test_purge_command(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    uow = two_barber_shop()
    monkeypatch.setattr(cli, "build_uow_factory", lambda: lambda: uow)
    assert cli.main(["purge-personal-data"]) == 0
    assert "erased 0" in capsys.readouterr().out
