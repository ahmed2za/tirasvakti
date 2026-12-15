from datetime import UTC, datetime, timedelta

from tirasvakti.adapters.http.ratelimit import RateLimiter


def test_undo_gives_back_the_last_hit() -> None:
    now = datetime(2026, 12, 14, tzinfo=UTC)
    limiter = RateLimiter(limit=1, window=timedelta(hours=1), clock=lambda: now)
    assert limiter.hit("a")
    limiter.undo("a")
    assert limiter.hit("a")
    assert not limiter.hit("a")
    limiter.undo("unknown")
