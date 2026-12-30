"""Gemini AI integration service using the official google-genai Python SDK.

Exposes all 11 backend tools to Gemini for the multi-route simulated demo network:
1. search_bus_stops
2. find_journey
3. compare_journeys
4. get_route_details
5. get_stop_distances
6. calculate_fare
7. get_next_bus
8. get_bus_frequency
9. get_first_last_bus
10. get_transfer_details
11. get_accessibility_information

Gemini never queries SQLite directly and never invents transport records.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Dict, List, Optional

from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.algorithms.routing import RouteCalculationError
from app.core.config import Settings, get_settings
from app.core.constants import CommuterProfile
from app.schemas.transport import (
    AccessibilityPreferences,
    AIChatRequest,
    AIChatResponse,
    GISDemonstrationContextOut,
    IntentParseResponse,
    JourneyOptionOut,
    JourneySearchRequest,
    ParsedTravelIntent,
    StopOut,
)
from app.services.demo_pilot_service import DemoPilotService
from app.services.journey_service import JourneyService
from app.utils.stop_resolver import resolve_stop_by_text


logger = logging.getLogger(__name__)


LANGUAGE_LABELS = {
    "en": "English",
    "hi": "Hindi (Devanagari script or clear Hinglish matching the user)",
    "mr": "Marathi (Devanagari script)",
}


def _build_tool_declarations() -> List[types.Tool]:
    """Declare all 11 real backend transit functions for Gemini function calling."""
    declarations = [
        types.FunctionDeclaration(
            name="search_bus_stops",
            description="Search Chhatrapati Sambhajinagar's 993 GIS bus stops by name, alternate name, or BusStopID.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "query": types.Schema(type=types.Type.STRING, description="Stop name search text."),
                    "limit": types.Schema(type=types.Type.INTEGER, description="Max results (default 10)."),
                },
                required=["query"],
            ),
        ),
        types.FunctionDeclaration(
            name="find_journey",
            description=(
                "Dynamically calculate direct, reverse, and transfer bus journey options between ANY two stops "
                "using Dijkstra over the 10-route simulated demo network (DEMO-17/18/21/22/31/32/41/42/51/52)."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "origin_stop_name": types.Schema(type=types.Type.STRING),
                    "destination_stop_name": types.Schema(type=types.Type.STRING),
                    "commuter_profile": types.Schema(
                        type=types.Type.STRING,
                        description="regular, student, elderly, limited_walking, or wheelchair.",
                    ),
                    "departure_time": types.Schema(
                        type=types.Type.STRING, description="Optional 24h HH:MM IST time."
                    ),
                    "avoid_transfers": types.Schema(type=types.Type.BOOLEAN),
                    "require_wheelchair_access": types.Schema(type=types.Type.BOOLEAN),
                },
                required=["origin_stop_name", "destination_stop_name"],
            ),
        ),
        types.FunctionDeclaration(
            name="compare_journeys",
            description=(
                "Compare all available journey options (direct vs transfer, fastest vs shortest vs lowest fare) "
                "between two stops."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "origin_stop_name": types.Schema(type=types.Type.STRING),
                    "destination_stop_name": types.Schema(type=types.Type.STRING),
                },
                required=["origin_stop_name", "destination_stop_name"],
            ),
        ),
        types.FunctionDeclaration(
            name="get_route_details",
            description=(
                "Get complete stop sequence, stop-to-stop distances, frequency, and timetable for a specific "
                "demo route (e.g., DEMO-17, DEMO-18, DEMO-41) or summary of all 10 routes if route_code is omitted."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "route_code": types.Schema(
                        type=types.Type.STRING, description="Optional route code like DEMO-17 or DEMO-41."
                    )
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_stop_distances",
            description="Retrieve exact stop-to-stop GIS Haversine distances and total journey distance between two stops.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "origin_stop_name": types.Schema(type=types.Type.STRING),
                    "destination_stop_name": types.Schema(type=types.Type.STRING),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="calculate_fare",
            description=(
                "Calculate the simulated distance-slab fare and leg-by-leg fare breakdown between two stops "
                "(₹10 min up to 3 km, ₹15 for 3-5 km, ₹20 for 5-8 km, ₹25 for 8-12 km, ₹30 above 12 km)."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "origin_stop_name": types.Schema(type=types.Type.STRING),
                    "destination_stop_name": types.Schema(type=types.Type.STRING),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_next_bus",
            description=(
                "Dynamically calculate the next scheduled demo bus, minutes until departure, following bus, "
                "and service status using current Asia/Kolkata (IST) time."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "route_code": types.Schema(
                        type=types.Type.STRING,
                        description="Optional demo route code (e.g., DEMO-17, DEMO-18, DEMO-41). Uses active session route if omitted.",
                    ),
                    "reference_time": types.Schema(
                        type=types.Type.STRING, description="Optional 24h HH:MM IST time."
                    ),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_bus_frequency",
            description="Retrieve the configured demo bus frequency and operating days for a route.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={"route_code": types.Schema(type=types.Type.STRING)},
            ),
        ),
        types.FunctionDeclaration(
            name="get_first_last_bus",
            description="Retrieve the first bus and last bus departure times and operating days for a route.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={"route_code": types.Schema(type=types.Type.STRING)},
            ),
        ),
        types.FunctionDeclaration(
            name="get_transfer_details",
            description=(
                "Check whether a direct no-transfer bus exists between two stops or return exact transfer stop, "
                "first route, second route, arrival time, next bus, and transfer waiting time."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "origin_stop_name": types.Schema(type=types.Type.STRING),
                    "destination_stop_name": types.Schema(type=types.Type.STRING),
                },
            ),
        ),
        types.FunctionDeclaration(
            name="get_accessibility_information",
            description=(
                "Retrieve stop-level GIS shelter matches and vehicle/wheelchair accessibility verification status "
                "(strictly separating GIS shelters from UNKNOWN wheelchair/ramp accessibility)."
            ),
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "origin_stop_name": types.Schema(type=types.Type.STRING),
                    "destination_stop_name": types.Schema(type=types.Type.STRING),
                },
            ),
        ),
    ]
    return [types.Tool(function_declarations=declarations)]


class GeminiMobilityService:
    """Backend Gemini orchestrator with contextual session memory and 11 real SQLite tools."""

    _sessions: Dict[str, Dict[str, Any]] = {}

    def __init__(self, settings: Optional[Settings] = None, client: Any = None):
        self.settings = settings or get_settings()
        self._client = client

    def _get_client(self) -> genai.Client:
        if self._client is not None:
            return self._client
        if not self.settings.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured in the backend environment (.env)."
            )
        self._client = genai.Client(api_key=self.settings.gemini_api_key)
        return self._client

    def is_configured(self) -> bool:
        return bool(self.settings.gemini_api_key and self.settings.gemini_model)

    def check_live_health(self) -> Dict[str, Any]:
        if not self.settings.gemini_api_key:
            return {
                "configured": False,
                "connected": False,
                "model": self.settings.gemini_model,
                "message": "GEMINI_API_KEY is not set in local backend .env.",
            }
        try:
            client = self._get_client()
            response = client.models.generate_content(
                model=self.settings.gemini_model,
                contents="Reply with the single word OK.",
                config=types.GenerateContentConfig(temperature=0.0, max_output_tokens=10),
            )
            text = (response.text or "").strip()
            return {
                "configured": True,
                "connected": True,
                "model": self.settings.gemini_model,
                "message": f"Gemini API verified live (response: {text[:40]}).",
            }
        except Exception as exc:
            logger.warning("Gemini live health check failed: %s", type(exc).__name__)
            return {
                "configured": True,
                "connected": False,
                "model": self.settings.gemini_model,
                "message": "Gemini AI service is temporarily unreachable. Manual Journey Planner remains available.",
            }

    def parse_intent(
        self,
        db: Session,
        query: str,
        language_hint: Optional[str] = None,
    ) -> IntentParseResponse:
        if not self.is_configured() and self._client is None:
            return IntentParseResponse(
                ai_used=False,
                model=self.settings.gemini_model,
                error="Gemini API key is not configured. Please use the manual Journey Planner.",
            )

        journey_svc = JourneyService(db)
        demo_stops = journey_svc.list_stops(demo_only=True, limit=30)
        stop_catalog = [f"- {s.name}" for s in demo_stops]
        stops_prompt_block = "\n".join(stop_catalog) if stop_catalog else "(No stops loaded.)"

        system_instruction = (
            "You extract structured public transit journey requests for Chhatrapati Sambhajinagar, India. "
            "Support English, Hindi/Hinglish, and Marathi. Never invent stops.\n"
            f"Connected demo network stops:\n{stops_prompt_block}"
        )
        prompt = f"Language hint: {language_hint or 'auto'}\nUser query: {query}"

        try:
            client = self._get_client()
            response = client.models.generate_content(
                model=self.settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    response_schema=ParsedTravelIntent,
                    temperature=0.1,
                ),
            )
            if not response.text:
                raise ValueError("Empty structured response from Gemini.")
            parsed = ParsedTravelIntent.model_validate_json(response.text)
        except Exception as exc:
            logger.error("Gemini structured intent extraction failed: %s", type(exc).__name__)
            return IntentParseResponse(
                ai_used=False,
                model=self.settings.gemini_model,
                error="Unable to parse natural-language request right now. Please use the manual Journey Planner.",
            )

        origin_res = resolve_stop_by_text(db, parsed.origin_text) if parsed.origin_text else None
        dest_res = (
            resolve_stop_by_text(db, parsed.destination_text) if parsed.destination_text else None
        )

        return IntentParseResponse(
            ai_used=True,
            model=self.settings.gemini_model,
            intent=parsed,
            origin_resolution=origin_res,
            destination_resolution=dest_res,
        )

    def _resolve_optional_pair(
        self,
        db: Session,
        origin_text: Optional[str],
        dest_text: Optional[str],
        session_state: Dict[str, Any],
    ):
        o_txt = origin_text or session_state.get("origin_text")
        d_txt = dest_text or session_state.get("destination_text")
        orig_id = None
        dest_id = None
        if o_txt:
            om = resolve_stop_by_text(db, str(o_txt))
            if om.matched_stop:
                orig_id = om.matched_stop.id
                session_state["origin_text"] = om.matched_stop.name
        if d_txt:
            dm = resolve_stop_by_text(db, str(d_txt))
            if dm.matched_stop:
                dest_id = dm.matched_stop.id
                session_state["destination_text"] = dm.matched_stop.name
        return orig_id, dest_id

    def _execute_backend_tool(
        self,
        db: Session,
        func_name: str,
        args: Dict[str, Any],
        session_state: Dict[str, Any],
        collected_journeys: List[JourneyOptionOut],
        collected_gis_context: List[GISDemonstrationContextOut],
        clarification_stops: List[StopOut],
    ) -> Dict[str, Any]:
        svc = JourneyService(db)
        demo_svc = DemoPilotService(db)

        if func_name == "search_bus_stops":
            q = str(args.get("query") or "")
            limit = int(args.get("limit") or 10)
            hits = svc.search_stops(q=q, limit=min(limit, 20))
            return {
                "status": "OK",
                "count": len(hits),
                "stops": [
                    {
                        "name": s.name,
                        "bus_stop_id": s.external_stop_id,
                        "latitude": s.latitude,
                        "longitude": s.longitude,
                        "matched_shelter": s.matched_shelters[0].shelter_name
                        if s.matched_shelters
                        else None,
                    }
                    for s in hits
                ],
            }

        if func_name in {"find_journey", "search_journeys", "get_pilot_journey"}:
            orig_text = str(args.get("origin_stop_name") or session_state.get("origin_text") or "")
            dest_text = str(
                args.get("destination_stop_name") or session_state.get("destination_text") or ""
            )

            orig_match = resolve_stop_by_text(db, orig_text)
            dest_match = resolve_stop_by_text(db, dest_text)

            if orig_match.status == "AMBIGUOUS":
                clarification_stops.extend(orig_match.candidates)
                return {
                    "status": "AMBIGUOUS_ORIGIN",
                    "message": f"Multiple stops matched '{orig_text}'. Ask the user to select one.",
                    "candidates": [c.name for c in orig_match.candidates],
                }
            if dest_match.status == "AMBIGUOUS":
                clarification_stops.extend(dest_match.candidates)
                return {
                    "status": "AMBIGUOUS_DESTINATION",
                    "message": f"Multiple stops matched '{dest_text}'. Ask the user to select one.",
                    "candidates": [c.name for c in dest_match.candidates],
                }
            if not orig_match.matched_stop:
                return {
                    "status": "ORIGIN_NOT_FOUND",
                    "message": f"Stop '{orig_text}' was not found in the GIS bus-stop database.",
                }
            if not dest_match.matched_stop:
                return {
                    "status": "DESTINATION_NOT_FOUND",
                    "message": f"Stop '{dest_text}' was not found in the GIS bus-stop database.",
                }

            session_state["origin_text"] = orig_match.matched_stop.name
            session_state["destination_text"] = dest_match.matched_stop.name

            raw_profile = str(args.get("commuter_profile") or "regular").lower()
            try:
                profile = CommuterProfile(raw_profile)
            except ValueError:
                profile = CommuterProfile.REGULAR

            prefs = AccessibilityPreferences(
                commuter_profile=profile,
                avoid_transfers=bool(args.get("avoid_transfers", False)),
                require_wheelchair_access=bool(args.get("require_wheelchair_access", False)),
                require_step_free=bool(args.get("require_step_free", False)),
                prefer_sheltered_boarding=bool(args.get("prefer_sheltered_boarding", False)),
            )

            try:
                res = svc.search_journeys(
                    JourneySearchRequest(
                        origin_stop_id=orig_match.matched_stop.id,
                        destination_stop_id=dest_match.matched_stop.id,
                        departure_time=args.get("departure_time") or None,
                        preferences=prefs,
                    )
                )
            except RouteCalculationError as exc:
                return {"status": "ERROR", "message": exc.message}

            collected_journeys.clear()
            collected_journeys.extend(res.journeys)
            if res.journeys:
                session_state["active_route"] = res.journeys[0].route_numbers_used[0] if res.journeys[0].route_numbers_used else res.journeys[0].route_number
            if res.gis_context is not None:
                collected_gis_context.clear()
                collected_gis_context.append(res.gis_context)

            # Compact, structured summary for Gemini (avoiding token bloat while preserving 100% facts)
            return {
                "status": res.status,
                "source_label": "DEMO_SIMULATED" if (res.journeys and res.journeys[0].is_demo_simulated) else "VERIFIED_OR_GIS",
                "message": res.message,
                "origin": orig_match.matched_stop.name,
                "destination": dest_match.matched_stop.name,
                "options_count": len(res.journeys),
                "options": [
                    {
                        "route": j.route_number,
                        "route_name": j.route_name,
                        "tags": j.optimization_tags,
                        "transfers": j.transfers,
                        "transfer_details": [t.model_dump() for t in j.transfer_details],
                        "intermediate_stops": [s.name for s in j.intermediate_stops],
                        "total_distance_km": j.total_distance_km,
                        "in_vehicle_minutes": j.total_duration_minutes,
                        "time_breakdown": j.time_breakdown.model_dump() if j.time_breakdown else None,
                        "fare_inr": j.fare.amount,
                        "fare_display": j.fare.display_text,
                        "fare_breakdown": j.fare_breakdown.model_dump() if j.fare_breakdown else None,
                        "next_bus": j.next_demo_bus_display or j.schedule.estimated_next_departure,
                        "following_bus": j.following_demo_bus_display,
                        "frequency_minutes": j.schedule.frequency_minutes,
                        "first_bus": j.schedule.first_departure,
                        "last_bus": j.schedule.last_departure,
                        "operating_days": j.schedule.service_days,
                        "availability_status": j.availability_status,
                        "accessibility_warnings": j.accessibility.warnings,
                    }
                    for j in res.journeys
                ],
                "gis_context": res.gis_context.model_dump() if res.gis_context else None,
            }

        if func_name == "compare_journeys":
            orig_id, dest_id = self._resolve_optional_pair(
                db, args.get("origin_stop_name"), args.get("destination_stop_name"), session_state
            )
            if not orig_id or not dest_id:
                return {"status": "MISSING_STOPS", "message": "Specify both origin and destination stops to compare."}
            opts = demo_svc.find_demo_journeys(orig_id, dest_id)
            collected_journeys.clear()
            collected_journeys.extend(opts)
            if not opts:
                return {"status": "NO_ROUTE_FOUND", "source_label": "DEMO_SIMULATED", "message": "No connected demo routes between these stops."}
            session_state["active_route"] = opts[0].route_numbers_used[0]
            cheapest = min(opts, key=lambda o: o.fare.amount or 9999)
            fastest = min(opts, key=lambda o: o.time_breakdown.total_journey_minutes if o.time_breakdown else 9999)
            shortest = min(opts, key=lambda o: o.total_distance_km or 9999)
            return {
                "status": "OK",
                "source_label": "DEMO_SIMULATED",
                "options_count": len(opts),
                "cheapest_option": {"route": cheapest.route_number, "fare_inr": cheapest.fare.amount, "transfers": cheapest.transfers},
                "fastest_option": {
                    "route": fastest.route_number,
                    "total_minutes": fastest.time_breakdown.total_journey_minutes if fastest.time_breakdown else fastest.total_duration_minutes,
                    "transfers": fastest.transfers,
                },
                "shortest_option": {"route": shortest.route_number, "distance_km": shortest.total_distance_km},
                "all_options": [
                    {
                        "route": o.route_number,
                        "tags": o.optimization_tags,
                        "transfers": o.transfers,
                        "distance_km": o.total_distance_km,
                        "in_vehicle_minutes": o.total_duration_minutes,
                        "total_minutes_with_wait": o.time_breakdown.total_journey_minutes if o.time_breakdown else o.total_duration_minutes,
                        "fare_inr": o.fare.amount,
                        "next_bus": o.next_demo_bus_display,
                    }
                    for o in opts
                ],
            }

        if func_name == "get_route_details":
            rcode = args.get("route_code") or session_state.get("active_route")
            return demo_svc.get_route_details_data(rcode)

        if func_name == "get_stop_distances":
            orig_id, dest_id = self._resolve_optional_pair(
                db, args.get("origin_stop_name"), args.get("destination_stop_name"), session_state
            )
            return demo_svc.get_journey_distance_data(orig_id, dest_id)

        if func_name in {"calculate_fare", "get_demo_fare"}:
            orig_id, dest_id = self._resolve_optional_pair(
                db, args.get("origin_stop_name"), args.get("destination_stop_name"), session_state
            )
            return demo_svc.get_demo_fare_data(orig_id, dest_id)

        if func_name == "get_next_bus":
            rcode = str(args.get("route_code") or session_state.get("active_route") or "DEMO-17")
            ref_time = args.get("reference_time") or None
            return demo_svc.calculate_next_bus(route_code=rcode, reference_hhmm=ref_time)

        if func_name == "get_bus_frequency":
            rcode = str(args.get("route_code") or session_state.get("active_route") or "DEMO-17")
            return demo_svc.get_bus_frequency_data(route_code=rcode)

        if func_name == "get_first_last_bus":
            rcode = str(args.get("route_code") or session_state.get("active_route") or "DEMO-17")
            return demo_svc.get_first_last_bus_data(route_code=rcode)

        if func_name == "get_transfer_details":
            orig_id, dest_id = self._resolve_optional_pair(
                db, args.get("origin_stop_name"), args.get("destination_stop_name"), session_state
            )
            if not orig_id or not dest_id:
                return {"status": "MISSING_STOPS", "message": "Provide origin and destination to check direct vs transfer options."}
            opts = demo_svc.find_demo_journeys(orig_id, dest_id)
            direct_opts = [o for o in opts if o.transfers == 0]
            transfer_opts = [o for o in opts if o.transfers > 0]
            return {
                "status": "OK",
                "source_label": "DEMO_SIMULATED",
                "direct_available": len(direct_opts) > 0,
                "direct_routes": [
                    {
                        "route": o.route_number,
                        "distance_km": o.total_distance_km,
                        "duration_min": o.total_duration_minutes,
                        "fare_inr": o.fare.amount,
                        "operating_days": o.schedule.service_days,
                    }
                    for o in direct_opts
                ],
                "transfer_options": [
                    {
                        "route": o.route_number,
                        "transfers": o.transfers,
                        "transfer_details": [t.model_dump() for t in o.transfer_details],
                        "fare_inr": o.fare.amount,
                        "total_minutes_with_wait": o.time_breakdown.total_journey_minutes if o.time_breakdown else None,
                    }
                    for o in transfer_opts
                ],
            }

        if func_name == "get_accessibility_information":
            orig_id, dest_id = self._resolve_optional_pair(
                db, args.get("origin_stop_name"), args.get("destination_stop_name"), session_state
            )
            return demo_svc.get_accessibility_info_data(orig_id, dest_id)

        return {"status": "ERROR", "message": f"Unknown tool requested: {func_name}"}

    def chat(self, db: Session, request: AIChatRequest) -> AIChatResponse:
        session_id = request.session_id or str(uuid.uuid4())
        session_state = self._sessions.setdefault(session_id, {})
        lang = request.language or "en"

        if not self.is_configured() and self._client is None:
            return AIChatResponse(
                status="AI_UNAVAILABLE",
                session_id=session_id,
                language=lang,
                model=self.settings.gemini_model,
                reply=(
                    "The AI Assistant is currently unavailable because GEMINI_API_KEY is not configured. "
                    "You can continue planning journeys using the manual Journey Planner."
                ),
                fallback_notice="Manual Journey Planner remains fully operational without AI.",
            )

        demo_svc = DemoPilotService(db)
        net = demo_svc.get_network_summary()
        route_list_txt = ", ".join(r["route_id"] for r in net["routes"])

        prior_context = ""
        if session_state.get("origin_text") or session_state.get("destination_text"):
            prior_context = (
                f"\nActive session journey context: origin='{session_state.get('origin_text') or 'unspecified'}', "
                f"destination='{session_state.get('destination_text') or 'unspecified'}', "
                f"active_route='{session_state.get('active_route') or 'DEMO-17'}'. "
                "Retain this context across all follow-up questions."
            )

        system_instruction = (
            "You are the Inclusive Urban Mobility AI assistant for Chhatrapati Sambhajinagar, Maharashtra, India.\n"
            "STRICT RULES:\n"
            "1. ALWAYS call backend functions (`find_journey`, `compare_journeys`, `calculate_fare`, `get_next_bus`, "
            "`get_bus_frequency`, `get_first_last_bus`, `get_transfer_details`, `get_stop_distances`, `get_route_details`, "
            "`search_bus_stops`, `get_accessibility_information`) for ALL transit facts. NEVER invent routes, stops, timings, or fares.\n"
            "2. PROFESSIONAL COMMUTER TONE & NAMING:\n"
            "   - Speak like a clear, friendly, trustworthy public transportation assistant.\n"
            "   - Present route codes cleanly as 'Route 17', 'Route 18', 'Route 41', etc. (strip any internal 'DEMO-' prefix).\n"
            "   - Use clear everyday commuter labels: 'Estimated travel time', 'Estimated fare', 'Bus timings', 'Next scheduled bus', 'Service frequency'.\n"
            "   - NEVER use words like 'DEMO MODE', 'SIMULATED', 'DEMONSTRATION', 'DEMO ROUTE', 'DEMO FARE', or 'fake' in your replies.\n"
            "   - Do not claim live GPS bus tracking — refer to bus departures as scheduled timings.\n"
            "3. CONTEXTUAL FLOW:\n"
            "   - If the user gives only a destination without an origin in history/context, ask politely where they are starting from.\n"
            "   - For follow-ups ('How much will it cost?', 'Which bus comes next?', 'Can I go directly without changing buses?', "
            "'Which is cheaper?', 'Explain in Marathi'), call the matching backend tool using the active origin/destination.\n"
            "4. ACCESSIBILITY HONESTY:\n"
            "   - Bus shelters do NOT imply wheelchair accessibility. Always clearly state 'Wheelchair accessibility information has not been verified.' when asked.\n"
            "5. LANGUAGE:\n"
            f"   - Default UI language: {LANGUAGE_LABELS.get(lang, 'English')}. If the user asks to answer in Marathi, Hindi, or English "
            "(e.g. 'Explain in Marathi'), ALWAYS respond cleanly in that requested language using the retrieved backend data.\n"
            "   - Keep answers concise, scannable, and natural to read aloud.\n"
            f"Mobility network in SQLite: {net['route_count']} routes ({route_list_txt}), "
            f"{net['connected_stops_count']} connected stops ({net['supported_od_combinations']} O-D pairs).{prior_context}"
        )

        contents: List[types.Content] = []
        for msg in request.history[-12:]:
            role = "user" if msg.role == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=msg.content)]))
        contents.append(
            types.Content(role="user", parts=[types.Part.from_text(text=request.message)])
        )

        tools = _build_tool_declarations()
        executed_tools: List[str] = []
        collected_journeys: List[JourneyOptionOut] = []
        collected_gis_context: List[GISDemonstrationContextOut] = []
        clarification_stops: List[StopOut] = []

        try:
            client = self._get_client()
            final_text = ""

            for _round in range(4):
                response = None
                for attempt in range(2):
                    try:
                        response = client.models.generate_content(
                            model=self.settings.gemini_model,
                            contents=contents,
                            config=types.GenerateContentConfig(
                                system_instruction=system_instruction,
                                tools=tools,
                                temperature=0.2,
                            ),
                        )
                        break
                    except Exception as call_exc:
                        if attempt == 0 and type(call_exc).__name__ == "ServerError":
                            logger.warning("Transient Gemini ServerError; retrying once after 1.5s.")
                            time.sleep(1.5)
                            continue
                        raise

                candidate = response.candidates[0] if (response and response.candidates) else None
                parts = (
                    candidate.content.parts
                    if (candidate and candidate.content and candidate.content.parts)
                    else []
                )
                fn_calls = [p.function_call for p in parts if getattr(p, "function_call", None)]

                if not fn_calls:
                    final_text = (response.text or "").strip() if response else ""
                    break

                contents.append(candidate.content)

                response_parts: List[types.Part] = []
                for fc in fn_calls:
                    fname = fc.name
                    fargs = dict(fc.args) if fc.args else {}
                    executed_tools.append(fname)
                    tool_result = self._execute_backend_tool(
                        db=db,
                        func_name=fname,
                        args=fargs,
                        session_state=session_state,
                        collected_journeys=collected_journeys,
                        collected_gis_context=collected_gis_context,
                        clarification_stops=clarification_stops,
                    )
                    response_parts.append(
                        types.Part.from_function_response(
                            name=fname,
                            response={"result": tool_result},
                        )
                    )
                contents.append(types.Content(role="user", parts=response_parts))

            if not final_text:
                final_text = (
                    "I retrieved the journey details from the backend. Please review the cards below."
                )

            status = (
                "CLARIFICATION_NEEDED"
                if (clarification_stops and not collected_journeys and not collected_gis_context)
                else "OK"
            )
            return AIChatResponse(
                status=status,
                session_id=session_id,
                language=lang,
                reply=final_text,
                model=self.settings.gemini_model,
                function_calls_executed=executed_tools,
                journeys=collected_journeys,
                gis_context=collected_gis_context[0] if collected_gis_context else None,
                clarification_stops=clarification_stops,
            )

        except Exception as exc:
            logger.error("Gemini chat request failed: %s: %s", type(exc).__name__, exc)
            return AIChatResponse(
                status="AI_UNAVAILABLE",
                session_id=session_id,
                language=lang,
                model=self.settings.gemini_model,
                reply=(
                    "The AI assistant is temporarily unavailable. Please use the manual Journey Planner "
                    "to search routes, fares, and timetables directly."
                ),
                fallback_notice="Manual Journey Planner remains fully operational.",
            )
