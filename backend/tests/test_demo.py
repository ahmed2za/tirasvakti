from datetime import UTC, date, datetime

import pytest
from argon2 import PasswordHasher

from tests.fakes import FakeUnitOfWork
from tirasvakti import cli
from tirasvakti.demo import DEMO_EMAIL, DEMO_PASSWORD, seed_demo
from tirasvakti.services.auth import AuthService

# Sunday 13 December 2026, 13:00 in Istanbul: the shop is closed today.
NOW = datetime(2026, 12, 13, 10, tzinfo=UTC)
FAST = PasswordHasher(time_cost=1, memory_cost=8, parallelism=1)


def empty() -> FakeUnitOfWork:
    return FakeUnitOfWork(barbers=[], services=[], hours={})


def test_seed_fills_a_believable_shop() -> None:
    uow = empty()
    seed_demo(lambda: uow, lambda: NOW, hasher=FAST)
    state = uow.state
    assert [b.name for b in state.barbers] == ["Ahmet Usta", "Mehmet"]
    assert [s.name_en for s in state.services] == ["Haircut", "Beard trim", "Haircut and beard"]
    # Monday to Saturday for both barbers, Sunday closed.
    assert sorted({weekday for _, weekday in state.hours}) == [0, 1, 2, 3, 4, 5]
    entries = [booking for booking, _ in state.bookings.values()]
    assert {b.local_day for b in entries} == {date(2026, 12, 14), date(2026, 12, 15)}
    assert {b.source for b in entries} == {"web", "owner"}
    assert any(b.kind == "block" for b in entries)
    assert AuthService(lambda: uow, lambda: NOW, hasher=FAST).login(DEMO_EMAIL, DEMO_PASSWORD)


def test_reset_demo_refuses_without_demo_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wiped: list[bool] = []
    monkeypatch.delenv("DEMO", raising=False)
    monkeypatch.setattr(cli, "build_demo_reset", lambda: lambda: wiped.append(True))
    assert cli.main(["reset-demo"]) == 1
    assert wiped == []
    assert "DEMO=true" in capsys.readouterr().err


def test_reset_demo_runs_in_demo_mode(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    wiped: list[bool] = []
    monkeypatch.setenv("DEMO", "true")
    monkeypatch.setattr(cli, "build_demo_reset", lambda: lambda: wiped.append(True))
    assert cli.main(["reset-demo"]) == 0
    assert wiped == [True]
    assert "demo" in capsys.readouterr().out
