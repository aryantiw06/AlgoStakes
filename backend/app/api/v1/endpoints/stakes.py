"""Staking API endpoints — all blockchain-state mutations happen on-chain via Pera Wallet.
   The backend only records and verifies; it never holds user private keys.
"""
from __future__ import annotations

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.schemas.staking import (
    STAKING_PLANS,
    ContractInfoResponse,
    StakingAssistantRequest,
    StakingAssistantResponse,
    RecordStakeRequest,
    RecordClaimRequest,
    RecordWithdrawRequest,
    RewardEstimateResponse,
    StakeRecord,
    ClaimRecord,
    StakingPortfolioResponse,
    StakingPlan,
    WalletConnectRequest,
    WalletConnectResponse,
)
from backend.app.services.staking_service import (
    APP_ADDRESS,
    APP_ID,
    estimate_reward,
    get_staking_portfolio,
    record_claim,
    record_stake,
    record_withdrawal,
    upsert_wallet_connection,
)
from backend.app.services.staking_assistant_service import answer_staking_question

logger = logging.getLogger("algostakes.staking_api")
router = APIRouter()


# ---------------------------------------------------------------------------
# Contract & Plans info (public)
# ---------------------------------------------------------------------------

@router.get("/info", response_model=ContractInfoResponse, tags=["Staking"])
async def get_contract_info():
    """Return deployed contract details and available staking plans."""
    if not APP_ID:
        raise HTTPException(status_code=503, detail="Staking contract not yet deployed. Run the deployment script first.")
    return ContractInfoResponse(
        app_id=APP_ID,
        app_address=APP_ADDRESS,
        network="algorand-testnet",
        explorer_url=f"https://testnet.explorer.perawallet.app/application/{APP_ID}",
        plans=STAKING_PLANS,
    )


@router.get("/plans", response_model=List[StakingPlan], tags=["Staking"])
async def list_staking_plans():
    """Return all available staking plans."""
    return STAKING_PLANS


# ---------------------------------------------------------------------------
# Reward estimate (pure, no DB)
# ---------------------------------------------------------------------------

@router.get("/estimate", response_model=RewardEstimateResponse, tags=["Staking"])
async def estimate_staking_reward(
    plan_id: int = Query(..., ge=1, le=3),
    principal_microalgos: int = Query(..., gt=0),
    duration_seconds: int = Query(..., gt=0),
):
    """
    Deterministic reward estimate matching the smart contract formula.
    Use this for UI previews before the user commits a transaction.
    """
    return estimate_reward(plan_id, principal_microalgos, duration_seconds)


# ---------------------------------------------------------------------------
# Wallet connection
# ---------------------------------------------------------------------------

@router.post("/wallet/connect", response_model=WalletConnectResponse, tags=["Staking"])
async def connect_wallet(
    req: WalletConnectRequest,
    db: AsyncSession = Depends(get_db),
):
    """Register or refresh a Pera Wallet connection in the backend."""
    conn = await upsert_wallet_connection(db, req.wallet_address, req.user_identifier)
    return WalletConnectResponse(
        wallet_address=conn.wallet_address,
        network=conn.network,
        is_active=conn.is_active,
        connected_at=conn.connected_at,
    )


# ---------------------------------------------------------------------------
# Stake recording (called after user signs + broadcasts via Pera Wallet)
# ---------------------------------------------------------------------------

@router.post("/stake", response_model=StakeRecord, tags=["Staking"])
async def record_new_stake(
    req: RecordStakeRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Record a stake that was already signed and submitted by the user via Pera Wallet.
    The backend verifies the transaction on Algorand TestNet before recording it.
    Idempotent — repeat calls with the same stake_txid return the existing record.
    """
    try:
        return await record_stake(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Portfolio (read)
# ---------------------------------------------------------------------------

@router.get("/portfolio/{wallet_address}", response_model=StakingPortfolioResponse, tags=["Staking"])
async def get_portfolio(
    wallet_address: str,
    db: AsyncSession = Depends(get_db),
):
    """Return the full staking portfolio for a connected wallet address."""
    return await get_staking_portfolio(db, wallet_address)


@router.get("/stakes/{wallet_address}", response_model=List[StakeRecord], tags=["Staking"])
async def list_stakes(
    wallet_address: str,
    db: AsyncSession = Depends(get_db),
):
    """Return all stake records for a wallet address (active + completed)."""
    portfolio = await get_staking_portfolio(db, wallet_address)
    return portfolio.active_stakes + portfolio.completed_stakes


@router.post("/assistant", response_model=StakingAssistantResponse, tags=["Staking"])
async def staking_assistant(
    req: StakingAssistantRequest,
    db: AsyncSession = Depends(get_db),
):
    """Ask Gemini to explain verified application records; this endpoint cannot execute transactions."""
    try:
        answer, data_as_of = await answer_staking_question(db, req.wallet_address, req.question)
        return StakingAssistantResponse(answer=answer, data_as_of=data_as_of)
    except RuntimeError as exc:
        code = 503 if "not configured" in str(exc) else 502
        raise HTTPException(status_code=code, detail=str(exc))
    except Exception as exc:
        logger.error("Staking assistant request failed: %s", exc)
        upstream_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        status_code = 503 if upstream_code in {429, 503} else 502
        raise HTTPException(status_code=status_code, detail="Staking assistant is temporarily unavailable")


# ---------------------------------------------------------------------------
# Claim & Withdraw recording
# ---------------------------------------------------------------------------

@router.post("/claim", response_model=ClaimRecord, tags=["Staking"])
async def record_reward_claim(
    req: RecordClaimRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Record a reward claim transaction that was signed and broadcast via Pera Wallet.
    Idempotent by claim_txid.
    """
    try:
        return await record_claim(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/withdraw", response_model=StakeRecord, tags=["Staking"])
async def record_withdrawal_request(
    req: RecordWithdrawRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Record a principal withdrawal transaction signed via Pera Wallet.
    Marks the stake as WITHDRAWN in the database.
    """
    try:
        return await record_withdrawal(db, req)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
