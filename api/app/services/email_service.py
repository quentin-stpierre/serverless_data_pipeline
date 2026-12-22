"""Resend transactional email service for low-price flight alerts."""

from __future__ import annotations

from html import escape
import logging

import httpx

from app.schemas import AlertEmailPayload

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"


def _human_alert_reason(reason: str) -> str:
    mapping = {
        "NEW_HISTORICAL_LOW_AND_BELOW_TARGET": "New All-Time Low & Below Target Price",
        "NEW_HISTORICAL_LOW": "New All-Time Historical Low",
        "BELOW_TARGET_PRICE": "Below Target Price Threshold",
    }
    return mapping.get(reason, reason)


def render_alert_email(payload: AlertEmailPayload, app_base_url: str) -> tuple[str, str, str]:
    """Return (subject, html_body, text_body) for a low-price alert email."""
    reason_label = _human_alert_reason(payload.alert_reason)
    detail_url = f"{app_base_url.rstrip('/')}/trackings/{payload.search_name}"
    subject = (
        f"Flight Deal Alert: {payload.origin} → {payload.destination} "
        f"at {payload.current_price} {payload.currency} ({payload.search_name})"
    )

    return_row = ""
    return_text = ""
    if payload.trip_type == "round-trip" and payload.return_date and payload.return_date != "N/A":
        ret_time = escape(payload.return_departure_time or "N/A")
        ret_dur = escape(payload.return_duration_mins or "N/A")
        return_row = (
            f"<tr><td style='padding:8px 0;color:#64748b;'>Return Leg</td>"
            f"<td style='padding:8px 0;font-weight:600;text-align:right;'>"
            f"{escape(payload.return_date)} · {ret_time} ({ret_dur} min)</td></tr>"
        )
        return_text = f"Return Leg: {payload.return_date} ({payload.return_departure_time or 'N/A'}, {payload.return_duration_mins or 'N/A'} min)\n"

    html_body = f"""<!doctype html>
<html>
  <body style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;background:#f8fafc;margin:0;padding:24px;color:#0f172a;">
    <div style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:12px;border:1px solid #e2e8f0;overflow:hidden;">
      <div style="background:#0f172a;color:#ffffff;padding:20px 24px;">
        <div style="font-size:12px;text-transform:uppercase;letter-spacing:0.08em;color:#38bdf8;font-weight:600;">{escape(reason_label)}</div>
        <h1 style="margin:6px 0 0;font-size:22px;">{escape(payload.origin)} &rarr; {escape(payload.destination)}</h1>
        <div style="margin-top:4px;font-size:14px;color:#cbd5e1;">Tracking: <strong>{escape(payload.search_name)}</strong> ({escape(payload.trip_type)})</div>
      </div>
      <div style="padding:24px;">
        <div style="background:#ecfdf5;border:1px solid #a7f3d0;border-radius:10px;padding:16px;text-align:center;margin-bottom:20px;">
          <div style="font-size:12px;color:#047857;text-transform:uppercase;font-weight:600;">Current Lowest Price</div>
          <div style="font-size:32px;font-weight:800;color:#065f46;margin-top:4px;">{escape(payload.current_price)} {escape(payload.currency)}</div>
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:14px;">
          <tr><td style="padding:8px 0;color:#64748b;">Previous Historical Low</td><td style="padding:8px 0;font-weight:600;text-align:right;">{escape(payload.previous_min_price or 'N/A')} {escape(payload.currency)}</td></tr>
          <tr><td style="padding:8px 0;color:#64748b;">Target Price</td><td style="padding:8px 0;font-weight:600;text-align:right;">{escape(payload.target_price or 'N/A')} {escape(payload.currency)}</td></tr>
          <tr><td style="padding:8px 0;color:#64748b;">Outbound Leg</td><td style="padding:8px 0;font-weight:600;text-align:right;">{escape(payload.outbound_date)} &middot; {escape(payload.departure_time or 'N/A')} ({escape(payload.outbound_duration_mins or 'N/A')} min)</td></tr>
          {return_row}
          <tr><td style="padding:8px 0;color:#64748b;">Airlines</td><td style="padding:8px 0;font-weight:600;text-align:right;">{escape(payload.airlines or 'N/A')}</td></tr>
        </table>
        <div style="margin-top:24px;text-align:center;">
          <a href="{escape(detail_url)}" style="display:inline-block;background:#2563eb;color:#ffffff;text-decoration:none;padding:12px 24px;border-radius:8px;font-weight:600;font-size:14px;">View Price History &amp; Itineraries</a>
        </div>
      </div>
    </div>
  </body>
</html>"""

    text_body = (
        f"{reason_label}\n"
        f"Tracking: {payload.search_name} ({payload.origin} -> {payload.destination}, {payload.trip_type})\n"
        f"Current Lowest Price: {payload.current_price} {payload.currency}\n"
        f"Previous Historical Low: {payload.previous_min_price or 'N/A'} {payload.currency}\n"
        f"Target Price: {payload.target_price or 'N/A'} {payload.currency}\n"
        f"Outbound Leg: {payload.outbound_date} ({payload.departure_time or 'N/A'}, {payload.outbound_duration_mins or 'N/A'} min)\n"
        f"{return_text}"
        f"Airlines: {payload.airlines or 'N/A'}\n\n"
        f"View details: {detail_url}\n"
    )
    return subject, html_body, text_body


class ResendEmailService:
    """Sends transactional low-price alert emails via Resend REST API."""

    def __init__(self, api_key: str, from_email: str, app_base_url: str):
        self._api_key = api_key
        self._from_email = from_email
        self._app_base_url = app_base_url

    async def send_price_alert(self, payload: AlertEmailPayload) -> dict:
        if not self._api_key:
            raise RuntimeError("RESEND_API_KEY is not configured")

        subject, html_body, text_body = render_alert_email(payload, self._app_base_url)
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                RESEND_API_URL,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "from": self._from_email,
                    "to": [str(payload.alert_email)],
                    "subject": subject,
                    "html": html_body,
                    "text": text_body,
                },
            )
            response.raise_for_status()
            data = response.json()
            logger.info(
                "Sent Resend low-price alert for %s to %s (id=%s)",
                payload.search_name,
                payload.alert_email,
                data.get("id"),
            )
            return data
