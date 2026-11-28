"""Blockchain Verification Schemas."""
from pydantic import BaseModel
from typing import Optional, Dict


class VerificationCheckStatus(BaseModel):
    local_canonical_hash_match: bool
    onchain_note_hash_match: bool
    timestamp_precedes_target: bool


class OnChainRecordDetails(BaseModel):
    network: str = "algorand-testnet"
    tx_id: str
    confirmed_round: int
    note_prefix: str
    note_hash: str
    explorer_url: str


class ForecastVerificationResponse(BaseModel):
    forecast_id: str
    verified: bool
    checks: VerificationCheckStatus
    canonical_sha256: str
    onchain_record: Optional[OnChainRecordDetails] = None
    canonical_payload: str
    verification_status: Optional[str] = None
    error_details: Optional[str] = None
