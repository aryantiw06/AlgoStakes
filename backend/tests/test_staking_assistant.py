"""The Gemini portfolio assistant receives deterministic records and cannot act on them."""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from backend.app.schemas.staking import StakingPortfolioResponse
from backend.app.services import staking_assistant_service as assistant


@pytest.mark.asyncio
async def test_assistant_uses_portfolio_context_and_only_returns_explanation(monkeypatch):
    portfolio = StakingPortfolioResponse(
        wallet_address="WALLET",
        app_id=123,
        app_address="APP",
        total_staked_microalgos=2_000_000,
        total_staked_algo=2.0,
        total_claimed_microalgos=0,
        total_claimed_algo=0.0,
        estimated_pending_rewards_microalgos=42,
        estimated_pending_rewards_algo=0.000042,
        active_stakes=[],
        completed_stakes=[],
        claim_history=[],
        transaction_history=[],
    )
    monkeypatch.setattr(assistant, "get_settings", lambda: SimpleNamespace(GEMINI_API_KEY="configured", GEMINI_MODEL="test-model"))
    monkeypatch.setattr(assistant, "get_staking_portfolio", AsyncMock(return_value=portfolio))
    generate = AsyncMock(return_value=SimpleNamespace(text="Your pending reward is an estimate."))
    fake_client = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(assistant.GenAIClientFactory, "get_client", lambda: fake_client)

    answer, as_of = await assistant.answer_staking_question(None, "WALLET", "Explain my rewards")
    assert answer == "Your pending reward is an estimate."
    assert isinstance(as_of, datetime)
    prompt = generate.call_args.kwargs["contents"]
    assert '"estimated_pending_rewards_microalgos":42' in prompt
    assert "Never authorize, sign, or execute" in prompt
