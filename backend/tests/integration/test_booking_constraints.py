import threading
import time
from datetime import UTC, date, datetime
from typing import Any

import pytest
from sqlalchemy import Engine, insert, text, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.exc import IntegrityError

from tests.integration.conftest import Seed
from tirasvakti.adapters.db.tables import bookings

DAY = date(2026, 12, 14)
OVERLAP = "23P01"
UNIQUE = "23505"
CHECK = "23514"


def during(start: tuple[int, int], end: tuple[int, int]) -> Range[datetime]:
    # Istanbul is UTC+3, so 10:00 local is 07:00 UTC.
    return Range(
        datetime(2026, 12, 14, start[0] - 3, start[1], tzinfo=UTC),
        datetime(2026, 12, 14, end[0] - 3, end[1], tzinfo=UTC),
        bounds="[)",
    )


def customer(
    seed: Seed, barber: int, span: Range[datetime], phone: str = "+905551112233", **extra: Any
) -> dict[str, Any]:
    return {
        "barber_id": barber,
        "kind": "customer",
        "service_id": seed.service,
        "customer_name": "Ali Kaya",
        "customer_phone": phone,
        "during": span,
        "local_day": DAY,
        "source": "web",
        **extra,
    }


def add(engine: Engine, row: dict[str, Any]) -> None:
    with engine.begin() as conn:
        conn.execute(insert(bookings).values(**row))


def sqlstate(error: IntegrityError) -> str | None:
    return getattr(error.orig, "sqlstate", None)


def test_overlapping_active_bookings_rejected(engine: Engine, seed: Seed) -> None:
    add(engine, customer(seed, seed.barber_1, during((10, 0), (10, 30))))
    with pytest.raises(IntegrityError) as caught:
        add(engine, customer(seed, seed.barber_1, during((10, 15), (10, 45)), "+905550000000"))
    assert sqlstate(caught.value) == OVERLAP


def test_back_to_back_bookings_allowed(engine: Engine, seed: Seed) -> None:
    add(engine, customer(seed, seed.barber_1, during((10, 0), (10, 30))))
    add(engine, customer(seed, seed.barber_1, during((10, 30), (11, 0)), "+905550000000"))


def test_other_barber_same_time_allowed(engine: Engine, seed: Seed) -> None:
    add(engine, customer(seed, seed.barber_1, during((10, 0), (10, 30))))
    add(engine, customer(seed, seed.barber_2, during((10, 0), (10, 30)), "+905550000000"))


def test_cancelled_booking_frees_time(engine: Engine, seed: Seed) -> None:
    add(engine, customer(seed, seed.barber_1, during((10, 0), (10, 30))))
    with engine.begin() as conn:
        conn.execute(update(bookings).values(status="cancelled"))
    add(engine, customer(seed, seed.barber_1, during((10, 15), (10, 45)), "+905550000000"))


def test_block_also_prevents_overlap(engine: Engine, seed: Seed) -> None:
    add(
        engine,
        {
            "barber_id": seed.barber_1,
            "kind": "block",
            "during": during((12, 0), (13, 0)),
            "local_day": DAY,
            "source": "owner",
            "note": "Mola",
        },
    )
    with pytest.raises(IntegrityError) as caught:
        add(engine, customer(seed, seed.barber_1, during((12, 30), (13, 0))))
    assert sqlstate(caught.value) == OVERLAP


def wait_until_blocked_on_lock(engine: Engine, pid: int) -> None:
    deadline = time.monotonic() + 10
    with engine.connect() as watcher:
        while time.monotonic() < deadline:
            event = watcher.execute(
                text("SELECT wait_event_type FROM pg_stat_activity WHERE pid = :pid"),
                {"pid": pid},
            ).scalar()
            if event == "Lock":
                return
            time.sleep(0.05)
    pytest.fail("second insert never waited for the first one")


def test_second_insert_waits_for_first_then_fails(engine: Engine, seed: Seed) -> None:
    span = during((10, 0), (10, 30))
    outcome: list[str] = []

    def second() -> None:
        with engine.connect() as conn:
            pid_box.append(conn.execute(text("SELECT pg_backend_pid()")).scalar_one())
            try:
                conn.execute(
                    insert(bookings).values(**customer(seed, seed.barber_1, span, "+905550000002"))
                )
                conn.commit()
                outcome.append("ok")
            except IntegrityError as error:
                outcome.append(sqlstate(error) or "unknown")

    pid_box: list[int] = []
    with engine.connect() as first:
        # First booking is written but not committed yet, like a request mid-flight.
        first.execute(
            insert(bookings).values(**customer(seed, seed.barber_1, span, "+905550000001"))
        )
        worker = threading.Thread(target=second)
        worker.start()
        while not pid_box:
            time.sleep(0.01)
        wait_until_blocked_on_lock(engine, pid_box[0])
        first.commit()
    worker.join(timeout=10)
    assert outcome == [OVERLAP]


def test_one_web_booking_per_phone_per_day(engine: Engine, seed: Seed) -> None:
    add(engine, customer(seed, seed.barber_1, during((10, 0), (10, 30))))
    with pytest.raises(IntegrityError) as caught:
        add(engine, customer(seed, seed.barber_2, during((15, 0), (15, 30))))
    assert sqlstate(caught.value) == UNIQUE
    add(engine, customer(seed, seed.barber_2, during((15, 0), (15, 30)), source="owner"))


def test_range_must_be_half_open(engine: Engine, seed: Seed) -> None:
    closed = during((10, 0), (10, 30))
    closed = Range(closed.lower, closed.upper, bounds="[]")
    with pytest.raises(IntegrityError) as caught:
        add(engine, customer(seed, seed.barber_1, closed))
    assert sqlstate(caught.value) == CHECK


def test_customer_booking_requires_name_and_phone(engine: Engine, seed: Seed) -> None:
    with pytest.raises(IntegrityError) as caught:
        add(engine, customer(seed, seed.barber_1, during((10, 0), (10, 30)), customer_phone=None))
    assert sqlstate(caught.value) == CHECK
