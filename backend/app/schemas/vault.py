"""API schemas for the Delta-Neutral Adaptive Vault protocol."""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel

from backend.app.core.timeutil import UtcDateTime


class VaultDeploymentResponse(BaseModel):
    app_id: int
    app_address: str
    network: str
    deployed: bool
    status: str
    explorer_url: Optional[str] = None


class VaultConstantsResponse(BaseModel):
    kappa_disagreement: float
    kappa_alpha: float
    delta_max_base: float
    gross_max: float
    sigma_target_daily: float
    w_stake_max: float
    beta_algo: float
    alpha_halt: float
    rebalance_weight_tolerance: float


class VaultInfoResponse(BaseModel):
    deployment: VaultDeploymentResponse
    constants: VaultConstantsResponse
    hedge_venue: str
    risk_schema_version: str
    canonical_schema_version: str
    canonical_note_prefix: str
    status: str


class VaultRiskResponse(BaseModel):
    asset_id: str
    risk_schema_version: str
    max_prob: float
    calibrated_confidence: float
    disagreement: float
    contrarian_risk_factor: float
    sigma_realized_daily: float
    sigma_target_daily: float
    rho: float
    q: float
    delta_max: float
    delta_max_bps: int
    vol_scale: float
    gross_sleeve: float
    gross_bps: int
    directional_halted: bool
    staking_sleeve: float
    staking_bps: int
    staking_notional_algo: float
    hedge_notional_algo: float
    hedge_ratio: float
    delta_net: float
    delta_net_bps: int
    net_delta_within_tolerance: bool
    beta_algo: float
    staking_apy_bps: int
    daily_staking_accrual_algo: float
    rebalance_required: bool
    rebalance_reasons: List[str]


class HedgeQuoteResponse(BaseModel):
    venue: str
    status: str
    asset_id: str
    direction: str
    spot_price_usd: float
    perp_mark_usd: float
    basis_bps: float
    funding_rate_8h: float
    daily_funding_algo: float
    hedge_notional_algo: float
    price_source: str
    note: str


class RebalanceDecisionResponse(BaseModel):
    required: bool
    reasons: List[str]
    risk_reducing_only: bool
    from_delta_net: float
    to_delta_net: float


class VaultPreviewResponse(BaseModel):
    inputs: Dict[str, Any]
    risk: VaultRiskResponse
    hedge: HedgeQuoteResponse
    rebalance: RebalanceDecisionResponse
    vault: VaultDeploymentResponse
    canonical_payload: Dict[str, Any]
    canonical_sha256: str


class VaultStateResponse(BaseModel):
    deployment: VaultDeploymentResponse
    asset_id: str
    nav_algo: float
    nav_per_share: float
    total_shares: float
    staking_notional_algo: float
    hedge_notional_algo: float
    delta_net: float
    delta_max: float
    onchain_state: Optional[Dict[str, Any]] = None
    note: str


class VaultSnapshotRecord(BaseModel):
    forecast_id: str
    asset_id: str
    submitted_at: UtcDateTime
    canonical_sha256: str
    risk: Dict[str, Any]


class VaultSnapshotsResponse(BaseModel):
    snapshots: List[VaultSnapshotRecord]
