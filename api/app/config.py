"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the Flight Price Tracker backend."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    gcp_project_id: str = Field(default="serverless-data-pipeline-111", alias="GCP_PROJECT_ID")
    gcp_region: str = Field(default="europe-west1", alias="GCP_REGION")
    bq_marts_dataset: str = Field(default="flight_marts", alias="BQ_MARTS_DATASET")
    firestore_collection: str = Field(default="flight_trackings", alias="FIRESTORE_COLLECTION")
    workflow_name: str = Field(default="flights-data-pipeline", alias="WORKFLOW_NAME")
    timezone: str = Field(default="Europe/Brussels", alias="APP_TIMEZONE")

    # Comma-separated list of admin email addresses
    admin_emails: str = Field(
        default="quentin.st-pierre@devoteam.com",
        alias="ADMIN_EMAILS",
    )

    # IAP JWT verification audience (e.g. /projects/<PROJECT_NUMBER>/locations/<REGION>/services/<SERVICE>)
    iap_audience: str = Field(default="", alias="IAP_AUDIENCE")

    # Comma-separated allowlisted service accounts for /internal/* endpoints
    allowed_dispatcher_sas: str = Field(
        default="flights-scheduler-sa@serverless-data-pipeline-111.iam.gserviceaccount.com",
        alias="ALLOWED_DISPATCHER_SAS",
    )
    allowed_alert_sas: str = Field(
        default="flights-pipeline-sa@serverless-data-pipeline-111.iam.gserviceaccount.com",
        alias="ALLOWED_ALERT_SAS",
    )
    internal_oidc_audience: str = Field(default="", alias="INTERNAL_OIDC_AUDIENCE")

    # Resend email configuration
    resend_api_key: str = Field(default="", alias="RESEND_API_KEY")
    resend_from_email: str = Field(
        default="Flight Tracker <onboarding@resend.dev>",
        alias="RESEND_FROM_EMAIL",
    )
    app_base_url: str = Field(default="http://localhost:8080", alias="APP_BASE_URL")

    # Local development auth bypass (strictly disabled on Cloud Run when K_SERVICE is set)
    local_dev_auth_bypass: bool = Field(default=False, alias="LOCAL_DEV_AUTH_BYPASS")
    local_dev_user_email: str = Field(
        default="quentin.st-pierre@devoteam.com",
        alias="LOCAL_DEV_USER_EMAIL",
    )

    # Static frontend directory (built Vite assets)
    static_dir: str = Field(
        default=str(Path(__file__).resolve().parents[2] / "ui" / "dist"),
        alias="STATIC_DIR",
    )

    @property
    def is_cloud_run(self) -> bool:
        return bool(os.environ.get("K_SERVICE"))

    @property
    def admin_email_set(self) -> frozenset[str]:
        return frozenset(
            e.strip().lower() for e in self.admin_emails.split(",") if e.strip()
        )

    @property
    def allowed_dispatcher_sa_set(self) -> frozenset[str]:
        return frozenset(
            e.strip().lower() for e in self.allowed_dispatcher_sas.split(",") if e.strip()
        )

    @property
    def allowed_alert_sa_set(self) -> frozenset[str]:
        return frozenset(
            e.strip().lower() for e in self.allowed_alert_sas.split(",") if e.strip()
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
