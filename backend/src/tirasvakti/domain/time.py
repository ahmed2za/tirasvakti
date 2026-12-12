from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

SHOP_TZ = ZoneInfo("Europe/Istanbul")


def require_aware(value: datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{name} must be timezone-aware")


@dataclass(frozen=True)
class TimeRange:
    """Half-open range [start, end), so back-to-back bookings do not overlap."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        require_aware(self.start, "start")
        require_aware(self.end, "end")
        if self.end <= self.start:
            raise ValueError("end must be after start")

    def overlaps(self, other: TimeRange) -> bool:
        return self.start < other.end and other.start < self.end


def local_day(instant: datetime, tz: ZoneInfo = SHOP_TZ) -> date:
    require_aware(instant, "instant")
    return instant.astimezone(tz).date()
