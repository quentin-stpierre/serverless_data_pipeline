"""FastAPI application entrypoint serving /api/*, /internal/*, and the React SPA."""

from __future__ import annotations

import logging
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.auth import get_current_user
from app.config import get_settings
from app.routers import auth as auth_router, executions, internal, locations, trackings
from app.schemas import UserInfo

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Flight Price Tracker API",
        version="1.0.0",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )

    @app.get("/healthz", tags=["health"])
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/me", response_model=UserInfo, tags=["auth"])
    def get_me(user: UserInfo = Depends(get_current_user)) -> UserInfo:
        return user

    app.include_router(auth_router.router)
    app.include_router(locations.router)
    app.include_router(trackings.router)
    app.include_router(executions.router)
    app.include_router(internal.router)

    # Mount built React/Vite SPA if present
    static_root = Path(settings.static_dir)
    if static_root.is_dir():
        assets_dir = static_root / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        index_html = static_root / "index.html"

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str):
            candidate = static_root / full_path
            if full_path and candidate.is_file() and static_root in candidate.resolve().parents:
                return FileResponse(candidate)
            return FileResponse(index_html)

    return app


app = create_app()
