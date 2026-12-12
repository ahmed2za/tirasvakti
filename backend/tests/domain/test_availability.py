from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import pytest

from tirasvakti.domain.availability import WorkingHours, free_starts
from tirasvakti.domain.time import SHOP_TZ, TimeRange, local_day

DAY = date(2026, 12, 14)
NOW = datetime(2026, 12, 14, 8, 0, tzinfo=SHOP_TZ)
NINE_TO_TEN = WorkingHours(opens_at=time(9, 0), closes_at=time(10, 0))
NINE_TO_ELEVEN = WorkingHours(opens_at=time(9, 0), closes_at=time(11, 0))


def at(hour: int, minute: int = 0, day: date = DAY) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=SHOP_TZ)


def busy(start: datetime, end: datetime) -> TimeRange:
    return TimeRange(start=start, end=end)


def local_times(starts: list[datetime], tz: ZoneInfo = SHOP_TZ) -> list[time]:
    return [s.astimezone(tz).time() for s in starts]


def minutes(n: int) -> timedelta:
    return timedelta(minutes=n)


def test_starts_follow_15_minute_grid() -> None:
    starts = free_starts(DAY, minutes(30), NINE_TO_TEN, [], shop_closed=False, now=NOW)
    assert local_times(starts) == [time(9, 0), time(9, 15), time(9, 30)]


def test_start_ending_at_closing_is_offered() -> None:
    starts = free_starts(DAY, minutes(60), NINE_TO_TEN, [], shop_closed=False, now=NOW)
    assert local_times(starts) == [time(9, 0)]


def test_busy_range_hides_overlapping_starts() -> None:
    taken = [busy(at(9, 15), at(9, 45))]
    starts = local_times(
        free_starts(DAY, minutes(30), NINE_TO_ELEVEN, taken, shop_closed=False, now=NOW)
    )
    assert time(9, 0) not in starts
    assert time(9, 15) not in starts
    assert time(9, 30) not in starts
    assert time(9, 45) in starts


def test_back_to_back_is_allowed() -> None:
    taken = [busy(at(9, 0), at(9, 30))]
    starts = free_starts(DAY, minutes(30), NINE_TO_ELEVEN, taken, shop_closed=False, now=NOW)
    assert time(9, 30) in local_times(starts)


def test_closed_shop_or_day_off_gives_nothing() -> None:
    assert free_starts(DAY, minutes(30), NINE_TO_TEN, [], shop_closed=True, now=NOW) == []
    assert free_starts(DAY, minutes(30), None, [], shop_closed=False, now=NOW) == []


def test_service_longer_than_day_gives_nothing() -> None:
    assert free_starts(DAY, minutes(90), NINE_TO_TEN, [], shop_closed=False, now=NOW) == []


def test_min_lead_hides_near_starts() -> None:
    hours = WorkingHours(opens_at=time(9, 0), closes_at=time(12, 0))
    starts = free_starts(DAY, minutes(15), hours, [], shop_closed=False, now=at(9, 20))
    assert local_times(starts)[0] == time(10, 0)


def test_after_last_start_today_gives_nothing() -> None:
    hours = WorkingHours(opens_at=time(9, 0), closes_at=time(20, 0))
    assert free_starts(DAY, minutes(15), hours, [], shop_closed=False, now=at(19, 50)) == []


def test_horizon_is_14_days() -> None:
    def starts_on(day: date) -> list[datetime]:
        return free_starts(day, minutes(30), NINE_TO_TEN, [], shop_closed=False, now=NOW)

    assert starts_on(DAY + timedelta(days=13)) != []
    assert starts_on(DAY + timedelta(days=14)) == []
    assert starts_on(DAY - timedelta(days=1)) == []


def test_results_are_utc() -> None:
    starts = free_starts(DAY, minutes(30), NINE_TO_TEN, [], shop_closed=False, now=NOW)
    assert all(s.utcoffset() == timedelta(0) for s in starts)
    assert starts[0] == datetime(2026, 12, 14, 6, 0, tzinfo=UTC)


def test_naive_now_is_rejected() -> None:
    with pytest.raises(ValueError):
        free_starts(
            DAY, minutes(30), NINE_TO_TEN, [], shop_closed=False, now=datetime(2026, 12, 14)
        )


def test_skips_wall_times_missing_on_dst_day() -> None:
    berlin = ZoneInfo("Europe/Berlin")
    day = date(2026, 3, 29)
    hours = WorkingHours(opens_at=time(1, 0), closes_at=time(4, 0))
    now = datetime(2026, 3, 28, 12, 0, tzinfo=berlin)
    starts = free_starts(day, minutes(15), hours, [], shop_closed=False, now=now, tz=berlin)
    assert local_times(starts, berlin) == [
        time(1, 0),
        time(1, 15),
        time(1, 30),
        time(1, 45),
        time(3, 0),
        time(3, 15),
        time(3, 30),
        time(3, 45),
    ]


def test_time_range_rejects_empty_or_naive() -> None:
    with pytest.raises(ValueError):
        TimeRange(start=at(9, 0), end=at(9, 0))
    with pytest.raises(ValueError):
        TimeRange(start=datetime(2026, 12, 14, 9, 0), end=at(10, 0))


def test_local_day_uses_shop_time_zone() -> None:
    assert local_day(datetime(2026, 12, 14, 22, 30, tzinfo=UTC)) == date(2026, 12, 15)
