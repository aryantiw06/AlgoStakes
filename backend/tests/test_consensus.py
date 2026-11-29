"""Unit tests for the Calibrated Consensus Engine and Adversarial Risk Dampening."""
import pytest
from backend.app.schemas.agent import (
    AgentAnalysisOutput,
    AgentRoleEnum,
    AgentProbabilities,
    EvidenceItem,
)
from backend.app.schemas.forecast import DirectionEnum
from backend.app.services.consensus_engine import ConsensusEngine


def create_mock_agent(role: AgentRoleEnum, stance: float, bullish: float, neutral: float, bearish: float, alpha: float = None):
    return AgentAnalysisOutput(
        agent_role=role,
        stance=stance,
        probabilities=AgentProbabilities(bullish=bullish, neutral=neutral, bearish=bearish),
        confidence=0.80,
        thesis=f"Thesis for {role.value}",
        key_evidence=[EvidenceItem(source="Metric", value="Value", interpretation="Interpretation")],
        identified_risks=["Risk 1"],
        contrarian_risk_factor=alpha,
        prompt_version="v2.0",
    )


def test_consensus_probabilities_sum_to_one():
    ml_dist = {"bullish": 0.60, "neutral": 0.25, "bearish": 0.15}
    agents = [
        create_mock_agent(AgentRoleEnum.TECHNICAL_ANALYST, 0.7, 0.65, 0.25, 0.10),
        create_mock_agent(AgentRoleEnum.MACRO_SENTIMENT_ANALYST, 0.5, 0.55, 0.30, 0.15),
        create_mock_agent(AgentRoleEnum.QUANT_RISK_ANALYST, 0.2, 0.45, 0.40, 0.15),
        create_mock_agent(AgentRoleEnum.ADVERSARIAL_CONTRARIAN, -0.4, 0.20, 0.35, 0.45, alpha=0.30),
    ]

    consensus = ConsensusEngine.calculate_consensus(
        ml_distribution=ml_dist,
        agent_analyses=agents,
        baseline_price=60000.0,
        horizon_hours=24,
    )

    probs = consensus["probabilities"]
    total = probs.bullish + probs.neutral + probs.bearish
    assert abs(total - 1.0) < 0.001
    assert consensus["direction"] in [DirectionEnum.BULLISH, DirectionEnum.STRONG_BULLISH]
    assert consensus["predicted_price"] > 60000.0


def test_adversarial_penalty_dampens_confidence():
    ml_dist = {"bullish": 0.70, "neutral": 0.20, "bearish": 0.10}
    
    # Run with LOW adversarial risk (alpha = 0.05)
    agents_low_risk = [
        create_mock_agent(AgentRoleEnum.TECHNICAL_ANALYST, 0.8, 0.75, 0.15, 0.10),
        create_mock_agent(AgentRoleEnum.MACRO_SENTIMENT_ANALYST, 0.7, 0.70, 0.20, 0.10),
        create_mock_agent(AgentRoleEnum.QUANT_RISK_ANALYST, 0.6, 0.65, 0.25, 0.10),
        create_mock_agent(AgentRoleEnum.ADVERSARIAL_CONTRARIAN, 0.1, 0.40, 0.40, 0.20, alpha=0.05),
    ]
    res_low = ConsensusEngine.calculate_consensus(ml_dist, agents_low_risk, 60000.0)

    # Run with HIGH adversarial risk (alpha = 0.85)
    agents_high_risk = [
        create_mock_agent(AgentRoleEnum.TECHNICAL_ANALYST, 0.8, 0.75, 0.15, 0.10),
        create_mock_agent(AgentRoleEnum.MACRO_SENTIMENT_ANALYST, 0.7, 0.70, 0.20, 0.10),
        create_mock_agent(AgentRoleEnum.QUANT_RISK_ANALYST, 0.6, 0.65, 0.25, 0.10),
        create_mock_agent(AgentRoleEnum.ADVERSARIAL_CONTRARIAN, -0.9, 0.10, 0.20, 0.70, alpha=0.85),
    ]
    res_high = ConsensusEngine.calculate_consensus(ml_dist, agents_high_risk, 60000.0)

    # High adversarial risk MUST dampen confidence and expand neutral/uncertainty
    assert res_high["confidence_score"] < res_low["confidence_score"]
    assert res_high["probabilities"].neutral > res_low["probabilities"].neutral


def test_neutral_direction_preserves_probability_skew_in_predicted_price():
    consensus = ConsensusEngine.calculate_consensus(
        ml_distribution={"bullish": 0.20, "neutral": 0.70, "bearish": 0.10},
        agent_analyses=[],
        baseline_price=60000.0,
        horizon_hours=24,
    )

    assert consensus["direction"] == DirectionEnum.NEUTRAL
    assert consensus["probabilities"].bullish > consensus["probabilities"].bearish
    assert consensus["predicted_delta_pct"] > 0.0
    assert consensus["predicted_price"] > 60000.0


def test_balanced_bull_bear_skew_has_zero_drift():
    consensus = ConsensusEngine.calculate_consensus(
        ml_distribution={"bullish": 0.15, "neutral": 0.70, "bearish": 0.15},
        agent_analyses=[],
        baseline_price=60000.0,
        horizon_hours=24,
    )

    assert consensus["direction"] == DirectionEnum.NEUTRAL
    assert consensus["predicted_delta_pct"] == 0.0
    assert consensus["predicted_price"] == 60000.0
