"""Google GenAI Client Wrapper for Specialist Agents."""
import os
import logging
from typing import Optional
from google import genai
from backend.app.core.config import get_settings

logger = logging.getLogger("algostakes.agents.client")
settings = get_settings()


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
            # google-genai client accepts api_key directly
            cls._client = genai.Client(api_key=api_key) if api_key else genai.Client()
        return cls._client
