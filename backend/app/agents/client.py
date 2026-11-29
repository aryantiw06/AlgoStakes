"""Google GenAI Client Wrapper with fast 503 failover."""
import asyncio
import logging
import os
import random
from typing import Any, Optional

from google import genai
from google.genai import types

from backend.app.core.config import get_settings

logger = logging.getLogger("algostakes.agents.client")
settings = get_settings()


def _is_503_unavailable(error: BaseException) -> bool:
    """Identify Gemini's HTTP 503 UNAVAILABLE / high-demand response."""
    code = getattr(error, "code", None)
    status = str(getattr(error, "status", "") or "").upper()
    text = str(error).upper()
    return code == 503 or status == "UNAVAILABLE" and "503" in text or "503 UNAVAILABLE" in text


class GenAIClientFactory:
    """Manages the lifecycle of the google-genai Client."""

    _client: Optional[genai.Client] = None

    @classmethod
    def get_client(cls) -> genai.Client:
        """Returns initialized google-genai client or raises if key missing."""
        api_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            logger.warning("GEMINI_API_KEY is not configured in settings or environment.")

        if cls._client is None:
            # Disable SDK-level repeated backoff. A single short jittered retry
            # plus model failover is handled by generate_with_failover().
            http_options = types.HttpOptions(
                retry_options=types.HttpRetryOptions(
                    attempts=1,
                    http_status_codes=[503],
                )
            )
            cls._client = (
                genai.Client(api_key=api_key, http_options=http_options)
                if api_key
                else genai.Client(http_options=http_options)
            )
        return cls._client


async def generate_with_failover(
    client: Any,
    settings_obj: Any,
    *,
    model: str,
    **request_kwargs: Any,
) -> Any:
    """Generate content with one short 503 retry, then an immediate Flash failover."""
    fallback_model = getattr(settings_obj, "GEMINI_FALLBACK_MODEL", "gemini-2.5-flash-lite")
    min_delay = float(getattr(settings_obj, "GEMINI_503_RETRY_MIN_SECONDS", 1.0))
    max_delay = float(getattr(settings_obj, "GEMINI_503_RETRY_MAX_SECONDS", 1.8))
    if max_delay < min_delay:
        min_delay, max_delay = max_delay, min_delay

    async def _generate(model_name: str) -> Any:
        return await client.aio.models.generate_content(model=model_name, **request_kwargs)

    try:
        return await _generate(model)
    except Exception as first_error:
        if not _is_503_unavailable(first_error):
            raise
        if not fallback_model or fallback_model == model:
            raise

        delay = random.uniform(min_delay, max_delay)
        logger.warning(
            "Gemini model %s returned 503 UNAVAILABLE; retrying once in %.2fs before fallback to %s.",
            model,
            delay,
            fallback_model,
        )
        await asyncio.sleep(delay)

        try:
            return await _generate(model)
        except Exception as retry_error:
            if not _is_503_unavailable(retry_error):
                raise
            logger.warning(
                "Gemini model %s is still unavailable after retry; falling back to %s.",
                model,
                fallback_model,
            )
            return await _generate(fallback_model)
