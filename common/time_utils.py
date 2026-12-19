"""IST (Asia/Kolkata, UTC+05:30) time utilities — single source of truth for dates & timestamps."""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    # India does not observe DST; fixed offset fallback keeps Windows without tzdata working.
    IST = timezone(timedelta(hours=5, minutes=30), name="IST")


def now_ist_dt() -> datetime:
    return datetime.now(IST)


def now_ist() -> str:
    return now_ist_dt().isoformat(timespec="seconds")


def today_ist() -> date:
    return now_ist_dt().date()


def days_until(deadline_iso: str | None) -> int | None:
    """Days remaining from today (IST) until a YYYY-MM-DD deadline."""
    if not deadline_iso:
        return None
    try:
        return (date.fromisoformat(str(deadline_iso)[:10]) - today_ist()).days
    except ValueError:
        return None


def to_ist_iso(value: str | None) -> str | None:
    """Convert an ISO timestamp (including UTC '+00:00', 'Z', or SQLite 'YYYY-MM-DD HH:MM:SS') to IST '+05:30'."""
    if not value:
        return value
    s = str(value).strip()
    if s.endswith("+05:30"):
        return s
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        if " " in s and "T" not in s:
            s = s.replace(" ", "T", 1)
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            # SQLite CURRENT_TIMESTAMP is UTC
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(IST).isoformat(timespec="seconds")
    except ValueError:
        return value
