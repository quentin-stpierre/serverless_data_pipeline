"""Reconcile active flight searches against GCS raw storage and BigQuery marts.

Identifies and deletes data for flight searches that have been removed from
`terraform/terraform.tfvars`.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence

logger = logging.getLogger("reconcile_flight_data")

PROTECTED_SEARCH_NAMES = frozenset({"seed", "default"})
DEFAULT_MARTS_DATASET = "flight_marts"
DEFAULT_FIRESTORE_COLLECTION = "flight_trackings"


class ReconciliationError(Exception):
    """Raised when reconciliation fails or safety guards are triggered."""


@dataclass(frozen=True)
class TfvarsConfig:
    project_id: str
    raw_data_bucket_name: str
    active_searches: frozenset[str]


@dataclass
class OrphanedDataReport:
    orphaned_searches: list[str] = field(default_factory=list)
    gcs_blobs_to_delete: list[str] = field(default_factory=list)
    bq_tables_affected: list[str] = field(default_factory=list)
    bq_row_counts: dict[str, int] = field(default_factory=dict)


def parse_tfvars(tfvars_content: str) -> TfvarsConfig:
    """Parse project_id, raw_data_bucket_name, and flight_searches keys from tfvars."""
    project_match = re.search(r'project_id\s*=\s*"([^"]+)"', tfvars_content)
    bucket_match = re.search(r'raw_data_bucket_name\s*=\s*"([^"]+)"', tfvars_content)

    project_id = project_match.group(1) if project_match else ""
    bucket_name = bucket_match.group(1) if bucket_match else ""

    # Parse flight_searches = { ... }
    # Finds top-level block flight_searches = { ... }
    searches_match = re.search(
        r"flight_searches\s*=\s*\{(?P<body>.*?)\n\}",
        tfvars_content,
        re.DOTALL,
    )

    active_searches: set[str] = set()
    if searches_match:
        body = searches_match.group("body")
        # Matches keys at start of line or after whitespace preceding = {
        for m in re.finditer(r"^\s*([A-Za-z0-9_-]+)\s*=\s*\{", body, re.MULTILINE):
            search_name = m.group(1).strip()
            if search_name:
                active_searches.add(search_name)

    return TfvarsConfig(
        project_id=project_id,
        raw_data_bucket_name=bucket_name,
        active_searches=frozenset(active_searches),
    )


def extract_search_name_from_blob_name(blob_name: str) -> str | None:
    """Extract search_name from a raw GCS blob name.

    Example format: raw/source=google_flights/dt=YYYY-MM-DD/<search_name>_<scrape_id>.jsonl
    or: raw/source=google_flights/dt=2026-01-01/seed.jsonl
    """
    filename = blob_name.rsplit("/", 1)[-1]
    if not filename.endswith(".jsonl"):
        return None

    stem = filename[:-6]  # strip .jsonl
    if stem == "seed":
        return "seed"

    # Search name is before the scrape_id (UUID or timestamp) suffix
    if "_" in stem:
        search_name = stem.rsplit("_", 1)[0]
        return search_name
    return stem


class DataReconciler:
    """Coordinates checking and cleaning orphaned flight data across GCS and BigQuery."""

    def __init__(
        self,
        project_id: str,
        bucket_name: str,
        marts_dataset: str = DEFAULT_MARTS_DATASET,
        storage_client: Any = None,
        bigquery_client: Any = None,
    ) -> None:
        self.project_id = project_id
        self.bucket_name = bucket_name
        self.marts_dataset = marts_dataset
        self._storage_client = storage_client
        self._bigquery_client = bigquery_client

    @property
    def storage_client(self):
        if self._storage_client is None:
            from google.cloud import storage

            self._storage_client = storage.Client(project=self.project_id)
        return self._storage_client

    @property
    def bigquery_client(self):
        if self._bigquery_client is None:
            from google.cloud import bigquery

            self._bigquery_client = bigquery.Client(project=self.project_id)
        return self._bigquery_client

    def find_existing_searches_in_gcs(self) -> dict[str, list[str]]:
        """List GCS blobs and group them by search_name.

        Returns a mapping of search_name -> list of blob names.
        """
        prefix = "raw/source=google_flights/"
        bucket = self.storage_client.bucket(self.bucket_name)
        blobs = bucket.list_blobs(prefix=prefix)

        search_to_blobs: dict[str, list[str]] = {}
        for blob in blobs:
            search_name = extract_search_name_from_blob_name(blob.name)
            if search_name:
                search_to_blobs.setdefault(search_name, []).append(blob.name)

        return search_to_blobs

    def find_existing_searches_in_bigquery(self) -> dict[str, set[str]]:
        """Find distinct search_name values in fact and dimension tables.

        Returns a mapping of table_name -> set of search_names.
        """
        from google.cloud import bigquery

        tables = ["fct_flight_prices", "dim_flight_itinerary"]
        table_to_searches: dict[str, set[str]] = {}

        for table in tables:
            query = f"""
                SELECT DISTINCT search_name
                FROM `{self.project_id}.{self.marts_dataset}.{table}`
                WHERE search_name IS NOT NULL
            """
            try:
                query_job = self.bigquery_client.query(query)
                results = query_job.result()
                table_to_searches[table] = {
                    row["search_name"]
                    for row in results
                    if row["search_name"]
                }
            except Exception as e:
                logger.warning(
                    "Could not query table %s.%s.%s (it might not exist yet): %s",
                    self.project_id,
                    self.marts_dataset,
                    table,
                    e,
                )
                table_to_searches[table] = set()

        return table_to_searches

    def discover_orphaned(
        self,
        active_searches: frozenset[str],
        allow_delete_all: bool = False,
    ) -> OrphanedDataReport:
        """Discover data for searches not in active_searches."""
        gcs_data = self.find_existing_searches_in_gcs()
        bq_data = self.find_existing_searches_in_bigquery()

        all_discovered = set(gcs_data.keys())
        for searches in bq_data.values():
            all_discovered.update(searches)

        # Exclude protected names like seed
        eligible_discovered = all_discovered - PROTECTED_SEARCH_NAMES

        # Safety Check 1: Empty active searches without override
        if not active_searches and not allow_delete_all and eligible_discovered:
            raise ReconciliationError(
                "Active searches list is empty, which would delete ALL historical flight data! "
                "If this is intentional, pass --allow-delete-all."
            )

        # Determine orphans
        orphaned = sorted(eligible_discovered - active_searches)

        # Safety Check 2: All existing flights are orphaned without override
        if (
            eligible_discovered
            and len(orphaned) == len(eligible_discovered)
            and not allow_delete_all
        ):
            raise ReconciliationError(
                f"All {len(eligible_discovered)} existing flight searches ({', '.join(orphaned)}) "
                "are missing from active configuration! "
                "To prevent catastrophic accidental deletion, pass --allow-delete-all."
            )

        report = OrphanedDataReport(orphaned_searches=orphaned)

        for orphan in orphaned:
            if orphan in gcs_data:
                report.gcs_blobs_to_delete.extend(gcs_data[orphan])

        for table, searches in bq_data.items():
            if any(orphan in searches for orphan in orphaned):
                report.bq_tables_affected.append(f"{self.marts_dataset}.{table}")

        return report

    def delete_gcs_blobs(self, blob_names: Sequence[str]) -> int:
        """Delete specified blobs from GCS bucket. Returns deleted count."""
        if not blob_names:
            return 0

        bucket = self.storage_client.bucket(self.bucket_name)
        deleted = 0
        # Delete in chunks of 500
        chunk_size = 500
        for i in range(0, len(blob_names), chunk_size):
            chunk = blob_names[i : i + chunk_size]
            bucket.delete_blobs(chunk)
            deleted += len(chunk)
            logger.info("Deleted %d/%d GCS blobs...", deleted, len(blob_names))

        return deleted

    def delete_bigquery_records(
        self,
        orphaned_searches: Sequence[str],
    ) -> dict[str, int]:
        """Delete rows matching orphaned_searches from marts tables.

        Returns mapping of table -> affected row count.
        """
        if not orphaned_searches:
            return {}

        from google.cloud import bigquery

        affected: dict[str, int] = {}
        tables = ["fct_flight_prices", "dim_flight_itinerary"]

        for table in tables:
            full_table = f"{self.project_id}.{self.marts_dataset}.{table}"
            query = f"""
                DELETE FROM `{full_table}`
                WHERE search_name IN UNNEST(@orphaned)
            """
            job_config = bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ArrayQueryParameter("orphaned", "STRING", list(orphaned_searches))
                ]
            )
            try:
                query_job = self.bigquery_client.query(query, job_config=job_config)
                query_job.result()
                rows = query_job.num_dml_affected_rows or 0
                affected[table] = rows
                logger.info(
                    "Deleted %d rows from %s for searches: %s",
                    rows,
                    full_table,
                    orphaned_searches,
                )
            except Exception as e:
                logger.error("Failed to delete records from %s: %s", full_table, e)
                raise

        return affected


def load_active_searches_from_firestore(
    project_id: str,
    collection_name: str = DEFAULT_FIRESTORE_COLLECTION,
    firestore_client: Any = None,
) -> frozenset[str]:
    """Load non-archived search_name keys from Cloud Firestore."""
    client = firestore_client
    if client is None:
        from google.cloud import firestore

        client = firestore.Client(project=project_id)

    active: set[str] = set()
    for snap in client.collection(collection_name).stream():
        data = snap.to_dict() or {}
        if data.get("status") != "archived":
            active.add(str(data.get("search_name") or snap.id))
    return frozenset(active)


def run_reconciliation(
    tfvars_path: Path,
    project_id: str | None = None,
    bucket_name: str | None = None,
    marts_dataset: str = DEFAULT_MARTS_DATASET,
    dry_run: bool = True,
    allow_delete_all: bool = False,
    source: str = "auto",
    firestore_collection: str = DEFAULT_FIRESTORE_COLLECTION,
    storage_client: Any = None,
    bigquery_client: Any = None,
    firestore_client: Any = None,
) -> OrphanedDataReport:
    """Execute reconciliation workflow."""
    if not tfvars_path.exists():
        raise FileNotFoundError(f"tfvars file not found at: {tfvars_path}")

    config = parse_tfvars(tfvars_path.read_text(encoding="utf-8"))
    resolved_project_id = project_id or config.project_id
    resolved_bucket_name = bucket_name or config.raw_data_bucket_name

    if not resolved_project_id:
        raise ReconciliationError("project_id could not be determined from tfvars or arguments")
    if not resolved_bucket_name:
        raise ReconciliationError("raw_data_bucket_name could not be determined from tfvars or arguments")

    if source == "firestore" or (source == "auto" and not config.active_searches):
        active_searches = load_active_searches_from_firestore(
            resolved_project_id,
            collection_name=firestore_collection,
            firestore_client=firestore_client,
        )
        source_label = f"Firestore ({firestore_collection})"
    else:
        active_searches = config.active_searches
        source_label = "tfvars"

    logger.info("Project ID: %s", resolved_project_id)
    logger.info("Raw Data Bucket: %s", resolved_bucket_name)
    logger.info("Marts Dataset: %s", marts_dataset)
    logger.info("Active searches from %s (%d): %s", source_label, len(active_searches), sorted(active_searches))

    reconciler = DataReconciler(
        project_id=resolved_project_id,
        bucket_name=resolved_bucket_name,
        marts_dataset=marts_dataset,
        storage_client=storage_client,
        bigquery_client=bigquery_client,
    )

    report = reconciler.discover_orphaned(
        active_searches=active_searches,
        allow_delete_all=allow_delete_all,
    )

    if not report.orphaned_searches:
        logger.info("No orphaned flight data detected. Everything is up to date!")
        return report

    logger.info("Found %d orphaned flight search(es): %s", len(report.orphaned_searches), report.orphaned_searches)
    logger.info("  - GCS blobs queued for deletion: %d", len(report.gcs_blobs_to_delete))
    logger.info("  - BigQuery tables affected: %s", report.bq_tables_affected)

    if dry_run:
        logger.info("=== DRY RUN MODE ===")
        logger.info("No data was modified. To execute deletions, re-run with --execute.")
        return report

    logger.info("=== EXECUTING DELETIONS ===")
    deleted_blobs = reconciler.delete_gcs_blobs(report.gcs_blobs_to_delete)
    logger.info("Successfully deleted %d GCS blobs.", deleted_blobs)

    affected_rows = reconciler.delete_bigquery_records(report.orphaned_searches)
    report.bq_row_counts = affected_rows
    logger.info("Successfully deleted BigQuery rows: %s", affected_rows)
    logger.info("Reconciliation complete.")

    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reconcile active flight searches against GCS and BigQuery to clean removed flight data."
    )
    parser.add_argument(
        "--tfvars-path",
        type=Path,
        default=Path("terraform/terraform.tfvars"),
        help="Path to terraform.tfvars file",
    )
    parser.add_argument(
        "--project-id",
        type=str,
        default=None,
        help="GCP Project ID (overrides value in tfvars)",
    )
    parser.add_argument(
        "--bucket",
        type=str,
        default=None,
        help="GCS Raw Data Bucket name (overrides value in tfvars)",
    )
    parser.add_argument(
        "--marts-dataset",
        type=str,
        default=DEFAULT_MARTS_DATASET,
        help="BigQuery marts dataset name (default: flight_marts)",
    )
    parser.add_argument(
        "--dry-run",
        dest="execute",
        action="store_false",
        help="Preview orphaned flights without deleting (default behavior)",
    )
    parser.add_argument(
        "--execute",
        dest="execute",
        action="store_true",
        default=False,
        help="Execute deletion (default is dry-run preview)",
    )
    parser.add_argument(
        "--allow-delete-all",
        action="store_true",
        default=False,
        help="Allow deleting all historical flight data if active searches is empty",
    )
    parser.add_argument(
        "--source",
        choices=("auto", "firestore", "tfvars"),
        default="auto",
        help="Where to read active searches from (default: auto, falls back to Firestore when tfvars has none)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        default=False,
        help="Enable debug logging",
    )

    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    try:
        run_reconciliation(
            tfvars_path=args.tfvars_path,
            project_id=args.project_id,
            bucket_name=args.bucket,
            marts_dataset=args.marts_dataset,
            dry_run=not args.execute,
            allow_delete_all=args.allow_delete_all,
            source=args.source,
        )
        return 0
    except ReconciliationError as e:
        logger.error("Safety guard triggered: %s", e)
        return 1
    except Exception as e:
        logger.exception("Reconciliation failed: %s", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
