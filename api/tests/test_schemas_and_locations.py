"""Validation parity and location autocomplete tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas import TrackingCreate
from app.services.locations import search_locations, validate_location_code


def _valid_payload(**overrides):
    base = {
        "search_name": "canada",
        "origin": "BRU",
        "destination": "YUL",
        "start_date": "2027-09-03",
        "trip_type": "round-trip",
        "trip_length": 24,
        "flexibility_window": 2,
        "target_price": 550,
        "alert_email": "quentin.st-pierre@devoteam.com",
        "currency": "EUR",
        "seat": "economy",
        "adults": 1,
        "max_stops": 0,
        "schedule_preset": "daily",
    }
    base.update(overrides)
    return base


def test_valid_round_trip_tracking():
    model = TrackingCreate(**_valid_payload())
    assert model.origin == "BRU"
    assert model.destination == "YUL"
    assert model.trip_length == 24
    assert model.custom_cron is None


def test_valid_one_way_clears_trip_length():
    model = TrackingCreate(**_valid_payload(trip_type="one-way", trip_length=None))
    assert model.trip_type == "one-way"
    assert model.trip_length is None


def test_round_trip_requires_trip_length():
    with pytest.raises(ValidationError, match="trip_length is required"):
        TrackingCreate(**_valid_payload(trip_type="round-trip", trip_length=None))


def test_origin_and_destination_must_differ():
    with pytest.raises(ValidationError, match="origin and destination must be different"):
        TrackingCreate(**_valid_payload(origin="BRU", destination="bru"))


def test_rejects_full_country_name():
    with pytest.raises(ValidationError):
        TrackingCreate(**_valid_payload(origin="Poland"))


def test_accepts_iso2_country_code_and_metro_code():
    model = TrackingCreate(**_valid_payload(origin="pl", destination="nyc"))
    assert model.origin == "PL"
    assert model.destination == "NYC"


def test_custom_cron_validation():
    valid = TrackingCreate(
        **_valid_payload(schedule_preset="custom", custom_cron="0 8 */2 * *")
    )
    assert valid.custom_cron == "0 8 */2 * *"

    with pytest.raises(ValidationError, match="valid 5-field cron"):
        TrackingCreate(**_valid_payload(schedule_preset="custom", custom_cron="not a cron"))


def test_invalid_search_name_and_bounds():
    with pytest.raises(ValidationError):
        TrackingCreate(**_valid_payload(search_name="bad name with spaces"))
    with pytest.raises(ValidationError):
        TrackingCreate(**_valid_payload(flexibility_window=8))
    with pytest.raises(ValidationError):
        TrackingCreate(**_valid_payload(max_stops=3))
    with pytest.raises(ValidationError):
        TrackingCreate(**_valid_payload(adults=0))


def test_location_search_finds_airport_metro_and_country():
    bru_results = search_locations("Brussels")
    assert any(r["code"] == "BRU" and r["location_type"] == "AIRPORT" for r in bru_results)

    nyc_results = search_locations("NYC")
    assert nyc_results[0]["code"] == "NYC"
    assert nyc_results[0]["location_type"] == "METRO"

    pl_results = search_locations("Poland")
    assert any(r["code"] == "PL" and r["location_type"] == "COUNTRY" for r in pl_results)
    assert validate_location_code("pl") == "PL"
