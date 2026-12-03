"""Unit tests for the flight data reconciliation script."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from scripts.reconcile_flight_data import (
    DataReconciler,
    ReconciliationError,
    extract_search_name_from_blob_name,
    main,
    parse_tfvars,
    run_reconciliation,
)


SAMPLE_TFVARS = """
project_id      = "test-project-123"
raw_data_bucket_name = "test-raw-bucket"

flight_searches = {
  canada = {
    schedule    = "0 8 * * *"
    origin      = "BRU"
    destination = "YUL"
  }
  madrid_guatemala = {
    schedule    = "0 8 * * *"
    origin      = "MAD"
    destination = "GUA"
  }
}
"""


def test_parse_tfvars():
    config = parse_tfvars(SAMPLE_TFVARS)
    assert config.project_id == "test-project-123"
    assert config.raw_data_bucket_name == "test-raw-bucket"
    assert config.active_searches == frozenset({"canada", "madrid_guatemala"})


def test_parse_tfvars_empty_searches():
    empty_content = """
    project_id = "test-proj"
    raw_data_bucket_name = "test-bucket"
    flight_searches = {
    }
    """
    config = parse_tfvars(empty_content)
    assert config.project_id == "test-proj"
    assert config.raw_data_bucket_name == "test-bucket"
    assert config.active_searches == frozenset()


@pytest.mark.parametrize(
    ("blob_name", "expected_search"),
    [
        ("raw/source=google_flights/dt=2026-01-01/seed.jsonl", "seed"),
        ("raw/source=google_flights/dt=2026-03-01/canada_1700000000.jsonl", "canada"),
        ("raw/source=google_flights/dt=2026-03-01/madrid_guatemala_uuid-123.jsonl", "madrid_guatemala"),
        ("raw/source=google_flights/dt=2026-03-01/tokyo_trip_test_scrape.jsonl", "tokyo_trip_test"),
        ("raw/source=google_flights/dt=2026-03-01/not_json.txt", None),
        ("notes.md", None),
    ],
)
def test_extract_search_name_from_blob_name(blob_name: str, expected_search: str | None):
    assert extract_search_name_from_blob_name(blob_name) == expected_search


def test_discover_orphaned_none_found():
    mock_storage = MagicMock()
    mock_bq = MagicMock()

    reconciler = DataReconciler(
        project_id="test-proj",
        bucket_name="test-bucket",
        storage_client=mock_storage,
        bigquery_client=mock_bq,
    )

    blob_canada = MagicMock()
    blob_canada.name = "raw/source=google_flights/dt=2026-03-01/canada_123.jsonl"
    blob_seed = MagicMock()
    blob_seed.name = "raw/source=google_flights/dt=2026-01-01/seed.jsonl"
    mock_storage.bucket.return_value.list_blobs.return_value = [blob_canada, blob_seed]

    mock_bq_job = MagicMock()
    mock_bq_job.result.return_value = [{"search_name": "canada"}]
    mock_bq.query.return_value = mock_bq_job

    report = reconciler.discover_orphaned(active_searches=frozenset({"canada"}))

    assert report.orphaned_searches == []
    assert report.gcs_blobs_to_delete == []
    assert report.bq_tables_affected == []


def test_discover_orphaned_found_in_gcs_and_bq():
    mock_storage = MagicMock()
    mock_bq = MagicMock()

    reconciler = DataReconciler(
        project_id="test-proj",
        bucket_name="test-bucket",
        storage_client=mock_storage,
        bigquery_client=mock_bq,
    )

    blob_canada = MagicMock()
    blob_canada.name = "raw/source=google_flights/dt=2026-03-01/canada_123.jsonl"
    blob_removed = MagicMock()
    blob_removed.name = "raw/source=google_flights/dt=2026-03-01/removed_trip_456.jsonl"
    mock_storage.bucket.return_value.list_blobs.return_value = [blob_canada, blob_removed]

    mock_bq_job = MagicMock()
    mock_bq_job.result.return_value = [{"search_name": "canada"}, {"search_name": "removed_trip"}]
    mock_bq.query.return_value = mock_bq_job

    # Active searches only has canada; removed_trip is absent
    report = reconciler.discover_orphaned(active_searches=frozenset({"canada"}))

    assert report.orphaned_searches == ["removed_trip"]
    assert report.gcs_blobs_to_delete == ["raw/source=google_flights/dt=2026-03-01/removed_trip_456.jsonl"]
    assert "flight_marts.fct_flight_prices" in report.bq_tables_affected
    assert "flight_marts.dim_flight_itinerary" in report.bq_tables_affected


def test_safety_guard_all_searches_orphaned():
    mock_storage = MagicMock()
    mock_bq = MagicMock()

    reconciler = DataReconciler(
        project_id="test-proj",
        bucket_name="test-bucket",
        storage_client=mock_storage,
        bigquery_client=mock_bq,
    )

    blob = MagicMock()
    blob.name = "raw/source=google_flights/dt=2026-03-01/canada_123.jsonl"
    mock_storage.bucket.return_value.list_blobs.return_value = [blob]

    mock_bq_job = MagicMock()
    mock_bq_job.result.return_value = [{"search_name": "canada"}]
    mock_bq.query.return_value = mock_bq_job

    # Active searches does not include canada -> all discovered flights are orphaned!
    with pytest.raises(ReconciliationError, match="To prevent catastrophic accidental deletion"):
        reconciler.discover_orphaned(active_searches=frozenset({"other_trip"}), allow_delete_all=False)

    # With allow_delete_all=True, it succeeds
    report = reconciler.discover_orphaned(active_searches=frozenset({"other_trip"}), allow_delete_all=True)
    assert report.orphaned_searches == ["canada"]


def test_safety_guard_empty_active_searches():
    mock_storage = MagicMock()
    mock_bq = MagicMock()

    reconciler = DataReconciler(
        project_id="test-proj",
        bucket_name="test-bucket",
        storage_client=mock_storage,
        bigquery_client=mock_bq,
    )

    blob = MagicMock()
    blob.name = "raw/source=google_flights/dt=2026-03-01/canada_123.jsonl"
    mock_storage.bucket.return_value.list_blobs.return_value = [blob]

    mock_bq_job = MagicMock()
    mock_bq_job.result.return_value = [{"search_name": "canada"}]
    mock_bq.query.return_value = mock_bq_job

    # Active searches is empty
    with pytest.raises(ReconciliationError, match="Active searches list is empty"):
        reconciler.discover_orphaned(active_searches=frozenset(), allow_delete_all=False)


def test_delete_gcs_blobs():
    mock_storage = MagicMock()
    reconciler = DataReconciler(
        project_id="test-proj",
        bucket_name="test-bucket",
        storage_client=mock_storage,
        bigquery_client=MagicMock(),
    )

    blobs = [f"blob_{i}.jsonl" for i in range(1200)]
    deleted = reconciler.delete_gcs_blobs(blobs)

    assert deleted == 1200
    # Chunks of 500: 500 + 500 + 200 = 3 calls
    assert mock_storage.bucket.return_value.delete_blobs.call_count == 3


def test_delete_bigquery_records():
    mock_bq = MagicMock()
    mock_job = MagicMock()
    mock_job.num_dml_affected_rows = 42
    mock_bq.query.return_value = mock_job

    reconciler = DataReconciler(
        project_id="test-proj",
        bucket_name="test-bucket",
        storage_client=MagicMock(),
        bigquery_client=mock_bq,
    )

    affected = reconciler.delete_bigquery_records(["old_flight"])
    assert affected == {
        "fct_flight_prices": 42,
        "dim_flight_itinerary": 42,
    }
    assert mock_bq.query.call_count == 2


def test_run_reconciliation_dry_run(tmp_path: Path):
    tfvars_file = tmp_path / "terraform.tfvars"
    tfvars_file.write_text(SAMPLE_TFVARS)

    mock_storage = MagicMock()
    mock_bq = MagicMock()

    blob_removed = MagicMock()
    blob_removed.name = "raw/source=google_flights/dt=2026-03-01/old_trip_123.jsonl"
    blob_canada = MagicMock()
    blob_canada.name = "raw/source=google_flights/dt=2026-03-01/canada_123.jsonl"
    mock_storage.bucket.return_value.list_blobs.return_value = [blob_removed, blob_canada]

    mock_bq_job = MagicMock()
    mock_bq_job.result.return_value = [{"search_name": "old_trip"}, {"search_name": "canada"}]
    mock_bq.query.return_value = mock_bq_job

    report = run_reconciliation(
        tfvars_path=tfvars_file,
        dry_run=True,
        storage_client=mock_storage,
        bigquery_client=mock_bq,
    )

    assert report.orphaned_searches == ["old_trip"]
    # In dry-run mode, delete_blobs should NOT be called
    mock_storage.bucket.return_value.delete_blobs.assert_not_called()


def test_run_reconciliation_execute(tmp_path: Path):
    tfvars_file = tmp_path / "terraform.tfvars"
    tfvars_file.write_text(SAMPLE_TFVARS)

    mock_storage = MagicMock()
    mock_bq = MagicMock()

    blob_removed = MagicMock()
    blob_removed.name = "raw/source=google_flights/dt=2026-03-01/old_trip_123.jsonl"
    blob_canada = MagicMock()
    blob_canada.name = "raw/source=google_flights/dt=2026-03-01/canada_123.jsonl"
    mock_storage.bucket.return_value.list_blobs.return_value = [blob_removed, blob_canada]

    mock_select_job = MagicMock()
    mock_select_job.result.return_value = [{"search_name": "old_trip"}, {"search_name": "canada"}]
    mock_delete_job = MagicMock()
    mock_delete_job.num_dml_affected_rows = 15

    # First 2 calls are SELECT queries, next 2 calls are DELETE queries
    mock_bq.query.side_effect = [
        mock_select_job,
        mock_select_job,
        mock_delete_job,
        mock_delete_job,
    ]

    report = run_reconciliation(
        tfvars_path=tfvars_file,
        dry_run=False,
        storage_client=mock_storage,
        bigquery_client=mock_bq,
    )

    assert report.orphaned_searches == ["old_trip"]
    mock_storage.bucket.return_value.delete_blobs.assert_called_once()
    assert report.bq_row_counts == {
        "fct_flight_prices": 15,
        "dim_flight_itinerary": 15,
    }


def test_main_cli_dry_run(tmp_path: Path):
    tfvars_file = tmp_path / "terraform.tfvars"
    tfvars_file.write_text(SAMPLE_TFVARS)

    with patch("scripts.reconcile_flight_data.DataReconciler") as mock_reconciler_cls:
        instance = mock_reconciler_cls.return_value
        instance.discover_orphaned.return_value = MagicMock(
            orphaned_searches=[],
            gcs_blobs_to_delete=[],
            bq_tables_affected=[],
        )
        exit_code = main(["--tfvars-path", str(tfvars_file)])
        assert exit_code == 0

        exit_code_explicit_dry_run = main(["--tfvars-path", str(tfvars_file), "--dry-run"])
        assert exit_code_explicit_dry_run == 0


def test_main_cli_execute_flag(tmp_path: Path):
    tfvars_file = tmp_path / "terraform.tfvars"
    tfvars_file.write_text(SAMPLE_TFVARS)

    with patch("scripts.reconcile_flight_data.run_reconciliation") as mock_run:
        exit_code = main(["--tfvars-path", str(tfvars_file), "--execute"])
        assert exit_code == 0
        mock_run.assert_called_once()
        assert mock_run.call_args.kwargs["dry_run"] is False

    with patch("scripts.reconcile_flight_data.run_reconciliation") as mock_run:
        exit_code = main(["--tfvars-path", str(tfvars_file), "--dry-run"])
        assert exit_code == 0
        mock_run.assert_called_once()
        assert mock_run.call_args.kwargs["dry_run"] is True
