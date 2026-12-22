"""CRUD, analytics detail, and on-demand execution routes for flight trackings."""

from __future__ import annotations

from datetime import date
import logging
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user
from app.dependencies import (
    get_bigquery_repo,
    get_firestore_repo,
    get_workflows_client,
)
from app.schemas import (
    DashboardMetrics,
    ExecutionTriggerResponse,
    ItineraryRecord,
    TrackingCardResponse,
    TrackingCreate,
    TrackingDetailResponse,
    TrackingDocument,
    TrackingUpdate,
    UserInfo,
)
from app.services.bigquery_repo import BigQueryFlightRepository
from app.services.firestore_repo import (
    FirestoreTrackingRepository,
    TrackingAlreadyExistsError,
    TrackingNotFoundError,
    TrackingValidationError,
)
from app.services.workflows_client import WorkflowsClient

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/trackings", tags=["trackings"])


def _assert_can_access(tracking: TrackingDocument | None, user: UserInfo) -> TrackingDocument:
    if tracking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tracking not found")
    if not user.is_admin and tracking.owner_email.lower() != user.email.lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this tracking",
        )
    return tracking


def _compute_days_to_departure(start_date_str: str) -> int | None:
    try:
        return (date.fromisoformat(start_date_str) - date.today()).days
    except ValueError:
        return None


@router.get("", response_model=list[TrackingCardResponse])
def list_trackings(
    status_filter: Literal["active", "paused", "all"] = Query(default="all", alias="status"),
    owner: str | None = Query(default=None),
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
    bq_repo: BigQueryFlightRepository = Depends(get_bigquery_repo),
) -> list[TrackingCardResponse]:
    effective_owner = owner.strip().lower() if (user.is_admin and owner) else (
        None if user.is_admin else user.email
    )
    trackings = fs_repo.list_trackings(owner_email=effective_owner, status=status_filter)
    search_names = [t.search_name for t in trackings]

    metrics_map: dict[str, DashboardMetrics] = {}
    if search_names:
        try:
            metrics_map = bq_repo.get_dashboard_metrics(search_names)
        except Exception as exc:
            logger.warning("Failed to fetch BigQuery dashboard metrics: %s", exc)

    return [
        TrackingCardResponse(
            **t.model_dump(),
            metrics=metrics_map.get(t.search_name, DashboardMetrics()),
        )
        for t in trackings
    ]


@router.post("", response_model=TrackingCardResponse, status_code=status.HTTP_201_CREATED)
def create_tracking(
    payload: TrackingCreate,
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
) -> TrackingCardResponse:
    try:
        created = fs_repo.create_tracking(payload, owner_email=user.email)
    except TrackingAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return TrackingCardResponse(**created.model_dump(), metrics=DashboardMetrics())


@router.get("/{search_name}", response_model=TrackingDetailResponse)
def get_tracking_detail(
    search_name: str,
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
    bq_repo: BigQueryFlightRepository = Depends(get_bigquery_repo),
) -> TrackingDetailResponse:
    tracking = _assert_can_access(fs_repo.get_tracking(search_name), user)

    metrics = DashboardMetrics()
    history = []
    itineraries = []
    itineraries_date = None
    try:
        metrics_map = bq_repo.get_dashboard_metrics([search_name])
        metrics = metrics_map.get(search_name, DashboardMetrics())
        history = bq_repo.get_price_history(search_name)
        itineraries_date, itineraries = bq_repo.get_itineraries(search_name)
    except Exception as exc:
        logger.warning("Failed to fetch BigQuery detail data for %s: %s", search_name, exc)

    return TrackingDetailResponse(
        tracking=tracking,
        metrics=metrics,
        days_to_departure=_compute_days_to_departure(tracking.start_date),
        history=history,
        itineraries=itineraries,
        itineraries_date=itineraries_date,
    )


@router.get("/{search_name}/itineraries", response_model=list[ItineraryRecord])
def get_tracking_itineraries(
    search_name: str,
    scraped_date: str | None = Query(default=None, alias="date"),
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
    bq_repo: BigQueryFlightRepository = Depends(get_bigquery_repo),
) -> list[ItineraryRecord]:
    _assert_can_access(fs_repo.get_tracking(search_name), user)
    _, itineraries = bq_repo.get_itineraries(search_name, scraped_date=scraped_date)
    return itineraries


@router.patch("/{search_name}", response_model=TrackingDocument)
def update_tracking(
    search_name: str,
    payload: TrackingUpdate,
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
) -> TrackingDocument:
    _assert_can_access(fs_repo.get_tracking(search_name), user)
    try:
        return fs_repo.update_tracking(search_name, payload)
    except TrackingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TrackingValidationError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.delete("/{search_name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tracking(
    search_name: str,
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
) -> None:
    _assert_can_access(fs_repo.get_tracking(search_name), user)
    try:
        fs_repo.archive_tracking(search_name)
    except TrackingNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/{search_name}/run", response_model=ExecutionTriggerResponse, status_code=status.HTTP_202_ACCEPTED)
def run_tracking_now(
    search_name: str,
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
    wf_client: WorkflowsClient = Depends(get_workflows_client),
) -> ExecutionTriggerResponse:
    tracking = _assert_can_access(fs_repo.get_tracking(search_name), user)
    result = wf_client.trigger_execution(tracking)
    fs_repo.record_execution(
        search_name,
        execution_name=result.execution_name,
        execution_status=result.state,
    )
    return result
