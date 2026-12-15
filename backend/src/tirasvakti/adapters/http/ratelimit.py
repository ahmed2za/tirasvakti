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

    def full(self, key: str) -> bool:
        """True when `key` is at the limit; does not count as a hit."""
        now = self._clock()
        with self._lock:
            hits = self._hits.get(key)
            return (
                hits is not None and sum(1 for t in hits if t > now - self._window) >= self._limit
            )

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

    def undo(self, key: str) -> None:
        """Give back the latest hit, for attempts that turned out fine."""
        with self._lock:
            hits = self._hits.get(key)
            if hits:
                hits.pop()

    def _forget_idle(self, cutoff: datetime) -> None:
        for key in [k for k, v in self._hits.items() if not v or v[-1] <= cutoff]:
            del self._hits[key]


def client_ip(peer: str | None, forwarded: str | None, trusted_proxies: frozenset[str]) -> str:
    peer = peer or "unknown"
    if peer in trusted_proxies and forwarded:
        # The proxy appends the address it saw; earlier entries are written by the client.
        return forwarded.split(",")[-1].strip()
    return peer
