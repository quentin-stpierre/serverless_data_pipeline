"""Cloud Workflows execution polling endpoint for live 'Run now' status."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.auth import get_current_user
from app.dependencies import get_firestore_repo, get_workflows_client
from app.schemas import ExecutionStatusResponse, UserInfo
from app.services.firestore_repo import FirestoreTrackingRepository
from app.services.workflows_client import WorkflowsClient

router = APIRouter(prefix="/api/executions", tags=["executions"])


@router.get("/{execution_id}", response_model=ExecutionStatusResponse)
def get_execution_status(
    execution_id: str,
    search_name: str | None = Query(default=None),
    user: UserInfo = Depends(get_current_user),
    fs_repo: FirestoreTrackingRepository = Depends(get_firestore_repo),
    wf_client: WorkflowsClient = Depends(get_workflows_client),
) -> ExecutionStatusResponse:
    matched_tracking = None
    if not user.is_admin:
        if search_name:
            candidate = fs_repo.get_tracking(search_name)
            if (
                candidate
                and candidate.owner_email.lower() == user.email.lower()
                and candidate.last_execution_name
                and candidate.last_execution_name.endswith(f"/{execution_id}")
            ):
                matched_tracking = candidate
        else:
            for t in fs_repo.list_trackings(owner_email=user.email, status="all"):
                if t.last_execution_name and t.last_execution_name.endswith(f"/{execution_id}"):
                    matched_tracking = t
                    break
        if matched_tracking is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to view this execution",
            )
    elif search_name:
        matched_tracking = fs_repo.get_tracking(search_name)

    exec_status = wf_client.get_execution_status(execution_id)

    if matched_tracking and matched_tracking.last_execution_status != exec_status.state:
        fs_repo.record_execution(
            matched_tracking.search_name,
            execution_name=exec_status.execution_name,
            execution_status=exec_status.state,
            triggered_at=matched_tracking.last_triggered_at,
        )

    return exec_status
