"""Schedule evaluation logic for the single Firestore Cloud Scheduler dispatcher."""

from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from croniter import croniter

from app.schemas import TrackingDocument

_PRESET_INTERVAL_DAYS: dict[str, int] = {
    "daily": 1,
    "every_2_days": 2,
    "every_3_days": 3,
    "weekly": 7,
}

DEFAULT_DISPATCH_HOUR = 8


def is_tracking_due(
    tracking: TrackingDocument,
    now_utc: datetime | None = None,
    tz_name: str = "Europe/Brussels",
) -> bool:
    """Return True if an active tracking is due to run at `now_utc` in `tz_name`."""
    if tracking.status != "active":
        return False

    tz = ZoneInfo(tz_name)
    now_utc = now_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)
    now_local = now_utc.astimezone(tz)

    last_triggered = tracking.last_triggered_at
    if last_triggered is not None and last_triggered.tzinfo is None:
        last_triggered = last_triggered.replace(tzinfo=timezone.utc)

    # Custom 5-field cron schedule
    if tracking.schedule_preset == "custom" and tracking.custom_cron:
        if last_triggered is None:
            return True
        last_local = last_triggered.astimezone(tz)
        next_run = croniter(tracking.custom_cron, last_local).get_next(datetime)
        return now_local >= next_run

    # Standard preset schedules run at/after DEFAULT_DISPATCH_HOUR (08:00 Europe/Brussels)
    interval_days = _PRESET_INTERVAL_DAYS.get(tracking.schedule_preset, 1)

    if now_local.hour < DEFAULT_DISPATCH_HOUR:
        return False

    if last_triggered is None:
        return True

    last_local = last_triggered.astimezone(tz)
    days_elapsed = (now_local.date() - last_local.date()).days
    return days_elapsed >= interval_days
