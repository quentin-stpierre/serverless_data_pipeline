"""Tests for Resend low-price email rendering and API delivery."""

from __future__ import annotations

import httpx
import pytest
import respx

from app.schemas import AlertEmailPayload
from app.services.email_service import RESEND_API_URL, ResendEmailService, render_alert_email


def _sample_alert() -> AlertEmailPayload:
    return AlertEmailPayload(
        search_name="canada",
        alert_email="quentin.st-pierre@devoteam.com",
        alert_reason="NEW_HISTORICAL_LOW_AND_BELOW_TARGET",
        origin="BRU",
        destination="YUL",
        outbound_date="2027-09-03",
        return_date="2027-09-27",
        airlines="Air Canada",
        departure_time="10:30",
        outbound_duration_mins="470",
        return_departure_time="19:15",
        return_duration_mins="440",
        trip_type="round-trip",
        current_price="495",
        currency="EUR",
        previous_min_price="530",
        target_price="550",
    )


def test_render_alert_email_contains_key_details_and_deep_link():
    subject, html, text = render_alert_email(_sample_alert(), "https://tracker.example.com")
    assert "BRU → YUL" in subject
    assert "495 EUR" in subject
    assert "https://tracker.example.com/trackings/canada" in html
    assert "Air Canada" in html
    assert "Return Leg" in html
    assert "https://tracker.example.com/trackings/canada" in text


@pytest.mark.asyncio
async def test_resend_email_service_posts_expected_payload():
    service = ResendEmailService(
        api_key="re_test_123",
        from_email="Tracker <alerts@example.com>",
        app_base_url="https://tracker.example.com",
    )
    with respx.mock:
        route = respx.post(RESEND_API_URL).mock(
            return_value=httpx.Response(200, json={"id": "email_abc"})
        )
        res = await service.send_price_alert(_sample_alert())
        assert res == {"id": "email_abc"}
        assert route.called
        req = route.calls[0].request
        assert req.headers["Authorization"] == "Bearer re_test_123"
