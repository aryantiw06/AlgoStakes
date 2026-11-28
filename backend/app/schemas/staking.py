"""Pydantic schemas for staking API request/response contracts."""
from __future__ import annotations
from typing import Optional, List
from pydantic import BaseModel, Field, field_validator
from algosdk import encoding
from backend.app.core.timeutil import UtcDateTime


# ---------------------------------------------------------------------------
# Staking Plans (static config — matches smart contract)
# ---------------------------------------------------------------------------

class StakingPlan(BaseModel):
    plan_id: int
    name: str
    description: str
    apy_bps: int              # basis points; 800 = 8.00%
    apy_pct: float            # human-readable percentage
    lock_duration_seconds: int
    lock_duration_label: str  # "5 min (demo)", "10 min (demo)", etc.
    min_stake_algo: float
    max_stake_algo: Optional[float] = None


STAKING_PLANS: list[StakingPlan] = [
    StakingPlan(
        plan_id=1,
        name="Flex",
        description="Short-term flexible staking — ideal for demos and quick testing.",
        apy_bps=800,
        apy_pct=8.0,
        lock_duration_seconds=300,
        lock_duration_label="5 minutes (demo)",
        min_stake_algo=1.0,
        max_stake_algo=None,
    ),
    StakingPlan(
        plan_id=2,
        name="Growth",
        description="Medium-term growth plan with higher yield.",
        apy_bps=1400,
        apy_pct=14.0,
        lock_duration_seconds=600,
        lock_duration_label="10 minutes (demo)",
        min_stake_algo=1.0,
        max_stake_algo=None,
    ),
    StakingPlan(
        plan_id=3,
        name="Locked",
        description="Long-term locked staking for maximum returns.",
        apy_bps=2200,
        apy_pct=22.0,
        lock_duration_seconds=1800,
        lock_duration_label="30 minutes (demo)",
        min_stake_algo=1.0,
        max_stake_algo=None,
    ),
]


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class RecordStakeRequest(BaseModel):
    """Called by frontend after Pera Wallet signed & broadcast the txns."""
    wallet_address: str = Field(..., min_length=58, max_length=58)
    plan_id: int = Field(..., ge=1, le=3)
    staked_amount_microalgos: int = Field(..., gt=0)
    stake_txid: str = Field(..., min_length=52)
    optin_txid: Optional[str] = None
    stake_start_timestamp: int = Field(..., gt=0)

    @field_validator("wallet_address")
    @classmethod
    def validate_algorand_address(cls, v: str) -> str:
        if not encoding.is_valid_address(v):
            raise ValueError("Invalid Algorand address checksum")
        return v

    @field_validator("stake_txid", "optin_txid")
    @classmethod
    def validate_transaction_ids(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and (len(v) != 52 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in v)):
            raise ValueError("Invalid Algorand transaction ID")
        return v


class RecordClaimRequest(BaseModel):
    wallet_address: str = Field(..., min_length=58, max_length=58)
    stake_id: str
    claim_txid: str = Field(..., min_length=52)
    # Kept for API compatibility; the service ignores it and reads the payout from Indexer.
    claimed_amount_microalgos: Optional[int] = Field(default=None, gt=0)

    @field_validator("wallet_address")
    @classmethod
    def validate_algorand_address(cls, v: str) -> str:
        if not encoding.is_valid_address(v):
            raise ValueError("Invalid Algorand address checksum")
        return v

    @field_validator("claim_txid")
    @classmethod
    def validate_transaction_id(cls, v: str) -> str:
        if len(v) != 52 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in v):
            raise ValueError("Invalid Algorand transaction ID")
        return v


class RecordWithdrawRequest(BaseModel):
    wallet_address: str = Field(..., min_length=58, max_length=58)
    stake_id: str
    withdrawal_txid: str = Field(..., min_length=52)

    @field_validator("wallet_address")
    @classmethod
    def validate_algorand_address(cls, v: str) -> str:
        if not encoding.is_valid_address(v):
            raise ValueError("Invalid Algorand address checksum")
        return v

    @field_validator("withdrawal_txid")
    @classmethod
    def validate_transaction_id(cls, v: str) -> str:
        if len(v) != 52 or any(c not in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in v):
            raise ValueError("Invalid Algorand transaction ID")
        return v


class StakingTransactionRecord(BaseModel):
    txid: str
    tx_type: str
    wallet_address: str
    amount_microalgos: Optional[int]
    confirmed_round: Optional[int]
    confirmation_status: str
    processed_at: UtcDateTime

    model_config = {"from_attributes": True}

class WalletConnectRequest(BaseModel):
    wallet_address: str = Field(..., min_length=58, max_length=58)
    user_identifier: Optional[str] = None

    @field_validator("wallet_address")
    @classmethod
    def validate_algorand_address(cls, v: str) -> str:
        if not encoding.is_valid_address(v):
            raise ValueError("Invalid Algorand address checksum")
        return v


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class StakeRecord(BaseModel):
    id: str
    wallet_address: str
    plan_id: int
    plan_name: str
    staked_amount_microalgos: int
    staked_amount_algo: float
    apy_bps: int
    apy_pct: float
    lock_duration_seconds: int
    stake_start_timestamp: int
    lock_expires_at: UtcDateTime
    status: str
    stake_txid: Optional[str]
    withdrawal_txid: Optional[str]
    total_claimed_microalgos: int
    total_claimed_algo: float
    # Estimated pending reward (deterministic — mirrors contract logic)
    estimated_pending_reward_microalgos: int
    estimated_pending_reward_algo: float
    is_withdrawable: bool
    created_at: UtcDateTime

    model_config = {"from_attributes": True}


class ClaimRecord(BaseModel):
    id: str
    stake_id: str
    wallet_address: str
    claimed_amount_microalgos: int
    claimed_amount_algo: float
    claim_txid: str
    claimed_at: UtcDateTime
    confirmed_round: Optional[int]
    status: str

    model_config = {"from_attributes": True}


class StakingPortfolioResponse(BaseModel):
    wallet_address: str
    app_id: int
    app_address: str
    total_staked_microalgos: int
    total_staked_algo: float
    total_claimed_microalgos: int
    total_claimed_algo: float
    estimated_pending_rewards_microalgos: int
    estimated_pending_rewards_algo: float
    active_stakes: List[StakeRecord]
    completed_stakes: List[StakeRecord]
    claim_history: List[ClaimRecord]
    transaction_history: List[StakingTransactionRecord]


class RewardEstimateResponse(BaseModel):
    plan_id: int
    principal_microalgos: int
    principal_algo: float
    duration_seconds: int
    apy_bps: int
    apy_pct: float
    estimated_reward_microalgos: int
    estimated_reward_algo: float
    estimated_total_microalgos: int
    estimated_total_algo: float


class WalletConnectResponse(BaseModel):
    wallet_address: str
    network: str
    is_active: bool
    connected_at: UtcDateTime


class StakingAssistantRequest(BaseModel):
    wallet_address: str = Field(..., min_length=58, max_length=58)
    question: str = Field(..., min_length=1, max_length=1000)

    @field_validator("wallet_address")
    @classmethod
    def validate_algorand_address(cls, v: str) -> str:
        if not encoding.is_valid_address(v):
            raise ValueError("Invalid Algorand address checksum")
        return v


class StakingAssistantResponse(BaseModel):
    answer: str
    data_as_of: UtcDateTime


class ContractInfoResponse(BaseModel):
    app_id: int
    app_address: str
    network: str
    explorer_url: str
    plans: List[StakingPlan]
