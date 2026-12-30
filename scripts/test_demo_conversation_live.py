"""Live 6-Turn Contextual & Multilingual Gemini Conversation Test for DEMO-17.

Executes REAL Gemini API requests (NO mocks) through GeminiMobilityService
against the real 993-stop + DEMO-17 SQLite database. Never logs GEMINI_API_KEY.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.schemas.transport import AIChatRequest, ChatMessageIn  # noqa: E402
from app.services.demo_pilot_service import sync_demo_pilot_from_config  # noqa: E402
from app.services.gemini_service import GeminiMobilityService  # noqa: E402


def main() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.gemini_api_key:
        print("ERROR: GEMINI_API_KEY missing in .env.")
        return 1

    init_db()
    service = GeminiMobilityService(settings=settings)
    transcript = []
    history: list[ChatMessageIn] = []
    session_id = None

    turns = [
        ("turn_1_destination_only", "I want to reach University Gate.", "en"),
        ("turn_2_supply_origin", "Mill Corner.", "en"),
        ("turn_3_next_bus", "When is the next bus?", "en"),
        ("turn_4_fare", "What is the fare?", "en"),
        ("turn_5_marathi_context", "Explain in Marathi.", "en"),
        ("turn_6_hindi_context", "हिंदी में बस की फ्रीक्वेंसी और पहला-आखिरी समय बताइए।", "hi"),
    ]

    with SessionLocal() as db:
        sync_demo_pilot_from_config(db)
        for label, user_msg, lang in turns:
            res = service.chat(
                db,
                AIChatRequest(
                    message=user_msg,
                    session_id=session_id,
                    language=lang,  # type: ignore[arg-type]
                    history=list(history),
                ),
            )
            session_id = res.session_id
            history.append(ChatMessageIn(role="user", content=user_msg))
            history.append(ChatMessageIn(role="assistant", content=res.reply))
            transcript.append(
                {
                    "turn": label,
                    "user": user_msg,
                    "status": res.status,
                    "model": res.model,
                    "tools_executed": res.function_calls_executed,
                    "journeys_returned": len(res.journeys),
                    "reply": res.reply,
                }
            )

    print(json.dumps(transcript, indent=2, ensure_ascii=False))
    passed = all(t["status"] == "OK" for t in transcript) and any(
        "get_pilot_journey" in t["tools_executed"] or "search_journeys" in t["tools_executed"]
        for t in transcript
    ) and any("get_next_bus" in t["tools_executed"] for t in transcript) and any(
        "get_demo_fare" in t["tools_executed"] for t in transcript
    )
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
