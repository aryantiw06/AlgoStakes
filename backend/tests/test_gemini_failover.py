"""Fast failover when the primary Gemini model is overloaded."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from google.genai.errors import ServerError

from backend.app.agents import base_agent, client as gemini_client
from backend.app.agents.technical_agent import TechnicalAnalystAgent
from backend.app.schemas.agent import AgentAnalysisOutput, AgentRoleEnum


def _unavailable_error() -> ServerError:
    return ServerError(503, {"error": {"status": "UNAVAILABLE", "message": "high demand"}})


def test_sdk_level_503_backoff_is_disabled():
    source = (Path(__file__).resolve().parents[1] / "app/agents/client.py").read_text()
    assert "attempts=1" in source
    assert "http_status_codes=[503]" in source


@pytest.mark.asyncio
async def test_base_agent_retries_503_once_then_uses_flash_fallback(monkeypatch):
    output = AgentAnalysisOutput(
        agent_role=AgentRoleEnum.TECHNICAL_ANALYST,
        stance=0.4,
        probabilities={"bullish": 0.5, "neutral": 0.3, "bearish": 0.2},
        confidence=0.7,
        thesis="Prices held above rising EMA 20.",
        key_evidence=[],
        identified_risks=[],
    )
    generate = AsyncMock(
        side_effect=[
            _unavailable_error(),
            _unavailable_error(),
            SimpleNamespace(text=output.model_dump_json()),
        ]
    )
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))

    monkeypatch.setattr(base_agent.GenAIClientFactory, "get_client", lambda: fake_client)
    monkeypatch.setattr(
        base_agent,
        "settings",
        SimpleNamespace(
            GEMINI_MODEL="primary-flash",
            GEMINI_FALLBACK_MODEL="fallback-flash",
            GEMINI_503_RETRY_MIN_SECONDS=1.0,
            GEMINI_503_RETRY_MAX_SECONDS=1.0,
        ),
    )
    sleep = AsyncMock()
    monkeypatch.setattr(gemini_client.asyncio, "sleep", sleep)

    result = await TechnicalAnalystAgent().analyze({"close_price": 100.0, "symbol": "BTC"})

    assert result.agent_role == AgentRoleEnum.TECHNICAL_ANALYST
    assert result.thesis == output.thesis
    models = [call.kwargs["model"] for call in generate.await_args_list]
    assert models == ["primary-flash", "primary-flash", "fallback-flash"]
    sleep.assert_awaited_once()


@pytest.mark.asyncio
async def test_non_503_errors_are_not_failed_over():
    generate = AsyncMock(side_effect=RuntimeError("bad request"))
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))

    with pytest.raises(RuntimeError, match="bad request"):
        await gemini_client.generate_with_failover(
            fake_client,
            SimpleNamespace(GEMINI_FALLBACK_MODEL="fallback-flash"),
            model="primary-flash",
            contents="hello",
        )

    assert generate.await_count == 1
