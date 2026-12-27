from datetime import date, datetime, time, timedelta, timezone
from typing import Optional, Tuple, Dict, Any, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_STORE_TIMEZONE = "Asia/Kolkata"
DEFAULT_DATE_ONLY_EXPIRY_TIME = "23:59:59"

# Fallback fixed offsets if OS lacks IANA tzdata package
_FALLBACK_OFFSETS = {
    "UTC": timezone.utc,
    "Asia/Kolkata": timezone(timedelta(hours=5, minutes=30)),
    "America/New_York": timezone(timedelta(hours=-5)),
    "Europe/London": timezone.utc,
}


def get_zoneinfo(tz_name: Optional[str] = None) -> timezone:
    """Returns a tzinfo object for the given IANA timezone name with safe fallback."""
    name = tz_name or DEFAULT_STORE_TIMEZONE
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, Exception):
        return _FALLBACK_OFFSETS.get(name, timezone.utc)


def get_current_utc() -> datetime:
    """Returns current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def get_current_date(tz_name: Optional[str] = None) -> date:
    """Returns today's date in the store timezone."""
    tz = get_zoneinfo(tz_name)
    return datetime.now(tz).date()


def parse_date_value(val: Union[date, datetime, str]) -> date:
    """Safely parses date, datetime, or ISO string into a date object."""
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    if isinstance(val, str):
        cleaned = val.strip()
        if "T" in cleaned:
            return datetime.fromisoformat(cleaned.replace("Z", "+00:00")).date()
        return date.fromisoformat(cleaned[:10])
    raise ValueError(f"Unsupported date value: {val!r}")


def parse_datetime_utc(val: Union[datetime, str]) -> datetime:
    """Safely parses datetime or ISO string into a timezone-aware UTC datetime."""
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc)
    if isinstance(val, str):
        cleaned = val.strip().replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    raise ValueError(f"Unsupported datetime value: {val!r}")


def resolve_expiry_timestamp(
    expiry_date: Union[date, datetime, str],
    expiry_time: Optional[str] = None,
    expiry_timestamp: Optional[Union[datetime, str]] = None,
    store_timezone: str = DEFAULT_STORE_TIMEZONE,
    default_date_only_time: str = DEFAULT_DATE_ONLY_EXPIRY_TIME,
) -> Tuple[datetime, str, date, Optional[str]]:
    """
    Resolves canonical timezone-aware UTC expiry timestamp and precision mode.

    Convention when only a date is supplied:
    - Combines expiry_date with `default_date_only_time` (default 23:59:59) in `store_timezone`
      and marks `expiry_precision = "DATE_ONLY"` so UI/audit views warn that manufacturer
      time-of-day precision was not explicitly supplied.
    - When `expiry_timestamp` or `expiry_time` is supplied, marks `expiry_precision = "EXACT_TIMESTAMP"`.
    """
    tz = get_zoneinfo(store_timezone)
    exp_date_obj = parse_date_value(expiry_date)

    if expiry_timestamp is not None:
        utc_ts = parse_datetime_utc(expiry_timestamp)
        local_ts = utc_ts.astimezone(tz)
        return utc_ts, "EXACT_TIMESTAMP", local_ts.date(), local_ts.strftime("%H:%M:%S")

    if expiry_time:
        parts = [int(p) for p in expiry_time.strip().split(":")]
        hh = parts[0] if len(parts) > 0 else 23
        mm = parts[1] if len(parts) > 1 else 59
        ss = parts[2] if len(parts) > 2 else 0
        local_dt = datetime.combine(exp_date_obj, time(hh, mm, ss), tzinfo=tz)
        return local_dt.astimezone(timezone.utc), "EXACT_TIMESTAMP", exp_date_obj, f"{hh:02d}:{mm:02d}:{ss:02d}"

    # Date-only convention
    parts = [int(p) for p in default_date_only_time.strip().split(":")]
    hh = parts[0] if len(parts) > 0 else 23
    mm = parts[1] if len(parts) > 1 else 59
    ss = parts[2] if len(parts) > 2 else 59
    local_dt = datetime.combine(exp_date_obj, time(hh, mm, ss), tzinfo=tz)
    return local_dt.astimezone(timezone.utc), "DATE_ONLY", exp_date_obj, None


def calculate_days_until_expiry(
    expiry_date: Union[date, datetime, str],
    current_date: Optional[Union[date, datetime, str]] = None,
) -> int:
    """
    Computes integer calendar days remaining until expiry (preserved for compatibility).
    Accepts date, datetime, or ISO string.
    """
    exp_d = parse_date_value(expiry_date)
    curr_d = parse_date_value(current_date) if current_date is not None else get_current_date()
    return (exp_d - curr_d).days


def get_expiry_urgency_band(days_until_expiry: int) -> str:
    """
    Legacy display urgency bands (preserved for backward compatibility):
    - 'EXPIRED': days < 0
    - 'CRITICAL': 0 <= days <= 2
    - 'WARNING': 3 <= days <= 5
    - 'NORMAL': days > 5
    """
    if days_until_expiry < 0:
        return "EXPIRED"
    elif days_until_expiry <= 2:
        return "CRITICAL"
    elif days_until_expiry <= 5:
        return "WARNING"
    else:
        return "NORMAL"


def format_remaining_shelf_life(remaining_seconds: float) -> str:
    """
    Formats Remaining Shelf Life = Expiry Timestamp - Current Timestamp.
    Never displays '1 day remaining' when < 24 hours remain; never rounds up.
    """
    if remaining_seconds <= 0:
        elapsed = abs(remaining_seconds)
        if elapsed < 60:
            return "Expired just now"
        if elapsed < 3600:
            mins = int(elapsed // 60)
            return f"Expired {mins} minute{'s' if mins != 1 else ''} ago"
        if elapsed < 86400:
            hrs = int(elapsed // 3600)
            mins = int((elapsed % 3600) // 60)
            if mins > 0:
                return f"Expired {hrs} hour{'s' if hrs != 1 else ''} {mins} minute{'s' if mins != 1 else ''} ago"
            return f"Expired {hrs} hour{'s' if hrs != 1 else ''} ago"
        days = int(elapsed // 86400)
        hrs = int((elapsed % 86400) // 3600)
        if hrs > 0:
            return f"Expired {days} day{'s' if days != 1 else ''} {hrs} hour{'s' if hrs != 1 else ''} ago"
        return f"Expired {days} day{'s' if days != 1 else ''} ago"

    if remaining_seconds < 86400:
        hrs = int(remaining_seconds // 3600)
        mins = int((remaining_seconds % 3600) // 60)
        if hrs == 0:
            if mins == 0:
                return "Less than 1 minute remaining"
            return f"{mins} minute{'s' if mins != 1 else ''} remaining"
        if mins == 0:
            return f"{hrs} hour{'s' if hrs != 1 else ''} remaining"
        return f"{hrs} hour{'s' if hrs != 1 else ''} {mins} minute{'s' if mins != 1 else ''} remaining"

    days = int(remaining_seconds // 86400)
    hrs = int((remaining_seconds % 86400) // 3600)
    if hrs == 0:
        return f"{days} day{'s' if days != 1 else ''} remaining"
    return f"{days} day{'s' if days != 1 else ''} {hrs} hour{'s' if hrs != 1 else ''} remaining"


def compute_remaining_shelf_life(
    expiry_ts: Union[datetime, str],
    now_ts: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Computes exact remaining shelf life metrics from timezone-aware timestamps."""
    exp_utc = parse_datetime_utc(expiry_ts)
    now_utc = parse_datetime_utc(now_ts) if now_ts is not None else get_current_utc()
    delta_sec = (exp_utc - now_utc).total_seconds()
    remaining_hours = delta_sec / 3600.0
    return {
        "expiry_timestamp": exp_utc,
        "current_timestamp": now_utc,
        "remaining_seconds": round(delta_sec, 2),
        "remaining_hours": round(remaining_hours, 2),
        "human_readable": format_remaining_shelf_life(delta_sec),
        "is_expired": delta_sec <= 0,
    }
