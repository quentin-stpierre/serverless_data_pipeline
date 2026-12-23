"""API route, IAP auth, RBAC per-user isolation, and internal OIDC endpoint tests."""

from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from app import auth
from app.config import Settings, get_settings
from app.dependencies import (
    get_bigquery_repo,
    get_email_service,
    get_firestore_repo,
    get_workflows_client,
)
from app.main import create_app
from app.schemas import (
    DashboardMetrics,
    ExecutionStatusResponse,
    ExecutionTriggerResponse,
    ItineraryRecord,
    PriceHistoryPoint,
    SparklinePoint,
    TrackingCreate,
    TrackingDocument,
    TrackingUpdate,
)
from app.services.firestore_repo import TrackingAlreadyExistsError, TrackingNotFoundError


class InMemoryFirestoreRepo:
    def __init__(self):
        self.docs: dict[str, TrackingDocument] = {}

    def list_trackings(self, *, owner_email=None, status="all"):
        items = list(self.docs.values())
        if owner_email:
            items = [d for d in items if d.owner_email.lower() == owner_email.lower()]
        if status in ("active", "paused"):
            items = [d for d in items if d.status == status]
        else:
            items = [d for d in items if d.status != "archived"]
        return sorted(items, key=lambda d: d.created_at, reverse=True)

    def get_tracking(self, search_name: str):
        doc = self.docs.get(search_name)
        if not doc or doc.status == "archived":
            return None
        return doc

    def create_tracking(self, payload: TrackingCreate, owner_email: str):
        if payload.search_name in self.docs and self.docs[payload.search_name].status != "archived":
            raise TrackingAlreadyExistsError(f"Tracking '{payload.search_name}' already exists")
        now = datetime.now(timezone.utc)
        doc = TrackingDocument(
            search_name=payload.search_name,
            owner_email=owner_email.lower(),
            status="active",
            origin=payload.origin,
            destination=payload.destination,
            start_date=payload.start_date,
            trip_type=payload.trip_type,
            trip_length=payload.trip_length,
            flexibility_window=payload.flexibility_window,
            target_price=payload.target_price,
            alert_email=str(payload.alert_email) if payload.alert_email else owner_email.lower(),
            currency=payload.currency,
            seat=payload.seat,
            adults=payload.adults,
            max_stops=payload.max_stops,
            schedule_preset=payload.schedule_preset,
            custom_cron=payload.custom_cron,
            created_at=now,
            updated_at=now,
        )
        self.docs[payload.search_name] = doc
        return doc

    def update_tracking(self, search_name: str, payload: TrackingUpdate):
        doc = self.get_tracking(search_name)
        if not doc:
            raise TrackingNotFoundError(search_name)
        merged = doc.model_dump()
        merged.update(payload.model_dump(exclude_unset=True))
        merged["updated_at"] = datetime.now(timezone.utc)
        updated = TrackingDocument(**merged)
        self.docs[search_name] = updated
        return updated

    def archive_tracking(self, search_name: str):
        doc = self.get_tracking(search_name)
        if not doc:
            raise TrackingNotFoundError(search_name)
        self.docs[search_name] = doc.model_copy(update={"status": "archived"})

    def record_execution(self, search_name: str, *, execution_name: str, execution_status: str, triggered_at=None):
        doc = self.docs[search_name]
        self.docs[search_name] = doc.model_copy(
            update={
                "last_triggered_at": triggered_at or datetime.now(timezone.utc),
                "last_execution_name": execution_name,
                "last_execution_status": execution_status,
            }
        )


class FakeBigQueryRepo:
    def get_dashboard_metrics(self, search_names: list[str]):
        return {
            "canada": DashboardMetrics(
                latest_scraped_at_date="2027-01-10",
                current_best_price=520.0,
                all_time_low_price=510.0,
                is_below_target=True,
                alert_reason="BELOW_TARGET_PRICE",
                sparkline=[SparklinePoint(date="2027-01-10", price=520.0)],
            )
        }

    def get_price_history(self, search_name: str):
        if search_name != "canada":
            return []
        return [
            PriceHistoryPoint(
                scraped_at_date="2027-01-10",
                price=520.0,
                currency="EUR",
                airlines="Air Canada",
                origin_airport="BRU",
                destination_airport="YUL",
                outbound_date="2027-09-03",
                return_date="2027-09-27",
                days_to_departure=236,
            )
        ]

    def get_itineraries(self, search_name: str, scraped_date=None, limit=200):
        if search_name != "canada":
            return None, []
        return "2027-01-10", [
            ItineraryRecord(
                flight_itinerary_key="k1",
                scraped_at_date="2027-01-10",
                origin_airport="BRU",
                destination_airport="YUL",
                outbound_date="2027-09-03",
                return_date="2027-09-27",
                airlines="Air Canada",
                trip_type="round-trip",
                seat_class="economy",
                outbound_departure_time="10:30",
                outbound_duration_mins=470,
                return_departure_time="19:15",
                return_duration_mins=440,
                price=520.0,
                currency="EUR",
            )
        ]


class FakeWorkflowsClient:
    def __init__(self):
        self.triggered = []

    def trigger_execution(self, tracking: TrackingDocument):
        self.triggered.append(tracking.search_name)
        return ExecutionTriggerResponse(
            execution_id="exec-123",
            execution_name="projects/p/locations/europe-west1/workflows/flights-data-pipeline/executions/exec-123",
            state="ACTIVE",
            search_name=tracking.search_name,
        )

    def get_execution_status(self, execution_id: str):
        return ExecutionStatusResponse(
            execution_id=execution_id,
            execution_name=f"projects/p/locations/europe-west1/workflows/flights-data-pipeline/executions/{execution_id}",
            state="SUCCEEDED",
        )


@pytest.fixture
def test_env(monkeypatch):
    repo = InMemoryFirestoreRepo()
    bq = FakeBigQueryRepo()
    wf = FakeWorkflowsClient()
    email_svc = AsyncMock()
    email_svc.send_price_alert.return_value = {"id": "msg_1"}

    test_settings = Settings(
        GOOGLE_OAUTH_CLIENT_ID="test-client-id.apps.googleusercontent.com",
        ALLOWED_USERS="quentin.st-pierre@devoteam.com,julia.czapp@gmail.com",
        ADMIN_EMAILS="quentin.st-pierre@devoteam.com",
        SESSION_SECRET="unit-test-secret",
        ALLOWED_DISPATCHER_SAS="flights-scheduler-sa@p.iam.gserviceaccount.com",
        ALLOWED_ALERT_SAS="flights-pipeline-sa@p.iam.gserviceaccount.com",
        LOCAL_DEV_AUTH_BYPASS=False,
    )

    def fake_verify_google(credential: str, client_id: str):
        if credential == "admin-google-jwt":
            return {"email": "quentin.st-pierre@devoteam.com", "email_verified": True}
        if credential == "friend-google-jwt":
            return {"email": "julia.czapp@gmail.com", "email_verified": True}
        if credential == "stranger-google-jwt":
            return {"email": "stranger@example.com", "email_verified": True}
        raise ValueError("Invalid token")

    def fake_verify_oidc(bearer: str, audience=None):
        if bearer == "scheduler-oidc":
            return {"email": "flights-scheduler-sa@p.iam.gserviceaccount.com"}
        if bearer == "workflow-oidc":
            return {"email": "flights-pipeline-sa@p.iam.gserviceaccount.com"}
        if bearer == "rogue-oidc":
            return {"email": "rogue@p.iam.gserviceaccount.com"}
        raise ValueError("Invalid OIDC")

    from app.routers import auth as auth_router_mod

    monkeypatch.setattr(auth_router_mod, "verify_google_signin_token", fake_verify_google)
    monkeypatch.setattr(auth, "verify_google_oidc_token", fake_verify_oidc)

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_firestore_repo] = lambda: repo
    app.dependency_overrides[get_bigquery_repo] = lambda: bq
    app.dependency_overrides[get_workflows_client] = lambda: wf
    app.dependency_overrides[get_email_service] = lambda: email_svc

    return TestClient(app), repo, wf, email_svc


def test_unauthenticated_request_rejected(test_env):
    client, *_ = test_env
    assert client.get("/api/me").status_code == 401
    assert client.get("/healthz").status_code == 200
    assert client.get("/api/auth/config").json() == {
        "google_client_id": "test-client-id.apps.googleusercontent.com"
    }
    # Non-allowlisted Google user is rejected with 403
    assert (
        client.post("/api/auth/google", json={"credential": "stranger-google-jwt"}).status_code
        == 403
    )


def test_per_user_isolation_and_admin_access(test_env):
    client, _, wf, _ = test_env

    # Sign in as Admin and capture session cookie
    login_admin = client.post("/api/auth/google", json={"credential": "admin-google-jwt"})
    assert login_admin.status_code == 200
    assert login_admin.json() == {"email": "quentin.st-pierre@devoteam.com", "is_admin": True}
    admin_cookies = {"fpt_session": login_admin.cookies["fpt_session"]}

    # Sign in as Friend and capture session cookie
    login_friend = client.post("/api/auth/google", json={"credential": "friend-google-jwt"})
    assert login_friend.status_code == 200
    assert login_friend.json() == {"email": "julia.czapp@gmail.com", "is_admin": False}
    friend_cookies = {"fpt_session": login_friend.cookies["fpt_session"]}

    client.cookies.clear()

    # Admin creates 'canada'
    res = client.post(
        "/api/trackings",
        cookies=admin_cookies,
        json={
            "search_name": "canada",
            "origin": "BRU",
            "destination": "YUL",
            "start_date": "2027-09-03",
            "trip_type": "round-trip",
            "trip_length": 24,
            "flexibility_window": 2,
            "target_price": 550,
            "currency": "EUR",
            "seat": "economy",
            "max_stops": 0,
        },
    )
    assert res.status_code == 201
    assert res.json()["owner_email"] == "quentin.st-pierre@devoteam.com"

    # Friend cannot see or access 'canada'
    assert client.get("/api/trackings", cookies=friend_cookies).json() == []
    assert client.get("/api/trackings/canada", cookies=friend_cookies).status_code == 403
    assert client.patch("/api/trackings/canada", cookies=friend_cookies, json={"status": "paused"}).status_code == 403
    assert client.post("/api/trackings/canada/run", cookies=friend_cookies).status_code == 403

    # Friend creates her own tracking
    res_f = client.post(
        "/api/trackings",
        cookies=friend_cookies,
        json={
            "search_name": "tokyo_trip",
            "origin": "WAW",
            "destination": "TYO",
            "start_date": "2027-10-01",
            "trip_type": "one-way",
            "flexibility_window": 3,
        },
    )
    assert res_f.status_code == 201

    # Friend sees only hers; Admin sees both
    assert [t["search_name"] for t in client.get("/api/trackings", cookies=friend_cookies).json()] == ["tokyo_trip"]
    assert len(client.get("/api/trackings", cookies=admin_cookies).json()) == 2

    # Admin triggers Run now & polls execution
    run_res = client.post("/api/trackings/canada/run", cookies=admin_cookies)
    assert run_res.status_code == 202
    assert run_res.json()["execution_id"] == "exec-123"
    assert wf.triggered == ["canada"]

    poll_res = client.get("/api/executions/exec-123?search_name=canada", cookies=admin_cookies)
    assert poll_res.status_code == 200
    assert poll_res.json()["state"] == "SUCCEEDED"

    # Friend cannot poll Admin's execution
    assert client.get("/api/executions/exec-123?search_name=canada", cookies=friend_cookies).status_code == 403


def test_internal_endpoints_require_allowlisted_oidc_sa(test_env):
    client, repo, wf, email_svc = test_env

    # Rogue SA rejected
    assert (
        client.post("/internal/dispatch", headers={"Authorization": "Bearer rogue-oidc"}).status_code
        == 403
    )

    # Seed one active tracking and invoke dispatcher with valid scheduler SA
    repo.create_tracking(
        TrackingCreate(
            search_name="canada",
            origin="BRU",
            destination="YUL",
            start_date="2027-09-03",
            trip_type="round-trip",
            trip_length=24,
            flexibility_window=2,
            schedule_preset="custom",
            custom_cron="* * * * *",
        ),
        owner_email="quentin.st-pierre@devoteam.com",
    )
    disp_res = client.post(
        "/internal/dispatch", headers={"Authorization": "Bearer scheduler-oidc"}
    )
    assert disp_res.status_code == 200
    assert disp_res.json()["triggered_searches"] == ["canada"]
    assert wf.triggered == ["canada"]

    # Send-alert endpoint with workflow SA
    alert_res = client.post(
        "/internal/send-alert",
        headers={"Authorization": "Bearer workflow-oidc"},
        json={
            "search_name": "canada",
            "alert_email": "quentin.st-pierre@devoteam.com",
            "alert_reason": "BELOW_TARGET_PRICE",
            "origin": "BRU",
            "destination": "YUL",
            "outbound_date": "2027-09-03",
            "trip_type": "round-trip",
            "current_price": "500",
            "currency": "EUR",
        },
    )
    assert alert_res.status_code == 200
    assert alert_res.json()["status"] == "sent"
    email_svc.send_price_alert.assert_awaited_once()
