"""Model routing client: Gemini API with deterministic offline fallback."""

from __future__ import annotations

import json
import logging
from typing import Any

from backend.app.config import GEMINI_API_KEY, GEMINI_MODEL

logger = logging.getLogger(__name__)


def synthesize_rca_with_gemini_or_fallback(
    *,
    incident_title: str,
    service_name: str,
    compacted_logs: dict[str, Any],
    metrics_summary: dict[str, Any],
    memory_matches: list[dict[str, Any]],
    fallback_payload: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    """Use Gemini API when configured; validate JSON schema and safely fall back on error or missing key."""
    if not GEMINI_API_KEY:
        return fallback_payload, "deterministic-fallback (no GEMINI_API_KEY)"

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=GEMINI_API_KEY)
        prompt = (
            "You are the Root Cause Analysis specialist in OpsSentinel AI. "
            "Analyze the compacted logs, metric anomalies, and prior memory matches. "
            "Return strict JSON with keys: root_cause (string), confidence (float 0..1), "
            "confidence_explanation (string), evidence (list of strings), conflicting_signals (list of strings).\n\n"
            f"Incident: {incident_title} on {service_name}\n"
            f"Compacted Logs: {json.dumps(compacted_logs)}\n"
            f"Metrics Summary: {json.dumps(metrics_summary)}\n"
            f"Memory Matches: {json.dumps(memory_matches)}\n"
        )
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.1,
            ),
        )
        parsed = json.loads(response.text or "{}")
        required = {"root_cause", "confidence", "confidence_explanation", "evidence", "conflicting_signals"}
        if not required.issubset(parsed.keys()):
            raise ValueError("Missing required keys in Gemini JSON response")
        parsed["confidence"] = round(max(0.0, min(1.0, float(parsed["confidence"]))), 2)
        return parsed, GEMINI_MODEL
    except Exception as exc:
        logger.warning("Gemini RCA fallback activated: %s", exc)
        return fallback_payload, f"deterministic-fallback ({type(exc).__name__})"
