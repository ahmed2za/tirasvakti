from datetime import UTC, datetime, timedelta

from tirasvakti.adapters.http.ratelimit import RateLimiter


def test_window_rolls() -> None:
    now = [datetime(2026, 12, 14, tzinfo=UTC)]
    limiter = RateLimiter(limit=2, window=timedelta(hours=1), clock=lambda: now[0])
    assert limiter.hit("a") and limiter.hit("a")
    assert not limiter.hit("a")
    assert limiter.hit("b")
    now[0] += timedelta(minutes=59)
    assert not limiter.hit("a")
    now[0] += timedelta(minutes=1)
    assert limiter.hit("a")


def test_idle_keys_are_forgotten() -> None:
    now = [datetime(2026, 12, 14, tzinfo=UTC)]
    limiter = RateLimiter(limit=1, window=timedelta(seconds=1), clock=lambda: now[0])
    for n in range(10_001):
        limiter.hit(str(n))
    now[0] += timedelta(seconds=2)
    limiter.hit("0")
    limiter.hit("new")
    assert len(limiter._hits) < 10_001


def test_full_checks_without_counting() -> None:
    now = datetime(2026, 12, 14, tzinfo=UTC)
    limiter = RateLimiter(limit=1, window=timedelta(hours=1), clock=lambda: now)
    assert not limiter.full("a")
    assert not limiter.full("a")
    limiter.hit("a")
    assert limiter.full("a")
