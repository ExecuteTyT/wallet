"""Period helpers (server-side, all UTC under the hood).

The frontend sends ISO timestamps with offsets; this module owns the
contract for what "this month" / "last 6 months" etc. mean.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

PeriodLabel = Literal["day", "week", "month", "year"]


@dataclass(frozen=True, slots=True)
class Period:
    start: datetime
    end: datetime  # exclusive
    label: str  # human-readable, e.g. "2026-05" or "2026-W19"

    def __iter__(self) -> Iterable[datetime]:
        yield self.start
        yield self.end


def _user_tz(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo("Europe/Moscow")


def current_month(tz: str = "Europe/Moscow", *, now: datetime | None = None) -> Period:
    """[start of this month in tz, start of next month) returned as UTC datetimes."""
    z = _user_tz(tz)
    n = now.astimezone(z) if now else datetime.now(z)
    start = n.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return Period(
        start=start.astimezone(UTC),
        end=next_month.astimezone(UTC),
        label=start.strftime("%Y-%m"),
    )


def last_n_months(
    n: int, tz: str = "Europe/Moscow", *, now: datetime | None = None
) -> list[Period]:
    """Return n consecutive month periods ending with the current month."""
    if n <= 0:
        return []
    z = _user_tz(tz)
    cur = (now.astimezone(z) if now else datetime.now(z)).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    months: list[datetime] = []
    for _ in range(n):
        months.append(cur)
        cur = (cur - timedelta(days=1)).replace(day=1)
    months.reverse()
    periods: list[Period] = []
    for m in months:
        nxt = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
        periods.append(
            Period(
                start=m.astimezone(UTC),
                end=nxt.astimezone(UTC),
                label=m.strftime("%Y-%m"),
            )
        )
    return periods


def parse_range(
    start: datetime | None,
    end: datetime | None,
    *,
    fallback: Period,
) -> Period:
    """Build a Period from optional client-supplied ISO datetimes."""
    if start is None and end is None:
        return fallback
    s = (start or fallback.start).astimezone(UTC)
    e = (end or fallback.end).astimezone(UTC)
    return Period(start=s, end=e, label="custom")
