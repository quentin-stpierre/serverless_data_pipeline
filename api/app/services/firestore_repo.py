"""Firestore repository for flight_trackings CRUD and execution metadata."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from google.cloud import firestore

from app.schemas import TrackingCreate, TrackingDocument, TrackingUpdate


class TrackingAlreadyExistsError(Exception):
    """Raised when attempting to create a tracking with an existing search_name."""


class TrackingNotFoundError(Exception):
    """Raised when a requested tracking does not exist."""


class TrackingValidationError(ValueError):
    """Raised when a merged update violates cross-field validation rules."""


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _doc_to_model(data: dict[str, Any]) -> TrackingDocument:
    return TrackingDocument.model_validate(data)


class FirestoreTrackingRepository:
    """Repository managing flight tracking documents in Cloud Firestore."""

    def __init__(self, client: firestore.Client, collection_name: str = "flight_trackings"):
        self._client = client
        self._collection = client.collection(collection_name)

    def list_trackings(
        self,
        *,
        owner_email: str | None = None,
        status: str = "all",
    ) -> list[TrackingDocument]:
        """List trackings filtered by owner_email and status (excluding archived by default)."""
        query: Any = self._collection
        if owner_email:
            query = query.where("owner_email", "==", owner_email.lower())
        if status in ("active", "paused"):
            query = query.where("status", "==", status)

        docs: list[TrackingDocument] = []
        for snap in query.stream():
            raw = snap.to_dict()
            if not raw:
                continue
            doc = _doc_to_model(raw)
            if status == "all" and doc.status == "archived":
                continue
            docs.append(doc)

        docs.sort(key=lambda d: d.created_at, reverse=True)
        return docs

    def get_tracking(self, search_name: str) -> TrackingDocument | None:
        snap = self._collection.document(search_name).get()
        if not snap.exists:
            return None
        raw = snap.to_dict()
        if not raw:
            return None
        doc = _doc_to_model(raw)
        if doc.status == "archived":
            return None
        return doc

    def create_tracking(self, payload: TrackingCreate, owner_email: str) -> TrackingDocument:
        doc_ref = self._collection.document(payload.search_name)
        existing = doc_ref.get()
        if existing.exists:
            raw_existing = existing.to_dict() or {}
            if raw_existing.get("status") != "archived":
                raise TrackingAlreadyExistsError(
                    f"Tracking '{payload.search_name}' already exists"
                )

        now = _now_utc()
        doc = TrackingDocument(
            search_name=payload.search_name,
            owner_email=owner_email.lower(),
            status="active",
            origin=payload.origin,
            destination=payload.destination,
            start_date=payload.start_date,
            trip_type=payload.trip_type,
            trip_length=payload.trip_length,
            flexibility_window=payload.flexibility_window,
            target_price=payload.target_price,
            alert_email=str(payload.alert_email) if payload.alert_email else owner_email.lower(),
            currency=payload.currency,
            seat=payload.seat,
            adults=payload.adults,
            max_stops=payload.max_stops,
            schedule_preset=payload.schedule_preset,
            custom_cron=payload.custom_cron,
            created_at=now,
            updated_at=now,
        )
        doc_ref.set(doc.model_dump(mode="python"))
        return doc

    def update_tracking(self, search_name: str, payload: TrackingUpdate) -> TrackingDocument:
        doc_ref = self._collection.document(search_name)
        snap = doc_ref.get()
        if not snap.exists:
            raise TrackingNotFoundError(f"Tracking '{search_name}' not found")

        current = _doc_to_model(snap.to_dict())
        if current.status == "archived":
            raise TrackingNotFoundError(f"Tracking '{search_name}' not found")

        updates = payload.model_dump(exclude_unset=True)
        merged_data = current.model_dump(mode="python")
        merged_data.update(updates)

        # Validate merged cross-field invariants
        if merged_data["origin"].upper() == merged_data["destination"].upper():
            raise TrackingValidationError("origin and destination must be different")
        if merged_data["trip_type"] == "round-trip" and merged_data.get("trip_length") is None:
            raise TrackingValidationError("trip_length is required for round-trip searches")
        if merged_data["trip_type"] == "one-way":
            merged_data["trip_length"] = None
        if merged_data["schedule_preset"] == "custom":
            if not merged_data.get("custom_cron"):
                raise TrackingValidationError(
                    "custom_cron is required when schedule_preset is 'custom'"
                )
        else:
            merged_data["custom_cron"] = None

        merged_data["updated_at"] = _now_utc()
        updated = _doc_to_model(merged_data)
        doc_ref.set(updated.model_dump(mode="python"))
        return updated

    def archive_tracking(self, search_name: str) -> None:
        doc_ref = self._collection.document(search_name)
        snap = doc_ref.get()
        if not snap.exists:
            raise TrackingNotFoundError(f"Tracking '{search_name}' not found")
        doc_ref.update({"status": "archived", "updated_at": _now_utc()})

    def record_execution(
        self,
        search_name: str,
        *,
        execution_name: str,
        execution_status: str,
        triggered_at: datetime | None = None,
    ) -> None:
        doc_ref = self._collection.document(search_name)
        now = triggered_at or _now_utc()
        doc_ref.update(
            {
                "last_triggered_at": now,
                "last_execution_name": execution_name,
                "last_execution_status": execution_status,
                "updated_at": _now_utc(),
            }
        )
