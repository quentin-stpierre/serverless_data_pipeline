"""Location autocomplete endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.auth import get_current_user
from app.schemas import LocationOption, UserInfo
from app.services.locations import search_locations

router = APIRouter(prefix="/api/locations", tags=["locations"])


@router.get("", response_model=list[LocationOption])
def list_locations(
    q: str = Query(default="", max_length=64),
    limit: int = Query(default=20, ge=1, le=50),
    _: UserInfo = Depends(get_current_user),
) -> list[LocationOption]:
    return [LocationOption(**item) for item in search_locations(q, limit=limit)]
