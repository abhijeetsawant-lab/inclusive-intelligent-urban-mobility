"""Live End-to-End Gemini Function-Calling Test against the REAL operational SQLite database.

Executes the actual Hackathon Demo flow + Hindi & Marathi queries against the
993-stop / 97-shelter database using real Gemini API calls (NO mocks).
Never prints or logs GEMINI_API_KEY.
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
from app.services.gemini_service import GeminiMobilityService  # noqa: E402


def main() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.gemini_api_key:
        print("ERROR: GEMINI_API_KEY is not configured in .env.")
        return 1

    init_db()
    service = GeminiMobilityService(settings=settings)
    results = []

    with SessionLocal() as db:
        # 1. Hackathon Demo Turn 1 (English)
        r1 = service.chat(
            db,
            AIChatRequest(
                message="Find a convenient journey from Mill Corner to University Gate.",
                language="en",
            ),
        )
        results.append(
            {
                "test": "demo_turn_1_en_mill_corner_to_university",
                "status": r1.status,
                "model": r1.model,
                "tools_executed": r1.function_calls_executed,
                "has_gis_context": r1.gis_context is not None,
                "reply": r1.reply,
            }
        )

        # 2. Hackathon Demo Turn 2 (Follow-up in SAME session)
        r2 = service.chat(
            db,
            AIChatRequest(
                message="I am a student. Can you suggest an affordable option?",
                session_id=r1.session_id,
                language="en",
                history=[
                    ChatMessageIn(
                        role="user",
                        content="Find a convenient journey from Mill Corner to University Gate.",
                    ),
                    ChatMessageIn(role="assistant", content=r1.reply),
                ],
            ),
        )
        results.append(
            {
                "test": "demo_turn_2_en_student_followup",
                "status": r2.status,
                "model": r2.model,
                "tools_executed": r2.function_calls_executed,
                "has_gis_context": r2.gis_context is not None,
                "reply": r2.reply,
            }
        )

        # 3. Hindi / Hinglish accessibility query
        r3 = service.chat(
            db,
            AIChatRequest(
                message="Mujhe kam walking wala route chahiye Mill Corner se University Gate.",
                language="hi",
            ),
        )
        results.append(
            {
                "test": "live_hi_minimum_walking",
                "status": r3.status,
                "model": r3.model,
                "tools_executed": r3.function_calls_executed,
                "reply": r3.reply,
            }
        )

        # 4. Marathi query
        r4 = service.chat(
            db,
            AIChatRequest(
                message="मला मिल कॉर्नरवरून विद्यापीठात जाण्यासाठी सोयीचा प्रवास हवा आहे.",
                language="mr",
            ),
        )
        results.append(
            {
                "test": "live_mr_mill_corner_to_university",
                "status": r4.status,
                "model": r4.model,
                "tools_executed": r4.function_calls_executed,
                "reply": r4.reply,
            }
        )

    print(json.dumps(results, indent=2, ensure_ascii=False))
    all_ok = all(item["status"] == "OK" and len(item["tools_executed"]) > 0 for item in results)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
