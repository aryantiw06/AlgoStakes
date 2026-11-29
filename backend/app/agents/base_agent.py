"""Base Class for AI Specialist Market Analysts."""
import json
import logging
from typing import Dict, Any
from google.genai import types
from backend.app.core.config import get_settings
from backend.app.core.errors import AgentExecutionError
from backend.app.schemas.agent import AgentAnalysisOutput, AgentRoleEnum
from backend.app.agents.client import GenAIClientFactory, generate_with_failover

logger = logging.getLogger("algostakes.agents.base")
settings = get_settings()


class BaseMarketAgent:
    """Base specialist agent enforcing typed Pydantic structured output."""

    role: AgentRoleEnum
    prompt_version: str = "v1.0"

    def get_system_prompt(self) -> str:
        raise NotImplementedError

    def format_user_prompt(self, context: Dict[str, Any]) -> str:
        raise NotImplementedError

    async def analyze(self, context: Dict[str, Any]) -> AgentAnalysisOutput:
        """Invokes Gemini using google-genai structured JSON output."""
        try:
            client = GenAIClientFactory.get_client()
            system_instruction = self.get_system_prompt()
            user_prompt = self.format_user_prompt(context)

            config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=AgentAnalysisOutput,
                temperature=0.2,  # Low temperature for analytical consistency
            )

            # One short jittered 503 retry, then immediate Flash failover.
            response = await generate_with_failover(
                client,
                settings,
                model=settings.GEMINI_MODEL,
                contents=user_prompt,
                config=config,
            )

            if not response.text:
                raise AgentExecutionError(self.role.value, "Empty response from Gemini API.")

            data = json.loads(response.text)
            output = AgentAnalysisOutput(**data)
            output.prompt_version = self.prompt_version
            return output

        except Exception as e:
            logger.error("Agent [%s] failed during analysis: %s", self.role.value, e)
            raise AgentExecutionError(self.role.value, str(e))
