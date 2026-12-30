"""Verify live Gemini API connectivity using official google-genai SDK.

Reads GEMINI_API_KEY and GEMINI_MODEL strictly from local .env / environment.
Performs a genuine API call and verifies structured output generation.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services.gemini_service import GeminiMobilityService  # noqa: E402


def main() -> int:
    settings = get_settings()
    if not settings.gemini_api_key:
        print("ERROR: GEMINI_API_KEY is not set in local .env or environment.")
        print("Create a local .env file from .env.example and set GEMINI_API_KEY and GEMINI_MODEL.")
        return 1

    print(f"Testing live Gemini connectivity with model: {settings.gemini_model}")
    service = GeminiMobilityService(settings=settings)
    health = service.check_live_health()
    print("Health check:", json.dumps(health, indent=2))
    if not health.get("connected"):
        return 1

    init_db()
    with SessionLocal() as db:
        print("\nTesting structured intent extraction (English / Hindi / Marathi)...")
        sample_queries = [
            ("en", "I want to go from Central Bus Stand to University Gate with minimum walking."),
            ("hi", "मुझे स्टेशन से यूनिवर्सिटी जाना है, कम पैदल चलना चाहिए।"),
            ("mr", "मला स्टेशनवरून विद्यापीठात जायचे आहे, आजीसोबत प्रवास आहे."),
        ]
        for lang, q in sample_queries:
            parsed = service.parse_intent(db=db, query=q, language_hint=lang)
            print(f"\n[{lang}] Query: {q}")
            print(json.dumps(parsed.model_dump(), indent=2, ensure_ascii=False))

    print("\nSUCCESS: Live Gemini API verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
