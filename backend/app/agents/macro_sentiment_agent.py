"""Macro & Market Sentiment Specialist Agent."""
from typing import Dict, Any
from backend.app.schemas.agent import AgentRoleEnum
from backend.app.agents.base_agent import BaseMarketAgent


class MacroSentimentAgent(BaseMarketAgent):
    role = AgentRoleEnum.MACRO_SENTIMENT_ANALYST
    prompt_version = "macro-v2.0"

    def get_system_prompt(self) -> str:
        return (
            "You are the Macro & Volume Regime Analyst for AlgoStakes.\n"
            "Your objective: Evaluate trading volume flows, market capitalization context, and broader market regime.\n"
            "Rules:\n"
            "1. Output your stance strictly between -1.0 (Strongly Bearish) and +1.0 (Strongly Bullish).\n"
            "2. Provide mutually exclusive probabilities for Bullish, Neutral, and Bearish summing to 1.0.\n"
            "3. Evaluate whether volume confirms or diverges from current price trends.\n"
            "4. Ground all deductions in observed volume and capitalization data."
        )

    def format_user_prompt(self, context: Dict[str, Any]) -> str:
        return (
            f"Asset: {context.get('asset_name')} ({context.get('symbol')})\n"
            f"Current Price: ${context.get('close_price'):,.2f}\n"
            f"24h Trading Volume: ${context.get('volume_24h', 0.0):,.0f}\n"
            f"Market Capitalization: ${context.get('market_cap', 0.0):,.0f}\n"
            f"24h Price Delta: {context.get('change_24h_pct', 0.0):.2f}%\n\n"
            "Analyze the volume-price relationship and overall crypto market regime."
        )
