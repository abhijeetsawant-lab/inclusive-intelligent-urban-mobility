"""Live Gemini API connectivity diagnostic script (official google-genai SDK).

Security guarantees:
- Reads GEMINI_API_KEY and GEMINI_MODEL strictly via backend environment configuration (.env).
- NEVER prints, logs, returns, or exposes the API key (even inside error messages).
- Makes a real live Gemini API request (no mocks).
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

from app.core.config import get_settings  # noqa: E402


def _sanitize_error(message: str, secret: str) -> str:
    if secret and secret in message:
        return message.replace(secret, "[REDACTED]")
    return message


def run_diagnostic() -> int:
    get_settings.cache_clear()
    settings = get_settings()

    api_key = settings.gemini_api_key.strip()
    model_name = settings.gemini_model.strip()

    report = {
        "env_file_exists": (PROJECT_ROOT / ".env").exists(),
        "backend_env_loaded": False,
        "gemini_api_key_configured": bool(api_key),
        "model_configured": model_name,
        "sdk_initialized": False,
        "model_accessible": False,
        "generation_succeeded": False,
        "response_preview": None,
        "latency_ms": None,
        "error": None,
        "quota_or_access_note": None,
    }

    if not api_key:
        report["error"] = (
            "GEMINI_API_KEY is missing or empty after loading backend settings (.env)."
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    if not model_name:
        report["error"] = "GEMINI_MODEL is empty after loading backend settings (.env)."
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    report["backend_env_loaded"] = True

    try:
        client = genai.Client(api_key=api_key)
        report["sdk_initialized"] = True
    except Exception as exc:
        report["error"] = _sanitize_error(
            f"SDK initialization failed ({type(exc).__name__}): {exc}", api_key
        )
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    # Verify model metadata accessibility + execute ONE real generation request
    start = time.perf_counter()
    try:
        model_info = client.models.get(model=model_name)
        report["model_accessible"] = bool(getattr(model_info, "name", None))
        response = client.models.generate_content(
            model=model_name,
            contents=(
                "In one brief sentence, confirm you are ready to assist commuters "
                "in Chhatrapati Sambhajinagar with inclusive public transit planning."
            ),
            config=types.GenerateContentConfig(
                temperature=0.1,
                max_output_tokens=80,
            ),
        )
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 1)
        text = (response.text or "").strip()

        report["latency_ms"] = elapsed_ms
        if text:
            report["model_accessible"] = True
            report["generation_succeeded"] = True
            report["response_preview"] = text
            report["quota_or_access_note"] = "No quota or access errors encountered."
        else:
            report["model_accessible"] = True
            report["error"] = "Gemini returned an empty response body."
            print(json.dumps(report, indent=2, ensure_ascii=False))
            return 1

    except Exception as exc:
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 1)
        report["latency_ms"] = elapsed_ms
        safe_msg = _sanitize_error(f"{type(exc).__name__}: {exc}", api_key)
        report["error"] = safe_msg
        lower = safe_msg.lower()
        if "429" in lower or "quota" in lower or "resource_exhausted" in lower:
            report["quota_or_access_note"] = "Rate limit or API quota exhausted."
        elif "404" in lower or "not found" in lower:
            report["quota_or_access_note"] = (
                f"Configured model '{model_name}' was not found or is not accessible for this key."
            )
        elif "401" in lower or "403" in lower or "api key" in lower or "permission" in lower:
            report["quota_or_access_note"] = "Authentication or permission error with configured API key."
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 1

    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(run_diagnostic())
