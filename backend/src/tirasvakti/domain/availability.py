from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from tirasvakti.domain.time import SHOP_TZ, TimeRange, require_aware

SLOT_STEP = timedelta(minutes=15)
HORIZON_DAYS = 14
MIN_LEAD = timedelta(minutes=30)


@dataclass(frozen=True)
class WorkingHours:
    opens_at: time
    closes_at: time


def free_starts(
    day: date,
    duration: timedelta,
    hours: WorkingHours | None,
    busy: Sequence[TimeRange],
    shop_closed: bool,
    now: datetime,
    tz: ZoneInfo = SHOP_TZ,
) -> list[datetime]:
    """Start times (UTC) when a booking of `duration` fits for one barber on `day`."""
    require_aware(now, "now")
    today = now.astimezone(tz).date()
    if shop_closed or hours is None or not today <= day < today + timedelta(days=HORIZON_DAYS):
        return []

    closes = datetime.combine(day, hours.closes_at, tzinfo=tz)
    earliest = now.astimezone(UTC) + MIN_LEAD
    starts: list[datetime] = []
    # Step in wall-clock time so the grid stays on :00/:15/:30/:45 local.
    wall = datetime.combine(day, hours.opens_at)
    while (local := wall.replace(tzinfo=tz)) < closes:
        start = local.astimezone(UTC)
        # A wall time skipped by a DST jump does not survive the round trip.
        if start.astimezone(tz).replace(tzinfo=None) == wall:
            slot = TimeRange(start=start, end=start + duration)
            if slot.end <= closes and start >= earliest and not any(slot.overlaps(b) for b in busy):
                starts.append(start)
        wall += SLOT_STEP
    return starts
