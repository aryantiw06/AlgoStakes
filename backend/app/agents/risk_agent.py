"""Quantitative Risk Analyst Specialist Agent."""
from typing import Dict, Any
from backend.app.schemas.agent import AgentRoleEnum
from backend.app.agents.base_agent import BaseMarketAgent


class QuantitativeRiskAgent(BaseMarketAgent):
    role = AgentRoleEnum.QUANT_RISK_ANALYST
    prompt_version = "risk-v2.0"

    def get_system_prompt(self) -> str:
        return (
            "You are the Quantitative Risk Analyst for AlgoStakes.\n"
            "Your objective: Evaluate volatility (ATR-14), expected daily price ranges, downside risk, "
            "and identify technical invalidation thresholds.\n"
            "Rules:\n"
            "1. Output your stance strictly between -1.0 (High Risk / Bearish Bias) and +1.0 (Low Risk / Constructive).\n"
            "2. Provide mutually exclusive probabilities for Bullish, Neutral, and Bearish summing to 1.0.\n"
            "3. State exact price invalidation levels based on volatility."
        )

    def format_user_prompt(self, context: Dict[str, Any]) -> str:
        close = context.get("close_price", 100.0)
        atr = context.get("atr_14", close * 0.03)
        return (
            f"Asset: {context.get('asset_name')} ({context.get('symbol')})\n"
            f"Current Price: ${close:,.2f}\n"
            f"ATR (14-period Volatility): ${atr:,.2f} ({(atr / close) * 100:.2f}% of price)\n"
            f"Bollinger Band Width: {context.get('bb_width', 0.0):.4f}\n"
            f"Upper Band: ${context.get('bb_upper', close * 1.05):,.2f}\n"
            f"Lower Band: ${context.get('bb_lower', close * 0.95):,.2f}\n\n"
            "Assess current volatility risk, probability of downside expansion, and trade invalidation thresholds."
        )
