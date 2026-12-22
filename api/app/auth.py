"""IAP JWT authentication and OIDC internal service-account verification."""

from __future__ import annotations

import logging
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import Settings, get_settings
from app.schemas import UserInfo

logger = logging.getLogger(__name__)

_IAP_CERTS_URL = "https://www.gstatic.com/iap/verify/public_key"
_GOOGLE_REQUEST = google_requests.Request()


def _normalize_iap_email(raw: str) -> str:
    """Strip 'accounts.google.com:' prefix from IAP email headers if present."""
    cleaned = raw.strip()
    if ":" in cleaned:
        cleaned = cleaned.split(":", 1)[1]
    return cleaned.strip().lower()


def verify_iap_jwt(iap_jwt: str, audience: str) -> dict:
    """Verify the X-Goog-IAP-JWT-Assertion header signature and audience."""
    return id_token.verify_token(
        iap_jwt,
        _GOOGLE_REQUEST,
        audience=audience or None,
        certs_url=_IAP_CERTS_URL,
    )


def verify_google_oidc_token(bearer_token: str, audience: str | None = None) -> dict:
    """Verify a Google-signed OIDC ID token sent by Cloud Scheduler or Cloud Workflows."""
    return id_token.verify_oauth2_token(
        bearer_token,
        _GOOGLE_REQUEST,
        audience=audience or None,
    )


def get_current_user(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> UserInfo:
    """Extract and verify the authenticated user from Cloud Run IAP headers."""
    # Local development bypass (strictly forbidden when running on Cloud Run)
    if settings.local_dev_auth_bypass and not settings.is_cloud_run:
        dev_email = (
            request.headers.get("X-Dev-User-Email") or settings.local_dev_user_email
        ).strip().lower()
        return UserInfo(
            email=dev_email,
            is_admin=dev_email in settings.admin_email_set,
        )

    iap_jwt = request.headers.get("X-Goog-IAP-JWT-Assertion")
    if iap_jwt:
        try:
            claims = verify_iap_jwt(iap_jwt, settings.iap_audience)
            email = str(claims.get("email") or "").strip().lower()
            if not email:
                raise ValueError("Missing email claim in IAP JWT")
            return UserInfo(
                email=email,
                is_admin=email in settings.admin_email_set,
            )
        except Exception as exc:
            logger.warning("IAP JWT verification failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid IAP authentication token",
            ) from exc

    # Fallback check when IAP audience is not yet configured in staging/sandbox,
    # never allowed on Cloud Run without JWT unless explicitly bypassed locally.
    header_email = request.headers.get("X-Goog-Authenticated-User-Email")
    if header_email and not settings.iap_audience and not settings.is_cloud_run:
        email = _normalize_iap_email(header_email)
        return UserInfo(
            email=email,
            is_admin=email in settings.admin_email_set,
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required via Google Cloud IAP",
    )


def require_internal_service_account(allowed_sas_getter: Callable[[Settings], frozenset[str]]):
    """Build a FastAPI dependency that verifies OIDC Bearer tokens from allowlisted SAs."""

    def _dependency(
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> str:
        if settings.local_dev_auth_bypass and not settings.is_cloud_run:
            return "local-dev-sa@localhost"

        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing Bearer OIDC token",
            )

        token = auth_header.removeprefix("Bearer ").strip()
        try:
            claims = verify_google_oidc_token(
                token,
                audience=settings.internal_oidc_audience or None,
            )
        except Exception as exc:
            logger.warning("OIDC token verification failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid OIDC token",
            ) from exc

        caller_email = str(claims.get("email") or "").strip().lower()
        allowed_sas = allowed_sas_getter(settings)
        if not caller_email or caller_email not in allowed_sas:
            logger.warning("Rejected internal call from unauthorized SA: %s", caller_email)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caller service account is not authorized",
            )
        return caller_email

    return _dependency
