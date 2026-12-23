"""Google OAuth Sign-In session cookies and OIDC internal service-account verification."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import time
from typing import Callable

from fastapi import Depends, HTTPException, Request, status
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from app.config import Settings, get_settings
from app.schemas import UserInfo

logger = logging.getLogger(__name__)

_GOOGLE_REQUEST = google_requests.Request()


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(text: str) -> bytes:
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def create_session_token(email: str, secret: bytes, max_age_seconds: int) -> str:
    """Create an HMAC-SHA256 signed session cookie token."""
    payload = {
        "email": email.strip().lower(),
        "exp": int(time.time()) + max_age_seconds,
    }
    encoded = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    sig = hmac.new(secret, encoded.encode("ascii"), hashlib.sha256).digest()
    return f"{encoded}.{_b64url_encode(sig)}"


def verify_session_token(token: str, secret: bytes) -> str:
    """Verify an HMAC-SHA256 signed session token and return the email."""
    try:
        encoded, sig_b64 = token.split(".", 1)
    except ValueError as exc:
        raise ValueError("Malformed session token") from exc

    expected_sig = hmac.new(secret, encoded.encode("ascii"), hashlib.sha256).digest()
    provided_sig = _b64url_decode(sig_b64)
    if not hmac.compare_digest(expected_sig, provided_sig):
        raise ValueError("Invalid session signature")

    payload = json.loads(_b64url_decode(encoded).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Session expired")

    email = str(payload.get("email") or "").strip().lower()
    if not email:
        raise ValueError("Missing email in session")
    return email


def verify_google_signin_token(credential: str, client_id: str) -> dict:
    """Verify a Google Identity Services ID token against our OAuth 2.0 Web Client ID."""
    if not client_id:
        raise ValueError("GOOGLE_OAUTH_CLIENT_ID is not configured on the server")
    claims = id_token.verify_oauth2_token(
        credential,
        _GOOGLE_REQUEST,
        audience=client_id,
    )
    if not claims.get("email_verified", False):
        raise ValueError("Google account email is not verified")
    return claims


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
    """Extract and verify the authenticated user from the signed session cookie."""
    if settings.local_dev_auth_bypass and not settings.is_cloud_run:
        dev_email = (
            request.headers.get("X-Dev-User-Email") or settings.local_dev_user_email
        ).strip().lower()
        return UserInfo(
            email=dev_email,
            is_admin=dev_email in settings.admin_email_set,
        )

    cookie_val = request.cookies.get(settings.session_cookie_name)
    if not cookie_val:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    try:
        email = verify_session_token(cookie_val, settings.effective_session_secret)
    except Exception as exc:
        logger.debug("Session verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid",
        ) from exc

    if email not in settings.allowed_user_set:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is not on the allowlist",
        )

    return UserInfo(
        email=email,
        is_admin=email in settings.admin_email_set,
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
