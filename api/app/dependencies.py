"""FastAPI dependency providers for GCP clients and repositories."""

from __future__ import annotations

from functools import lru_cache

from google.cloud import bigquery, firestore
from google.cloud.workflows import executions_v1

from app.config import get_settings
from app.services.bigquery_repo import BigQueryFlightRepository
from app.services.email_service import ResendEmailService
from app.services.firestore_repo import FirestoreTrackingRepository
from app.services.workflows_client import WorkflowsClient


@lru_cache(maxsize=1)
def get_firestore_repo() -> FirestoreTrackingRepository:
    settings = get_settings()
    client = firestore.Client(project=settings.gcp_project_id)
    return FirestoreTrackingRepository(client, collection_name=settings.firestore_collection)


@lru_cache(maxsize=1)
def get_bigquery_repo() -> BigQueryFlightRepository:
    settings = get_settings()
    client = bigquery.Client(project=settings.gcp_project_id)
    return BigQueryFlightRepository(
        client,
        project_id=settings.gcp_project_id,
        marts_dataset=settings.bq_marts_dataset,
    )


@lru_cache(maxsize=1)
def get_workflows_client() -> WorkflowsClient:
    settings = get_settings()
    client = executions_v1.ExecutionsClient()
    return WorkflowsClient(
        client,
        project_id=settings.gcp_project_id,
        region=settings.gcp_region,
        workflow_name=settings.workflow_name,
    )


@lru_cache(maxsize=1)
def get_email_service() -> ResendEmailService:
    settings = get_settings()
    return ResendEmailService(
        api_key=settings.resend_api_key,
        from_email=settings.resend_from_email,
        app_base_url=settings.app_base_url,
    )
