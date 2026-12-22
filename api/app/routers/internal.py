"""Internal OIDC-authenticated routes for Cloud Scheduler dispatcher and Resend alerts."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import require_internal_service_account
from app.config import Settings, get_settings
from app.dependencies import (
    get_email_service,
    get_firestore_repo,
    get_workflows_client,
)
from app.schemas import AlertEmailPayload, DispatchResult
from app.services.dispatcher import is_tracking_due
from app.services.email_service import ResendEmailService
from app.services.firestore_repo import FirestoreTrackingRepository
from app.services.workflows_client import WorkflowsClient

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal", tags=["internal"])

verify_dispatcher_sa = require_internal_service_account(lambda s: s.allowed_dispatcher_sa_set)
verify_alert_sa = require_internal_service_account(lambda s: s.allowed_alert_sa_set)


@router.post("/dispatch", response_model=DispatchResult)
def dispatch_due_trackings(
    caller: str = Depends(verify_dispatcher_sa),
    settings: Settings = Depends(get_settings),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
    wf_client: WorkflowsClient = Depends(get_workflows_client),
) -> DispatchResult:
    logger.info("Dispatcher invoked by %s", caller)
    active_trackings = fs_repo.list_trackings(status="active")

    triggered: list[str] = []
    skipped: list[str] = []
    errors: dict[str, str] = {}

    for tracking in active_trackings:
        if not is_tracking_due(tracking, tz_name=settings.timezone):
            skipped.append(tracking.search_name)
            continue
        try:
            exec_res = wf_client.trigger_execution(tracking)
            fs_repo.record_execution(
                tracking.search_name,
                execution_name=exec_res.execution_name,
                execution_status=exec_res.state,
            )
            triggered.append(tracking.search_name)
        except Exception as exc:
            logger.exception("Failed to dispatch tracking %s", tracking.search_name)
            errors[tracking.search_name] = str(exc)

    return DispatchResult(
        evaluated_count=len(active_trackings),
        triggered_count=len(triggered),
        triggered_searches=triggered,
        skipped_searches=skipped,
        errors=errors,
    )


@router.post("/send-alert")
async def send_price_alert(
    payload: AlertEmailPayload,
    caller: str = Depends(verify_alert_sa),
    email_service: ResendEmailService = Depends(get_email_service),
) -> dict:
    logger.info(
        "Alert email requested by %s for %s -> %s",
        caller,
        payload.search_name,
        payload.alert_email,
    )
    try:
        result = await email_service.send_price_alert(payload)
        return {"status": "sent", "provider_response": result}
    except Exception as exc:
        logger.exception("Failed to send alert email for %s", payload.search_name)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Email delivery failed: {exc}",
        ) from exc
