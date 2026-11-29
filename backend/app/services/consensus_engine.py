"""Calibrated Multi-Modal Consensus Engine."""
import logging
import numpy as np
from typing import List, Dict, Any, Tuple
from backend.app.schemas.agent import AgentAnalysisOutput, AgentRoleEnum
from backend.app.schemas.forecast import DirectionEnum, ProbabilityDistribution

logger = logging.getLogger("algostakes.consensus")


class ConsensusEngine:
    """
    Synthesizes Quantitative ML forecasts and 4 Specialist Agent outputs into a calibrated
    three-class probability consensus with explicit adversarial risk adjustment.
    """

    # Ensemble Weights (sum to 1.0)
    WEIGHT_ML = 0.40
    WEIGHT_TECH = 0.25
    WEIGHT_MACRO = 0.20
    WEIGHT_RISK = 0.15

    # A net drift below this fraction of the horizon's typical move is treated
    # as noise, so the direction stays NEUTRAL even when bull/bear are not equal.
    NEUTRAL_DEADBAND_FRACTION = 0.10

    @classmethod
    def calculate_consensus(
        cls,
        ml_distribution: Dict[str, float],
        agent_analyses: List[AgentAnalysisOutput],
        baseline_price: float,
        horizon_hours: int = 24,
    ) -> Dict[str, Any]:
        """
        Executes calibrated consensus algorithm:
        1. Aggregates ML and initial 3 specialist agents.
        2. Measures Agent Disagreement Index (dispersion among stances).
        3. Applies Adversarial Risk Adjustment factor (alpha).
        4. Calibrates final confidence and assigns direction.
        """
        agent_map = {a.agent_role: a for a in agent_analyses}
        tech_agent = agent_map.get(AgentRoleEnum.TECHNICAL_ANALYST)
        macro_agent = agent_map.get(AgentRoleEnum.MACRO_SENTIMENT_ANALYST)
        risk_agent = agent_map.get(AgentRoleEnum.QUANT_RISK_ANALYST)
        contrarian_agent = agent_map.get(AgentRoleEnum.ADVERSARIAL_CONTRARIAN)

        # 1. Base probability aggregation
        raw_prob_bullish = (
            cls.WEIGHT_ML * ml_distribution["bullish"]
            + cls.WEIGHT_TECH * (tech_agent.probabilities.bullish if tech_agent else 0.33)
            + cls.WEIGHT_MACRO * (macro_agent.probabilities.bullish if macro_agent else 0.33)
            + cls.WEIGHT_RISK * (risk_agent.probabilities.bullish if risk_agent else 0.33)
        )
        raw_prob_neutral = (
            cls.WEIGHT_ML * ml_distribution["neutral"]
            + cls.WEIGHT_TECH * (tech_agent.probabilities.neutral if tech_agent else 0.34)
            + cls.WEIGHT_MACRO * (macro_agent.probabilities.neutral if macro_agent else 0.34)
            + cls.WEIGHT_RISK * (risk_agent.probabilities.neutral if risk_agent else 0.34)
        )
        raw_prob_bearish = (
            cls.WEIGHT_ML * ml_distribution["bearish"]
            + cls.WEIGHT_TECH * (tech_agent.probabilities.bearish if tech_agent else 0.33)
            + cls.WEIGHT_MACRO * (macro_agent.probabilities.bearish if macro_agent else 0.33)
            + cls.WEIGHT_RISK * (risk_agent.probabilities.bearish if risk_agent else 0.33)
        )

        # 2. Agent Disagreement Index (Standard Deviation of specialist stances)
        stances = [a.stance for a in agent_analyses if a.agent_role != AgentRoleEnum.ADVERSARIAL_CONTRARIAN]
        disagreement_index = float(np.std(stances)) if len(stances) > 1 else 0.20
        disagreement_index = min(1.0, max(0.0, disagreement_index))

        # 3. Adversarial Risk Adjustment
        alpha = 0.25  # Default baseline
        if contrarian_agent and contrarian_agent.contrarian_risk_factor is not None:
            alpha = contrarian_agent.contrarian_risk_factor
        elif contrarian_agent:
            # Derive alpha from contrarian stance divergence
            alpha = max(0.1, abs(contrarian_agent.stance) * 0.7)
        alpha = min(1.0, max(0.0, float(alpha)))

        # Dampening: If alpha or disagreement is high, transfer conviction into Neutral
        dampener = (alpha * 0.40) + (disagreement_index * 0.30)
        final_bullish = max(0.05, raw_prob_bullish * (1.0 - dampener))
        final_bearish = max(0.05, raw_prob_bearish * (1.0 - dampener))
        final_neutral = 1.0 - (final_bullish + final_bearish)
        if final_neutral < 0.1:
            final_neutral = 0.1
            total = final_bullish + final_bearish + final_neutral
            final_bullish /= total
            final_bearish /= total
            final_neutral /= total

        # 4. Calibrated Confidence
        max_prob = max(final_bullish, final_neutral, final_bearish)
        confidence = float(max_prob * (1.0 - (disagreement_index * 0.25)) * (1.0 - (alpha * 0.30)))
        confidence = round(min(0.95, max(0.15, confidence)), 2)

        # 5. Expected Price Target and Direction
        # Volatility scale for the forecast horizon (24h average crypto move ~ 2.5%).
        horizon_volatility_scale = 2.5 * (horizon_hours / 24.0) ** 0.5
        # Continuous probability-weighted drift: the bull/bear probabilities do not
        # have to be equal for the consensus to remain NEUTRAL within the deadband.
        expected_return_pct = round(float((final_bullish - final_bearish) * horizon_volatility_scale), 2)
        neutral_deadband_pct = round(cls.NEUTRAL_DEADBAND_FRACTION * horizon_volatility_scale, 2)

        if abs(expected_return_pct) <= neutral_deadband_pct:
            direction = DirectionEnum.NEUTRAL
        elif expected_return_pct > 0:
            direction = DirectionEnum.STRONG_BULLISH if final_bullish > 0.65 else DirectionEnum.BULLISH
        else:
            direction = DirectionEnum.STRONG_BEARISH if final_bearish > 0.65 else DirectionEnum.BEARISH

        predicted_delta_pct = expected_return_pct
        expected_move_pct = round(abs(expected_return_pct), 2)
        predicted_price = round(float(baseline_price * (1.0 + (predicted_delta_pct / 100.0))), 2)

        # Summary Thesis Synthesis
        top_agent_thesis = tech_agent.thesis if tech_agent else "Technical signals aligned with trend."
        contrarian_warning = contrarian_agent.thesis if contrarian_agent else "No major contrarian risks."
        summary = (
            f"{direction.value.replace('_', ' ').title()} trajectory ({confidence*100:.0f}% confidence). "
            f"Consensus: {top_agent_thesis} "
            f"Adversarial Risk Alert: {contrarian_warning}"
        )

        return {
            "direction": direction,
            "probabilities": ProbabilityDistribution(
                bullish=round(final_bullish, 4),
                neutral=round(final_neutral, 4),
                bearish=round(final_bearish, 4),
            ),
            "confidence_score": confidence,
            "agent_disagreement_index": round(disagreement_index, 3),
            "contrarian_risk_factor": round(alpha, 3),
            "predicted_price": predicted_price,
            "predicted_delta_pct": predicted_delta_pct,
            "expected_move_pct": expected_move_pct,
            "summary_thesis": summary,
        }
