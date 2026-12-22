"""Idempotent migration script to seed the `canada` flight tracking into Firestore.

Note: `madrid_guatemala` and `poland_guatemala` were intentionally purged per user decision;
only `canada` is migrated so its historical BigQuery data remains linked.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from typing import Any

from google.cloud import firestore

DEFAULT_PROJECT_ID = "serverless-data-pipeline-111"
DEFAULT_COLLECTION = "flight_trackings"


def build_seed_documents(now: datetime | None = None) -> dict[str, dict[str, Any]]:
    """Return the canonical Firestore seed documents keyed by search_name."""
    ts = now or datetime.now(timezone.utc)
    return {
        "canada": {
            "search_name": "canada",
            "owner_email": "quentin.st-pierre@devoteam.com",
            "status": "active",
            "origin": "BRU",
            "destination": "YUL",
            "start_date": "2027-09-03",
            "trip_type": "round-trip",
            "trip_length": 24,
            "flexibility_window": 2,
            "target_price": 550.0,
            "alert_email": "quentin.st-pierre@devoteam.com",
            "currency": "EUR",
            "seat": "economy",
            "adults": 1,
            "max_stops": 0,
            "schedule_preset": "daily",
            "custom_cron": None,
            "created_at": ts,
            "updated_at": ts,
            "last_triggered_at": None,
            "last_execution_name": None,
            "last_execution_status": None,
        }
    }


def seed_firestore(
    client: Any,
    *,
    collection_name: str = DEFAULT_COLLECTION,
    execute: bool = False,
    overwrite: bool = False,
) -> dict[str, str]:
    """Seed canonical flight tracking documents into Firestore."""
    docs = build_seed_documents()
    collection = client.collection(collection_name)
    results: dict[str, str] = {}

    for search_name, payload in docs.items():
        doc_ref = collection.document(search_name)
        snap = doc_ref.get()
        if snap.exists and not overwrite:
            results[search_name] = "skipped_existing"
            continue

        if not execute:
            results[search_name] = "would_overwrite" if snap.exists else "would_create"
            continue

        doc_ref.set(payload)
        results[search_name] = "overwritten" if snap.exists else "created"

    return results


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the `canada` flight search configuration into Cloud Firestore."
    )
    parser.add_argument("--project-id", default=DEFAULT_PROJECT_ID)
    parser.add_argument("--collection", default=DEFAULT_COLLECTION)
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Write documents to Firestore (default is dry-run).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing documents if they already exist.",
    )
    args = parser.parse_args()

    client = firestore.Client(project=args.project_id)
    summary = seed_firestore(
        client,
        collection_name=args.collection,
        execute=args.execute,
        overwrite=args.overwrite,
    )
    print(json.dumps({"mode": "execute" if args.execute else "dry-run", "results": summary}, indent=2))


if __name__ == "__main__":
    main()
