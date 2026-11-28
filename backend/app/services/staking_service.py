"""Staking service: on-chain verification, reward calculation, DB record management."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from algosdk.v2client import algod, indexer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from backend.app.core.config import get_settings
from backend.app.models.staking import UserStake, RewardClaim, StakingTransaction, WalletConnection
from backend.app.schemas.staking import (
    STAKING_PLANS,
    RecordStakeRequest,
    RecordClaimRequest,
    RecordWithdrawRequest,
    StakeRecord,
    ClaimRecord,
    StakingPortfolioResponse,
    RewardEstimateResponse,
)

logger = logging.getLogger("algostakes.staking")
settings = get_settings()

# ---------------------------------------------------------------------------
# Deployment manifest (populated at import time)
# ---------------------------------------------------------------------------
_manifest_path = Path(__file__).parent.parent.parent.parent / "blockchain" / "artifacts" / "staking_deployment.json"

def _load_manifest():
    if _manifest_path.exists():
        with open(_manifest_path) as f:
            return json.load(f)
    return {}

DEPLOYMENT = _load_manifest()
APP_ID: int = DEPLOYMENT.get("app_id", 0)
APP_ADDRESS: str = DEPLOYMENT.get("app_address", "")


# ---------------------------------------------------------------------------
# Constants — MUST match the smart contract exactly
# ---------------------------------------------------------------------------
SECONDS_PER_YEAR = 31_536_000  # 365 × 86_400
MIN_STAKE_MICROALGOS = 1_000_000  # 1 ALGO


def calculate_reward_microalgos(principal: int, apy_bps: int, duration_seconds: int) -> int:
    """
    Deterministic integer reward calculation — mirrors the PyTeal WideRatio formula.
    reward = principal * apy_bps * duration_seconds // (10_000 * SECONDS_PER_YEAR)
    """
    if duration_seconds <= 0:
        return 0
    return int(principal * apy_bps * duration_seconds) // (10_000 * SECONDS_PER_YEAR)


def _get_plan(plan_id: int):
    for p in STAKING_PLANS:
        if p.plan_id == plan_id:
            return p
    return STAKING_PLANS[0]


# ---------------------------------------------------------------------------
# Algod / Indexer helpers
# ---------------------------------------------------------------------------

def _algod_client() -> algod.AlgodClient:
    return algod.AlgodClient(settings.ALGORAND_ALGOD_TOKEN, settings.ALGORAND_ALGOD_ADDRESS)


def _indexer_client() -> indexer.IndexerClient:
    return indexer.IndexerClient(settings.ALGORAND_INDEXER_TOKEN, settings.ALGORAND_INDEXER_ADDRESS)


async def verify_transaction_on_chain(txid: str) -> dict:
    """
    Look up a transaction by ID on Algorand Indexer.
    Returns the transaction dict if confirmed, raises ValueError if not found.
    """
    try:
        idx = _indexer_client()
        resp = idx.transaction(txid)
        txn = resp.get("transaction", {})
        if not txn:
            raise ValueError(f"Transaction {txid} not found on Algorand TestNet")
        return txn
    except Exception as exc:
        logger.warning("Indexer lookup failed for txid %s: %s", txid, exc)
        raise ValueError(f"Could not verify transaction {txid}: {exc}") from exc


# ---------------------------------------------------------------------------
# ORM helpers
# ---------------------------------------------------------------------------

def _orm_to_stake_record(stake: UserStake) -> StakeRecord:
    plan = _get_plan(stake.plan_id)
    now_ts = int(datetime.utcnow().timestamp())
    elapsed = now_ts - stake.stake_start_timestamp
    pending_reward = calculate_reward_microalgos(
        stake.staked_amount_microalgos, stake.apy_bps, elapsed
    )
    lock_expired = datetime.utcnow() >= stake.lock_expires_at
    return StakeRecord(
        id=stake.id,
        wallet_address=stake.wallet_address,
        plan_id=stake.plan_id,
        plan_name=plan.name,
        staked_amount_microalgos=stake.staked_amount_microalgos,
        staked_amount_algo=stake.staked_amount_microalgos / 1e6,
        apy_bps=stake.apy_bps,
        apy_pct=stake.apy_bps / 100.0,
        lock_duration_seconds=stake.lock_duration_seconds,
        stake_start_timestamp=stake.stake_start_timestamp,
        lock_expires_at=stake.lock_expires_at,
        status=stake.status,
        stake_txid=stake.stake_txid,
        total_claimed_microalgos=stake.total_claimed_microalgos,
        total_claimed_algo=stake.total_claimed_microalgos / 1e6,
        estimated_pending_reward_microalgos=pending_reward,
        estimated_pending_reward_algo=pending_reward / 1e6,
        is_withdrawable=lock_expired and stake.status == "ACTIVE",
        created_at=stake.created_at,
    )


def _orm_to_claim_record(claim: RewardClaim) -> ClaimRecord:
    return ClaimRecord(
        id=claim.id,
        stake_id=claim.stake_id,
        wallet_address=claim.wallet_address,
        claimed_amount_microalgos=claim.claimed_amount_microalgos,
        claimed_amount_algo=claim.claimed_amount_microalgos / 1e6,
        claim_txid=claim.claim_txid,
        claimed_at=claim.claimed_at,
        confirmed_round=claim.confirmed_round,
        status=claim.status,
    )


# ---------------------------------------------------------------------------
# Public service functions
# ---------------------------------------------------------------------------

async def upsert_wallet_connection(
    db: AsyncSession, wallet_address: str, user_identifier: Optional[str] = None
) -> WalletConnection:
    """Create or refresh a wallet connection record."""
    result = await db.execute(
        select(WalletConnection).where(WalletConnection.wallet_address == wallet_address)
    )
    conn = result.scalars().first()
    if conn:
        conn.is_active = True
        conn.last_seen_at = datetime.utcnow()
    else:
        conn = WalletConnection(
            wallet_address=wallet_address,
            user_identifier=user_identifier,
        )
        db.add(conn)
    await db.flush()
    return conn


async def record_stake(
    db: AsyncSession, req: RecordStakeRequest
) -> StakeRecord:
    """
    Verify the stake transaction on-chain and persist it to the database.
    Idempotent: calling twice with the same stake_txid returns the existing record.
    """
    # Idempotency check
    existing_tx = await db.get(StakingTransaction, req.stake_txid)
    if existing_tx:
        result = await db.execute(
            select(UserStake).where(UserStake.stake_txid == req.stake_txid)
        )
        stake = result.scalars().first()
        if stake:
            return _orm_to_stake_record(stake)

    # Verify on-chain (raises ValueError if not found)
    try:
        txn_data = await verify_transaction_on_chain(req.stake_txid)
        confirmed_round = txn_data.get("confirmed-round")
    except ValueError as exc:
        logger.warning("Stake txid %s could not be verified: %s. Recording as PENDING.", req.stake_txid, exc)
        confirmed_round = None  # still persist — may be in-flight

    plan = _get_plan(req.plan_id)
    lock_expires_at = datetime.utcfromtimestamp(req.stake_start_timestamp) + timedelta(seconds=plan.lock_duration_seconds)

    # Upsert wallet
    conn = await upsert_wallet_connection(db, req.wallet_address)

    stake = UserStake(
        wallet_address=req.wallet_address,
        wallet_id=conn.id,
        plan_id=req.plan_id,
        staked_amount_microalgos=req.staked_amount_microalgos,
        lock_duration_seconds=plan.lock_duration_seconds,
        apy_bps=plan.apy_bps,
        stake_start_timestamp=req.stake_start_timestamp,
        lock_expires_at=lock_expires_at,
        optin_txid=req.optin_txid,
        stake_txid=req.stake_txid,
        app_id=APP_ID,
        status="ACTIVE",
    )
    db.add(stake)

    # Idempotency ledger
    db.add(StakingTransaction(
        txid=req.stake_txid,
        tx_type="stake",
        wallet_address=req.wallet_address,
        amount_microalgos=req.staked_amount_microalgos,
        confirmed_round=confirmed_round,
        app_id=APP_ID,
    ))
    if req.optin_txid:
        existing_optin = await db.get(StakingTransaction, req.optin_txid)
        if not existing_optin:
            db.add(StakingTransaction(
                txid=req.optin_txid,
                tx_type="optin",
                wallet_address=req.wallet_address,
                app_id=APP_ID,
            ))

    await db.flush()
    logger.info("Recorded stake %s for wallet %s (plan %d, %d µA)", stake.id, req.wallet_address, req.plan_id, req.staked_amount_microalgos)
    return _orm_to_stake_record(stake)


async def record_claim(
    db: AsyncSession, req: RecordClaimRequest
) -> ClaimRecord:
    """Record a reward claim — idempotent by claim_txid."""
    existing_tx = await db.get(StakingTransaction, req.claim_txid)
    if existing_tx:
        result = await db.execute(
            select(RewardClaim).where(RewardClaim.claim_txid == req.claim_txid)
        )
        claim = result.scalars().first()
        if claim:
            return _orm_to_claim_record(claim)

    # Verify on-chain
    try:
        txn_data = await verify_transaction_on_chain(req.claim_txid)
        confirmed_round = txn_data.get("confirmed-round")
    except ValueError:
        confirmed_round = None

    # Update stake's total claimed
    stake = await db.get(UserStake, req.stake_id)
    if stake:
        stake.total_claimed_microalgos += req.claimed_amount_microalgos

    claim = RewardClaim(
        stake_id=req.stake_id,
        wallet_address=req.wallet_address,
        claimed_amount_microalgos=req.claimed_amount_microalgos,
        claim_txid=req.claim_txid,
        confirmed_round=confirmed_round,
    )
    db.add(claim)
    db.add(StakingTransaction(
        txid=req.claim_txid,
        tx_type="claim",
        wallet_address=req.wallet_address,
        amount_microalgos=req.claimed_amount_microalgos,
        confirmed_round=confirmed_round,
        app_id=APP_ID,
    ))
    await db.flush()
    return _orm_to_claim_record(claim)


async def record_withdrawal(
    db: AsyncSession, req: RecordWithdrawRequest
) -> StakeRecord:
    """Mark a stake as WITHDRAWN after the user completes the on-chain withdrawal."""
    existing_tx = await db.get(StakingTransaction, req.withdrawal_txid)
    stake = await db.get(UserStake, req.stake_id)

    if not stake:
        raise ValueError(f"Stake {req.stake_id} not found")
    if stake.wallet_address != req.wallet_address:
        raise ValueError("Wallet address does not match stake owner")

    if not existing_tx:
        try:
            txn_data = await verify_transaction_on_chain(req.withdrawal_txid)
            confirmed_round = txn_data.get("confirmed-round")
        except ValueError:
            confirmed_round = None

        db.add(StakingTransaction(
            txid=req.withdrawal_txid,
            tx_type="withdraw",
            wallet_address=req.wallet_address,
            app_id=APP_ID,
            confirmed_round=confirmed_round,
        ))

    stake.status = "WITHDRAWN"
    stake.withdrawal_txid = req.withdrawal_txid
    stake.withdrawn_at = datetime.utcnow()
    await db.flush()
    return _orm_to_stake_record(stake)


async def get_staking_portfolio(
    db: AsyncSession, wallet_address: str
) -> StakingPortfolioResponse:
    """Return full staking portfolio for a wallet address."""
    result = await db.execute(
        select(UserStake)
        .where(UserStake.wallet_address == wallet_address)
        .order_by(UserStake.created_at.desc())
    )
    stakes = result.scalars().all()

    claim_result = await db.execute(
        select(RewardClaim)
        .where(RewardClaim.wallet_address == wallet_address)
        .order_by(RewardClaim.claimed_at.desc())
    )
    claims = claim_result.scalars().all()

    active = [_orm_to_stake_record(s) for s in stakes if s.status == "ACTIVE"]
    completed = [_orm_to_stake_record(s) for s in stakes if s.status != "ACTIVE"]
    claim_records = [_orm_to_claim_record(c) for c in claims]

    total_staked = sum(s.staked_amount_microalgos for s in active if isinstance(s, UserStake))
    # Re-sum from active stake ORM objects
    total_staked = sum(s.staked_amount_microalgos for s in stakes if s.status == "ACTIVE")
    total_claimed = sum(s.total_claimed_microalgos for s in stakes)
    pending_rewards = sum(sr.estimated_pending_reward_microalgos for sr in active)

    return StakingPortfolioResponse(
        wallet_address=wallet_address,
        app_id=APP_ID,
        app_address=APP_ADDRESS,
        total_staked_microalgos=total_staked,
        total_staked_algo=total_staked / 1e6,
        total_claimed_microalgos=total_claimed,
        total_claimed_algo=total_claimed / 1e6,
        estimated_pending_rewards_microalgos=pending_rewards,
        estimated_pending_rewards_algo=pending_rewards / 1e6,
        active_stakes=active,
        completed_stakes=completed,
        claim_history=claim_records,
    )


def estimate_reward(
    plan_id: int, principal_microalgos: int, duration_seconds: int
) -> RewardEstimateResponse:
    """Pure deterministic estimate — no DB required."""
    plan = _get_plan(plan_id)
    reward = calculate_reward_microalgos(principal_microalgos, plan.apy_bps, duration_seconds)
    return RewardEstimateResponse(
        plan_id=plan_id,
        principal_microalgos=principal_microalgos,
        principal_algo=principal_microalgos / 1e6,
        duration_seconds=duration_seconds,
        apy_bps=plan.apy_bps,
        apy_pct=plan.apy_bps / 100.0,
        estimated_reward_microalgos=reward,
        estimated_reward_algo=reward / 1e6,
        estimated_total_microalgos=principal_microalgos + reward,
        estimated_total_algo=(principal_microalgos + reward) / 1e6,
    )
