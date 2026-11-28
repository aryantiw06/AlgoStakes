"""Agent Structured Output Schemas."""
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class AgentRoleEnum(str, Enum):
    TECHNICAL_ANALYST = "TECHNICAL_ANALYST"
    MACRO_SENTIMENT_ANALYST = "MACRO_SENTIMENT_ANALYST"
    QUANT_RISK_ANALYST = "QUANT_RISK_ANALYST"
    ADVERSARIAL_CONTRARIAN = "ADVERSARIAL_CONTRARIAN"


class EvidenceItem(BaseModel):
    source: str = Field(description="Name of the indicator, metric, or event e.g. RSI_14, ATR, EMA_Cross")
    value: str = Field(description="Numerical or qualitative observed value e.g. 58.4, Bearish Divergence")
    interpretation: str = Field(description="Deduction drawn from this evidence")


class AgentProbabilities(BaseModel):
    bullish: float = Field(ge=0.0, le=1.0)
    neutral: float = Field(ge=0.0, le=1.0)
    bearish: float = Field(ge=0.0, le=1.0)


class AgentAnalysisOutput(BaseModel):
    agent_role: AgentRoleEnum
    stance: float = Field(ge=-1.0, le=1.0, description="-1.0 (Strongly Bearish) to +1.0 (Strongly Bullish)")
    probabilities: AgentProbabilities
    confidence: float = Field(ge=0.0, le=1.0)
    thesis: str = Field(description="Core reasoned thesis summarizing stance")
    key_evidence: List[EvidenceItem] = Field(description="Structured supporting evidence items")
    identified_risks: List[str] = Field(description="Identified risks or invalidation conditions")
    contrarian_risk_factor: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Only for Adversarial Contrarian: risk dampener alpha")
    prompt_version: str = "v1.0"
