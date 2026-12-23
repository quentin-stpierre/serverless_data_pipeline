"""Google OAuth Sign-In and session management endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel

from app.auth import create_session_token, verify_google_signin_token
from app.config import Settings, get_settings
from app.schemas import UserInfo

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


class GoogleSignInRequest(BaseModel):
    credential: str


class AuthConfigResponse(BaseModel):
    google_client_id: str


@router.get("/config", response_model=AuthConfigResponse)
def get_auth_config(settings: Settings = Depends(get_settings)) -> AuthConfigResponse:
    return AuthConfigResponse(google_client_id=settings.google_oauth_client_id)


@router.post("/google", response_model=UserInfo)
def google_signin(
    payload: GoogleSignInRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
) -> UserInfo:
    try:
        claims = verify_google_signin_token(
            payload.credential,
            client_id=settings.google_oauth_client_id,
        )
    except Exception as exc:
        logger.warning("Google Sign-In verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Google Sign-In credential",
        ) from exc

    email = str(claims.get("email") or "").strip().lower()
    if not email or email not in settings.allowed_user_set:
        logger.warning("Blocked non-allowlisted sign-in attempt: %s", email)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account '{email}' is not on the allowlist. Contact the administrator.",
        )

    token = create_session_token(
        email=email,
        secret=settings.effective_session_secret,
        max_age_seconds=settings.session_max_age_seconds,
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        max_age=settings.session_max_age_seconds,
        httponly=True,
        secure=settings.is_cloud_run,
        samesite="lax",
        path="/",
    )
    return UserInfo(email=email, is_admin=email in settings.admin_email_set)


@router.post("/logout")
def logout(
    response: Response,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    return {"status": "logged_out"}
