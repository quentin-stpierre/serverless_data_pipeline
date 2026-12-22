"""Schedule evaluation tests for the Firestore dispatcher."""

from __future__ import annotations

from datetime import datetime, timezone

from app.schemas import TrackingDocument
from app.services.dispatcher import is_tracking_due


def _make_tracking(**overrides) -> TrackingDocument:
    now = datetime(2027, 1, 1, 7, 0, tzinfo=timezone.utc)
    base = {
        "search_name": "canada",
        "owner_email": "quentin.st-pierre@devoteam.com",
        "status": "active",
        "origin": "BRU",
        "destination": "YUL",
        "start_date": "2027-09-03",
        "trip_type": "round-trip",
        "trip_length": 24,
        "flexibility_window": 2,
        "schedule_preset": "daily",
        "created_at": now,
        "updated_at": now,
        "last_triggered_at": None,
    }
    base.update(overrides)
    return TrackingDocument(**base)


def test_paused_tracking_never_due():
    t = _make_tracking(status="paused")
    assert not is_tracking_due(t, now_utc=datetime(2027, 1, 2, 8, 0, tzinfo=timezone.utc))


def test_daily_tracking_waits_for_0800_brussels():
    t = _make_tracking(schedule_preset="daily", last_triggered_at=None)
    # 06:30 UTC in Jan = 07:30 Europe/Brussels -> not yet due
    assert not is_tracking_due(t, now_utc=datetime(2027, 1, 2, 6, 30, tzinfo=timezone.utc))
    # 07:05 UTC in Jan = 08:05 Europe/Brussels -> due
    assert is_tracking_due(t, now_utc=datetime(2027, 1, 2, 7, 5, tzinfo=timezone.utc))


def test_daily_tracking_runs_once_per_day():
    t = _make_tracking(
        schedule_preset="daily",
        last_triggered_at=datetime(2027, 1, 2, 7, 5, tzinfo=timezone.utc),
    )
    # Same day at 14:00 UTC -> not due
    assert not is_tracking_due(t, now_utc=datetime(2027, 1, 2, 14, 0, tzinfo=timezone.utc))
    # Next day at 07:05 UTC (08:05 Brussels) -> due
    assert is_tracking_due(t, now_utc=datetime(2027, 1, 3, 7, 5, tzinfo=timezone.utc))


def test_every_2_days_and_weekly_presets():
    t2 = _make_tracking(
        schedule_preset="every_2_days",
        last_triggered_at=datetime(2027, 1, 1, 7, 5, tzinfo=timezone.utc),
    )
    assert not is_tracking_due(t2, now_utc=datetime(2027, 1, 2, 7, 5, tzinfo=timezone.utc))
    assert is_tracking_due(t2, now_utc=datetime(2027, 1, 3, 7, 5, tzinfo=timezone.utc))

    tw = _make_tracking(
        schedule_preset="weekly",
        last_triggered_at=datetime(2027, 1, 1, 7, 5, tzinfo=timezone.utc),
    )
    assert not is_tracking_due(tw, now_utc=datetime(2027, 1, 7, 7, 5, tzinfo=timezone.utc))
    assert is_tracking_due(tw, now_utc=datetime(2027, 1, 8, 7, 5, tzinfo=timezone.utc))


def test_custom_cron_schedule():
    t = _make_tracking(
        schedule_preset="custom",
        custom_cron="0 12 * * *",
        last_triggered_at=datetime(2027, 1, 1, 11, 5, tzinfo=timezone.utc),  # 12:05 Brussels
    )
    assert not is_tracking_due(t, now_utc=datetime(2027, 1, 2, 10, 30, tzinfo=timezone.utc))
    assert is_tracking_due(t, now_utc=datetime(2027, 1, 2, 11, 5, tzinfo=timezone.utc))
