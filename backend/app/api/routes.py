"""FastAPI route definitions for Inclusive Urban Mobility AI."""

from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.algorithms.routing import RouteCalculationError
from app.core.config import get_settings
from app.database.session import get_db
from app.schemas.transport import (
    AccessibilityOverviewOut,
    AIChatRequest,
    AIChatResponse,
    BusShelterOut,
    DataStatusOut,
    IntentParseRequest,
    IntentParseResponse,
    JourneyCompareRequest,
    JourneyCompareResponse,
    JourneySearchRequest,
    JourneySearchResponse,
    PilotCorridorOut,
    RouteDetailOut,
    RouteSummaryOut,
    ScheduleOut,
    StopAccessibilityOut,
    StopOut,
)
from app.services.demo_pilot_service import DemoPilotService
from app.services.gemini_service import GeminiMobilityService
from app.services.journey_service import JourneyService


router = APIRouter(prefix="/api", tags=["mobility"])
alias_router = APIRouter(tags=["compatibility-aliases"])


def get_gemini_service() -> GeminiMobilityService:
    return GeminiMobilityService(settings=get_settings())


@router.get("/health", summary="Backend and database health status")
@alias_router.get("/health", include_in_schema=False)
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    svc = JourneyService(db)
    data_status = svc.get_data_status()
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "city": settings.city_name,
        "operational_mode": data_status.operational_mode,
        "database_connected": True,
        "stops_loaded": data_status.total_stops_count,
        "shelters_loaded": data_status.total_shelters_count,
        "routes_loaded": data_status.total_routes_count,
        "gemini_configured": bool(settings.gemini_api_key),
        "gemini_model": settings.gemini_model,
    }


@router.get("/stops", response_model=List[StopOut], summary="List imported GIS / demo-network bus stops")
@alias_router.get("/stops", response_model=List[StopOut], include_in_schema=False)
def list_stops(
    pilot_only: bool = Query(default=False, description="Return only candidate pilot corridor stops."),
    demo_only: bool = Query(default=False, description="Return only stops connected in the simulated demo bus network."),
    limit: int = Query(default=1000, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return JourneyService(db).list_stops(
        pilot_only=pilot_only, demo_only=demo_only, limit=limit, offset=offset
    )


@router.get(
    "/stops/search",
    response_model=List[StopOut],
    summary="Autocomplete search across imported GIS bus stops",
)
@alias_router.get("/stops/search", response_model=List[StopOut], include_in_schema=False)
def search_stops(
    q: str = Query(default="", description="Stop name, alternate name, or BusStopID prefix"),
    limit: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return JourneyService(db).search_stops(q=q, limit=limit)


@router.get(
    "/shelters",
    response_model=List[BusShelterOut],
    summary="List imported GIS bus shelters and their geographic stop matches",
)
def list_shelters(db: Session = Depends(get_db)):
    return JourneyService(db).list_shelters()


@router.get(
    "/pilot-corridors",
    response_model=List[PilotCorridorOut],
    summary="List configurable candidate pilot corridors (GIS demonstration mode)",
)
def list_pilot_corridors(db: Session = Depends(get_db)):
    return JourneyService(db).list_pilot_corridors()


@router.get("/demo/network", summary="Get full simulated multi-route demo network summary & fare slabs")
def get_demo_network(db: Session = Depends(get_db)):
    return DemoPilotService(db).get_network_summary()


@router.get("/demo/routes/{route_code}", summary="Get simulated demo route stops, distances, and live timetable")
def get_demo_route_detail(route_code: str, db: Session = Depends(get_db)):
    res = DemoPilotService(db).get_route_details_data(route_code)
    if res.get("status") == "NOT_FOUND":
        raise HTTPException(status_code=404, detail=f"Demo route '{route_code}' not found.")
    return res


@router.get("/demo/pilot-journey", summary="Get simulated journey options (defaults to DEMO-17 Mill Corner -> University Gate)")
def get_demo_pilot_journey(
    commuter_profile: str = Query(default="regular"),
    departure_time: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    demo = DemoPilotService(db)
    data = demo.get_pilot_journey_data(
        commuter_profile=commuter_profile, departure_time=departure_time
    )
    journey_opts = data.pop("_journey_options", None)
    if journey_opts:
        data["journey"] = journey_opts[0].model_dump()
        data["journeys"] = [j.model_dump() for j in journey_opts]
    return data


@router.get(
    "/demo/next-bus",
    summary="Dynamically calculate next scheduled DEMO bus departure in Asia/Kolkata time",
)
def get_demo_next_bus(
    route_code: str = Query(default="DEMO-17"),
    reference_time: Optional[str] = Query(
        default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$"
    ),
    db: Session = Depends(get_db),
):
    return DemoPilotService(db).calculate_next_bus(
        route_code=route_code, reference_hhmm=reference_time
    )


@router.get("/demo/config", summary="Inspect configured DEMO-17 timetable and fare values")
def get_demo_config(db: Session = Depends(get_db)):
    demo = DemoPilotService(db)
    return {
        "fare": demo.get_demo_fare_data(),
        "frequency": demo.get_bus_frequency_data(),
        "first_last_bus": demo.get_first_last_bus_data(),
        "next_bus": demo.calculate_next_bus(),
        "distance": demo.get_journey_distance_data(),
    }


@router.get("/routes", response_model=List[RouteSummaryOut], summary="List verified bus routes")
@alias_router.get("/routes", response_model=List[RouteSummaryOut], include_in_schema=False)
def list_routes(db: Session = Depends(get_db)):
    return JourneyService(db).list_routes()


@router.get("/routes/{route_id}", response_model=RouteDetailOut, summary="Get full route details")
def get_route_detail(route_id: int, db: Session = Depends(get_db)):
    detail = JourneyService(db).get_route_detail(route_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Route ID {route_id} not found.")
    return detail


@router.post(
    "/journeys/search",
    response_model=JourneySearchResponse,
    summary="Calculate accessibility-aware journeys between two stops",
)
@alias_router.post(
    "/journeys/search", response_model=JourneySearchResponse, include_in_schema=False
)
def search_journeys(payload: JourneySearchRequest, db: Session = Depends(get_db)):
    try:
        return JourneyService(db).search_journeys(payload)
    except RouteCalculationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@router.post(
    "/journeys/compare",
    response_model=JourneyCompareResponse,
    summary="Compare how different commuter profiles score the same journey",
)
def compare_journeys(payload: JourneyCompareRequest, db: Session = Depends(get_db)):
    try:
        return JourneyService(db).compare_journeys(payload)
    except RouteCalculationError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@router.get(
    "/accessibility",
    response_model=AccessibilityOverviewOut,
    summary="Citywide accessibility profiles, verified counts, and honest limitations",
)
@alias_router.get(
    "/accessibility", response_model=AccessibilityOverviewOut, include_in_schema=False
)
def get_accessibility_overview(db: Session = Depends(get_db)):
    return JourneyService(db).get_accessibility_overview()


@router.get(
    "/stops/{stop_id}/accessibility",
    response_model=StopAccessibilityOut,
    summary="Get stop-level and separate route vehicle-level accessibility features",
)
def get_stop_accessibility(stop_id: int, db: Session = Depends(get_db)):
    result = JourneyService(db).get_stop_accessibility(stop_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Stop ID {stop_id} not found.")
    return result


@router.get(
    "/routes/{route_id}/schedule",
    response_model=List[ScheduleOut],
    summary="Get verified route timetable / frequency records",
)
def get_route_schedule(route_id: int, db: Session = Depends(get_db)):
    schedules = JourneyService(db).get_route_schedules(route_id)
    if schedules is None:
        raise HTTPException(status_code=404, detail=f"Route ID {route_id} not found.")
    return schedules


@router.post(
    "/ai/parse-intent",
    response_model=IntentParseResponse,
    summary="Extract structured travel intent from natural language via Gemini",
)
def parse_ai_intent(
    payload: IntentParseRequest,
    db: Session = Depends(get_db),
    gemini: GeminiMobilityService = Depends(get_gemini_service),
):
    return gemini.parse_intent(db=db, query=payload.query, language_hint=payload.language_hint)


@router.post(
    "/ai/chat",
    response_model=AIChatResponse,
    summary="Conversational multilingual AI journey assistant backed by Gemini function calling",
)
@router.post("/assistant/chat", response_model=AIChatResponse, include_in_schema=False)
@alias_router.post("/assistant/chat", response_model=AIChatResponse, include_in_schema=False)
def ai_chat(
    payload: AIChatRequest,
    db: Session = Depends(get_db),
    gemini: GeminiMobilityService = Depends(get_gemini_service),
):
    return gemini.chat(db=db, request=payload)


@router.get("/ai/health", summary="Check Gemini configuration and optional live connectivity")
def ai_health(
    live: bool = Query(
        default=False,
        description="Set live=true to execute a genuine Gemini API ping request.",
    ),
    gemini: GeminiMobilityService = Depends(get_gemini_service),
):
    settings = get_settings()
    if live:
        return gemini.check_live_health()
    return {
        "configured": gemini.is_configured(),
        "live_checked": False,
        "connected": None,
        "model": settings.gemini_model,
        "message": (
            "GEMINI_API_KEY is configured. Pass ?live=true or run scripts/test_gemini_connection.py to verify live API connectivity."
            if gemini.is_configured()
            else "GEMINI_API_KEY is not configured in backend .env. Manual Journey Planner remains fully operational."
        ),
    }


@router.get(
    "/data/status",
    response_model=DataStatusOut,
    summary="Inspect dataset provenance, GIS import counts, and missing information",
)
@router.get("/data-sources", response_model=DataStatusOut, include_in_schema=False)
@alias_router.get("/data-sources", response_model=DataStatusOut, include_in_schema=False)
def get_data_status(db: Session = Depends(get_db)):
    return JourneyService(db).get_data_status()
