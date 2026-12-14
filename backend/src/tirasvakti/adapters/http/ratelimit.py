import threading
from collections import defaultdict, deque
from collections.abc import Callable
from datetime import datetime, timedelta


class RateLimiter:
    """Sliding window per key, kept in this process.

    shortcut: memory only and one process; move to Redis if the API ever runs more than one worker.
    """

    def __init__(self, limit: int, window: timedelta, clock: Callable[[], datetime]) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._hits: defaultdict[str, deque[datetime]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str) -> bool:
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and hits[0] <= now - self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return False
            hits.append(now)
            if len(self._hits) > 10_000:
                self._forget_idle(now - self._window)
            return True

    def _forget_idle(self, cutoff: datetime) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= cutoff]:
            del self._hits[key]
