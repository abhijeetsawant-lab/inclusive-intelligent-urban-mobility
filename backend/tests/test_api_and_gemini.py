"""API integration tests using HTTPX + mocked Gemini failure/function-calling unit tests.

NOTE: Mocked Gemini tests validate backend wiring and error fallback ONLY.
They are NEVER reported as real live Gemini API verification.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.orm import Session

from app.api.routes import get_gemini_service
from app.core.config import Settings
from app.database.session import get_db
from app.main import create_app
from app.models.transport import Stop
from app.services.gemini_service import GeminiMobilityService


def _make_test_app(db_session: Session, gemini_service: GeminiMobilityService | None = None):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db_session
    if gemini_service is not None:
        app.dependency_overrides[get_gemini_service] = lambda: gemini_service
    return app


@pytest.mark.asyncio
async def test_api_endpoints_with_seeded_corridor(seeded_corridor_db: Session):
    app = _make_test_app(seeded_corridor_db)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["stops_loaded"] == 6

        stops = await client.get("/api/stops")
        assert stops.status_code == 200
        stop_list = stops.json()
        assert len(stop_list) == 6

        routes = await client.get("/api/routes")
        assert routes.status_code == 200
        route_id = routes.json()[0]["id"]

        detail = await client.get(f"/api/routes/{route_id}")
        assert detail.status_code == 200
        assert len(detail.json()["stops"]) == 6

        sched = await client.get(f"/api/routes/{route_id}/schedule")
        assert sched.status_code == 200
        assert sched.json()[0]["frequency_minutes"] == 20

        acc = await client.get(f"/api/stops/{stop_list[0]['id']}/accessibility")
        assert acc.status_code == 200
        assert any(
            f["feature_name"] == "shelter" and f["feature_status"] == "VERIFIED_AVAILABLE"
            for f in acc.json()["stop_accessibility"]
        )

        search = await client.post(
            "/api/journeys/search",
            json={
                "origin_stop_id": stop_list[0]["id"],
                "destination_stop_id": stop_list[5]["id"],
                "departure_time": "09:00",
                "preferences": {"commuter_profile": "limited_walking", "max_walking_meters": 250},
            },
        )
        assert search.status_code == 200
        body = search.json()
        assert body["status"] == "OK"
        assert len(body["journeys"]) == 1
        assert body["journeys"][0]["stop_count"] == 6

        compare = await client.post(
            "/api/journeys/compare",
            json={
                "origin_stop_id": stop_list[0]["id"],
                "destination_stop_id": stop_list[5]["id"],
                "profiles": [
                    {"commuter_profile": "regular"},
                    {"commuter_profile": "wheelchair", "require_wheelchair_access": True},
                ],
            },
        )
        assert compare.status_code == 200
        assert len(compare.json()["comparisons"]) == 2

        status = await client.get("/api/data/status")
        assert status.status_code == 200
        assert status.json()["verified_stops_count"] == 6


@pytest.mark.asyncio
async def test_api_empty_database_returns_clean_status(empty_db_session: Session):
    app = _make_test_app(empty_db_session)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        stops = await client.get("/api/stops")
        assert stops.status_code == 200
        assert stops.json() == []

        search = await client.post(
            "/api/journeys/search",
            json={"origin_stop_id": 1, "destination_stop_id": 2},
        )
        assert search.status_code == 503
        assert search.json()["detail"]["code"] == "NO_TRANSPORT_DATA"


@pytest.mark.asyncio
async def test_gemini_missing_key_fallback_never_fabricates(seeded_corridor_db: Session):
    no_key_settings = Settings(gemini_api_key="", gemini_model="gemini-2.5-flash")
    gemini_svc = GeminiMobilityService(settings=no_key_settings)
    app = _make_test_app(seeded_corridor_db, gemini_service=gemini_svc)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/ai/chat",
            json={"message": "Find a bus from Stop 1 to Stop 6", "language": "en"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "AI_UNAVAILABLE"
        assert data["journeys"] == []
        assert "manual" in data["reply"].lower()


@pytest.mark.asyncio
async def test_gemini_function_calling_wiring_with_mock_client(seeded_corridor_db: Session):
    """Verify tool dispatch executes REAL backend JourneyService when Gemini issues a function call."""

    class FakeModelsAPI:
        def __init__(self):
            self.calls = 0

        def generate_content(self, **_kwargs):
            self.calls += 1
            if self.calls == 1:
                fc = SimpleNamespace(
                    name="search_journeys",
                    args={
                        "origin_stop_name": "Stop 1",
                        "destination_stop_name": "Stop 6",
                        "commuter_profile": "elderly",
                    },
                )
                part = SimpleNamespace(function_call=fc)
                content = SimpleNamespace(parts=[part], role="model")
                return SimpleNamespace(candidates=[SimpleNamespace(content=content)], text=None)
            part = SimpleNamespace(function_call=None)
            content = SimpleNamespace(parts=[part], role="model")
            return SimpleNamespace(
                candidates=[SimpleNamespace(content=content)],
                text="Route T-101 runs directly from Test Stop 1 to Test Stop 6 (27 min, ₹25).",
            )

    fake_client = SimpleNamespace(models=FakeModelsAPI())
    fake_settings = Settings(gemini_api_key="test-mock-only", gemini_model="gemini-2.5-flash")
    gemini_svc = GeminiMobilityService(settings=fake_settings, client=fake_client)
    app = _make_test_app(seeded_corridor_db, gemini_service=gemini_svc)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/ai/chat",
            json={"message": "I am travelling with my grandmother from Stop 1 to Stop 6"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "OK"
        assert "search_journeys" in data["function_calls_executed"]
        assert len(data["journeys"]) == 1
        assert data["journeys"][0]["total_duration_minutes"] == 27.0
        assert data["journeys"][0]["accessibility"]["commuter_profile"] == "elderly"
