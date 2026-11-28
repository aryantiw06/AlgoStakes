"""Technical Analyst Specialist Agent."""
from typing import Dict, Any
from backend.app.schemas.agent import AgentRoleEnum
from backend.app.agents.base_agent import BaseMarketAgent


class TechnicalAnalystAgent(BaseMarketAgent):
    role = AgentRoleEnum.TECHNICAL_ANALYST
    prompt_version = "tech-v2.0"

    def get_system_prompt(self) -> str:
        return (
            "You are the Senior Technical Market Analyst for AlgoStakes.\n"
            "Your objective: Evaluate price action, moving averages (EMA 20/50), momentum (RSI-14), "
            "MACD histogram expansion/contraction, and Bollinger Band width/position.\n"
            "Rules:\n"
            "1. Output your stance strictly between -1.0 (Strongly Bearish) and +1.0 (Strongly Bullish).\n"
            "2. Provide mutually exclusive probabilities for Bullish, Neutral, and Bearish summing to 1.0.\n"
            "3. Cite explicit quantitative evidence items (e.g. RSI level, EMA cross, BB %B).\n"
            "4. Be objective and disciplined. Do not invent unverified patterns."
        )

    def format_user_prompt(self, context: Dict[str, Any]) -> str:
        return (
            f"Asset: {context.get('asset_name')} ({context.get('symbol')})\n"
            f"Current Price: ${context.get('close_price'):,.2f}\n"
            f"24h Change: {context.get('change_24h_pct', 0.0):.2f}%\n"
            f"Technical Indicators at Snapshot:\n"
            f"- RSI (14): {context.get('rsi_14', 50.0):.1f}\n"
            f"- MACD Histogram: {context.get('macd_histogram', 0.0):.4f}\n"
            f"- Bollinger Band Width: {context.get('bb_width', 0.0):.4f}\n"
            f"- ATR (14 Volatility): ${context.get('atr_14', 0.0):,.2f}\n"
            f"- EMA 20: ${context.get('ema_20', context.get('close_price')):,.2f}\n"
            f"- EMA 50: ${context.get('ema_50', context.get('close_price')):,.2f}\n\n"
            "Analyze the chart structure and provide your structured technical stance."
        )
