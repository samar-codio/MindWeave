"""Bounded Google Vertex AI adapter; all model output remains untrusted data."""

import json
import logging

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)


class VertexUnavailable(Exception):
    """Vertex AI could not be used; callers should use the offline agent."""


def active_provider():
    if settings.LLM_PROVIDER == "vertex" and settings.GOOGLE_CLOUD_PROJECT:
        return "vertex"
    return "offline"


def generate_json(*, system: str, prompt: str, schema: dict, max_output_tokens: int = 500):
    """Generate one schema-constrained JSON object using Vertex AI and ADC.

    Never pass credentials or model output to the browser. A per-process daily
    cap is a convenience guard; configure a Google Cloud spend cap as well.
    """
    if active_provider() != "vertex":
        raise VertexUnavailable("Vertex AI is not configured.")

    day_key = f"mindweave:vertex-calls:{timezone.localdate().isoformat()}"
    try:
        cache.add(day_key, 0, timeout=60 * 60 * 26)
        calls = cache.incr(day_key)
    except (ValueError, NotImplementedError):
        calls = settings.LLM_DAILY_CALL_LIMIT + 1
    if calls > settings.LLM_DAILY_CALL_LIMIT:
        raise VertexUnavailable("Daily Vertex AI call limit reached.")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(
            vertexai=True,
            project=settings.GOOGLE_CLOUD_PROJECT,
            location=settings.GOOGLE_CLOUD_LOCATION,
            http_options=types.HttpOptions(timeout=settings.LLM_TIMEOUT_SECONDS * 1000, api_version="v1"),
        )
        response = client.models.generate_content(
            model=settings.LLM_MODEL,
            # Gemini 3.x returned non-JSON text when instructions were sent
            # through system_instruction alongside JSON schema mode. Keep the
            # instruction in the user content so schema-constrained output is
            # honored consistently by the selected model.
            contents=f"{system[:4000]}\n\n{prompt[:6000]}",
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_json_schema=schema,
                max_output_tokens=max(64, min(1000, max_output_tokens)),
                thinking_config=types.ThinkingConfig(thinking_level="LOW"),
            ),
        )
        parsed = json.loads(response.text or "")
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object.")
        return parsed
    except Exception as exc:
        # Provider SDK exceptions may carry request/prompt details. Do not echo
        # their messages to the user or logs; keep only safe diagnostic metadata.
        logger.warning(
            "Vertex JSON generation failed (type=%s, code=%s)",
            type(exc).__name__,
            getattr(exc, "code", None),
        )
        raise VertexUnavailable("Vertex AI request failed or returned invalid JSON.") from exc


def generate_audio_json(*, prompt: str, audio: bytes, mime_type: str, schema: dict, max_output_tokens: int = 500):
    """Run bounded audio plus text input through the configured Vertex Gemini model."""
    if active_provider() != "vertex":
        raise VertexUnavailable("Vertex AI is not configured.")
    day_key = f"mindweave:vertex-calls:{timezone.localdate().isoformat()}"
    try:
        cache.add(day_key, 0, timeout=60 * 60 * 26)
        calls = cache.incr(day_key)
    except (ValueError, NotImplementedError):
        calls = settings.LLM_DAILY_CALL_LIMIT + 1
    if calls > settings.LLM_DAILY_CALL_LIMIT:
        raise VertexUnavailable("Daily Vertex AI call limit reached.")
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(vertexai=True, project=settings.GOOGLE_CLOUD_PROJECT, location=settings.GOOGLE_CLOUD_LOCATION, http_options=types.HttpOptions(timeout=settings.LLM_TIMEOUT_SECONDS * 1000, api_version="v1"))
        response = client.models.generate_content(
            model=settings.LLM_MODEL,
            contents=[prompt[:5000], types.Part.from_bytes(data=audio, mime_type=mime_type)],
            config=types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=schema, max_output_tokens=max(64, min(1000, max_output_tokens)), thinking_config=types.ThinkingConfig(thinking_level="LOW")),
        )
        parsed = json.loads(response.text or "")
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object.")
        return parsed
    except Exception as exc:
        logger.warning(
            "Vertex audio generation failed (type=%s, code=%s)",
            type(exc).__name__,
            getattr(exc, "code", None),
        )
        raise VertexUnavailable("Vertex AI audio request failed or returned invalid JSON.") from exc
