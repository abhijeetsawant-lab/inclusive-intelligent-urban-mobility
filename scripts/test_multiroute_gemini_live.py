"""Live end-to-end verification of Gemini AI (gemini-3.5-flash-lite)
with the 10-route, 25-stop simulated multi-route SQLite database.

Executes real Google Gemini API calls via GeminiMobilityService (NEVER mocked)
and NEVER prints, logs, or exposes GEMINI_API_KEY.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.schemas.transport import AIChatRequest, ChatMessageIn
from app.services.gemini_service import GeminiMobilityService


def run_live_suite() -> int:
    settings = get_settings()
    if not settings.gemini_api_key:
        print("FAIL: GEMINI_API_KEY is not configured in local .env.")
        return 1

    print(f"Live Gemini Multi-Route E2E Verification — Model: {settings.gemini_model}")
    print("=" * 72)

    svc = GeminiMobilityService(settings=settings)
    db = SessionLocal()

    try:
        # Conversation 1: English multi-turn + Marathi follow-up
        session_1 = "live-multiroute-en-mr"
        history_1: list[ChatMessageIn] = []
        turns_1 = [
            ("EN Journey Lookup", "en", "How can I reach University Gate from Mill Corner?"),
            ("EN Follow-up Fare", "en", "How much will it cost?"),
            ("EN Follow-up Next Bus", "en", "Which bus comes next?"),
            ("MR Contextual Switch", "mr", "Explain in Marathi."),
        ]

        # Conversation 2: Multi-route direct vs transfer + comparison
        session_2 = "live-multiroute-compare"
        history_2: list[ChatMessageIn] = []
        turns_2 = [
            (
                "EN Direct vs Transfer",
                "en",
                "Can I go directly from Mill Corner to CIDCO without changing buses?",
            ),
            ("EN Compare Cheaper", "en", "Which option is cheaper?"),
        ]

        # Conversation 3: Hindi transfer query
        session_3 = "live-multiroute-hi"
        history_3: list[ChatMessageIn] = []
        turns_3 = [
            (
                "HI Transfer Query",
                "hi",
                "मुझे CIDCO से University Gate जाने के लिए बस रूट और किराया बताइए।",
            ),
        ]

        hindi_only = "--hindi-only" in sys.argv
        queue = (
            [(l, session_3, history_3, la, m) for l, la, m in turns_3]
            if hindi_only
            else [
                *[(l, session_1, history_1, la, m) for l, la, m in turns_1],
                *[(l, session_2, history_2, la, m) for l, la, m in turns_2],
                *[(l, session_3, history_3, la, m) for l, la, m in turns_3],
            ]
        )

        all_passed = True
        for label, sid, hist, lang, msg in queue:
            req = AIChatRequest(
                message=msg,
                session_id=sid,
                language=lang,
                history=list(hist),
            )
            res = svc.chat(db, req)
            ok = res.status == "OK" and bool(res.reply.strip())
            if not ok:
                all_passed = False

            preview = res.reply.replace("\n", " ")[:180]
            print(f"\n[{label}] status={res.status} | tools={res.function_calls_executed}")
            print(f"  User : {msg}")
            print(f"  Reply: {preview}...")

            hist.append(ChatMessageIn(role="user", content=msg))
            hist.append(ChatMessageIn(role="assistant", content=res.reply))

        print("\n" + "=" * 72)
        print("RESULT:", "ALL LIVE GEMINI E2E CHECKS PASSED" if all_passed else "SOME CHECKS FAILED")
        return 0 if all_passed else 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(run_live_suite())
