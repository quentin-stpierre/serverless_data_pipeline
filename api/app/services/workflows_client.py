"""Cloud Workflows execution client for triggering and polling flights-data-pipeline."""

from __future__ import annotations

import json

from google.cloud.workflows import executions_v1

from app.schemas import ExecutionStatusResponse, ExecutionTriggerResponse, TrackingDocument


def build_workflow_argument(tracking: TrackingDocument) -> dict:
    """Build the JSON payload expected by terraform/modules/workflows/workflow.yaml."""
    return {
        "search_name": tracking.search_name,
        "origin": tracking.origin,
        "destination": tracking.destination,
        "start_date": tracking.start_date,
        "trip_length": tracking.trip_length,
        "flexibility_window": tracking.flexibility_window,
        "trip_type": tracking.trip_type,
        "target_price": tracking.target_price,
        "alert_email": tracking.alert_email,
        "currency": tracking.currency,
        "seat": tracking.seat,
        "adults": tracking.adults,
        "max_stops": tracking.max_stops,
    }


class WorkflowsClient:
    """Thin wrapper over Cloud Workflows ExecutionsClient."""

    def __init__(
        self,
        client: executions_v1.ExecutionsClient,
        project_id: str,
        region: str,
        workflow_name: str,
    ):
        self._client = client
        self._project_id = project_id
        self._region = region
        self._workflow_name = workflow_name

    @property
    def _parent(self) -> str:
        return (
            f"projects/{self._project_id}/locations/{self._region}"
            f"/workflows/{self._workflow_name}"
        )

    def trigger_execution(self, tracking: TrackingDocument) -> ExecutionTriggerResponse:
        execution = executions_v1.Execution(
            argument=json.dumps(build_workflow_argument(tracking))
        )
        response = self._client.create_execution(parent=self._parent, execution=execution)
        execution_name = response.name
        execution_id = execution_name.rsplit("/", 1)[-1]
        state_name = executions_v1.Execution.State(response.state).name
        return ExecutionTriggerResponse(
            execution_id=execution_id,
            execution_name=execution_name,
            state=state_name,
            search_name=tracking.search_name,
        )

    def get_execution_status(self, execution_id: str) -> ExecutionStatusResponse:
        name = f"{self._parent}/executions/{execution_id}"
        response = self._client.get_execution(name=name)
        state_name = executions_v1.Execution.State(response.state).name
        error_msg = response.error.payload if response.error and response.error.payload else None
        if not error_msg and response.error and response.error.context:
            error_msg = response.error.context
        return ExecutionStatusResponse(
            execution_id=execution_id,
            execution_name=response.name,
            state=state_name,
            error=error_msg,
            start_time=response.start_time.isoformat() if response.start_time else None,
            end_time=response.end_time.isoformat() if response.end_time else None,
        )
