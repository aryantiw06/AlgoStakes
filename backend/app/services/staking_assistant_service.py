"""Gemini explanations grounded in deterministic AlgoStakes portfolio records."""
import json
from datetime import datetime, timezone

from google.genai import types
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.timeutil import utc_iso
from backend.app.agents.client import GenAIClientFactory, generate_with_failover
from backend.app.schemas.staking import STAKING_PLANS
from backend.app.services.staking_service import get_staking_portfolio

MAX_HISTORY_ROWS = 25


def _redact(address: str | None) -> str:
    """Keep addresses useful for matching without sending full wallet identifiers."""
    if not address:
        return ""
    if len(address) <= 10:
        return f"{address[:2]}...{address[-2:]}"
    return f"{address[:6]}...{address[-6:]}"


async def answer_staking_question(db: AsyncSession, wallet_address: str, question: str) -> tuple[str, datetime]:
    """Explain deterministic records; never calculate financial figures or transact."""
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        raise RuntimeError("Gemini is not configured")

    portfolio = await get_staking_portfolio(db, wallet_address)
    data_as_of = datetime.now(timezone.utc)

    portfolio_context = portfolio.model_dump(mode="json")
    portfolio_context["wallet_address"] = _redact(portfolio.wallet_address)
    for key in ("completed_stakes", "claim_history", "transaction_history"):
        portfolio_context[key] = portfolio_context[key][:MAX_HISTORY_ROWS]

    context = {
        "portfolio": portfolio_context,
        "plans": [plan.model_dump(mode="json") for plan in STAKING_PLANS],
        "data_as_of_utc": utc_iso(data_as_of),
        "note": "History rows are capped and wallet addresses are partially redacted for privacy.",
    }
    prompt = (
        "Answer the user's question using only the supplied AlgoStakes TestNet portfolio and plan data. "
        "Do not invent balances, transaction confirmations, APY terms, payouts, or chain state. "
        "Clearly label estimated pending rewards as estimates and rewards paid as historical amounts. "
        "If the data does not answer the question, say what is missing. Do not calculate financial figures; "
        "the supplied figures come from deterministic application logic. Never authorize, sign, or execute "
        "transactions, and never ask for a mnemonic or private key. Keep the answer concise.\n\n"
        f"Portfolio data (JSON):\n{json.dumps(context, separators=(',', ':'))}\n\n"
        f"User question:\n{question.strip()}"
    )
    client = GenAIClientFactory.get_client()
    response = await generate_with_failover(
        client,
        settings,
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.2),
    )
    if not response.text or not response.text.strip():
        raise RuntimeError("Gemini returned an empty response")
    return response.text.strip(), data_as_of
