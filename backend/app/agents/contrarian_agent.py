"""Adversarial Contrarian Specialist Agent (Devil's Advocate)."""
from typing import Dict, Any, List
from backend.app.schemas.agent import AgentRoleEnum, AgentAnalysisOutput
from backend.app.agents.base_agent import BaseMarketAgent


class AdversarialContrarianAgent(BaseMarketAgent):
    role = AgentRoleEnum.ADVERSARIAL_CONTRARIAN
    prompt_version = "contrarian-v2.0"

    def get_system_prompt(self) -> str:
        return (
            "You are the Adversarial Contrarian / Devil's Advocate for AlgoStakes.\n"
            "Your MANDATE: Rigorously challenge the dominant consensus formed by the Technical, Macro, "
            "and Risk analysts. You exist to prevent catastrophic losses caused by crowd consensus, "
            "confirmation bias, bull traps, and liquidity sweeps.\n"
            "Rules:\n"
            "1. Scrutinize the preliminary stances and identify the single most probable failure mode.\n"
            "2. Output your stance between -1.0 and +1.0 reflecting your counter-thesis.\n"
            "3. Provide an explicit `contrarian_risk_factor` float between 0.0 (negligible contrarian risk) "
            "and 1.0 (extreme trap / immediate reversal risk).\n"
            "4. Provide three-class probabilities summing to 1.0."
        )

    def format_user_prompt(self, context: Dict[str, Any]) -> str:
        preliminary: List[AgentAnalysisOutput] = context.get("preliminary_analyses", [])
        stances_summary = "\n".join([
            f"- {a.agent_role.value}: Stance={a.stance:.2f}, Confidence={a.confidence:.2f}, Thesis: {a.thesis}"
            for a in preliminary
        ])

        return (
            f"Asset: {context.get('asset_name')} ({context.get('symbol')})\n"
            f"Current Price: ${context.get('close_price'):,.2f}\n"
            f"Preliminary Specialist Consensus:\n{stances_summary}\n\n"
            f"Market Indicators:\n"
            f"- RSI-14: {context.get('rsi_14', 50.0):.1f}\n"
            f"- MACD Hist: {context.get('macd_histogram', 0.0):.4f}\n"
            f"- ATR: ${context.get('atr_14', 0.0):,.2f}\n\n"
            "Challenge this thesis. Identify false breakout risks, liquidity hunts, and assign your contrarian_risk_factor."
        )
