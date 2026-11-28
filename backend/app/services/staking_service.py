"""Staking service: on-chain verification, reward calculation, DB record management."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from algosdk.v2client import algod, indexer
import base64
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.config import get_settings
from backend.app.core.timeutil import as_utc, epoch_to_utc_naive, utc_now_naive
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
    StakingTransactionRecord,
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
        if not txn or not txn.get("confirmed-round"):
            raise ValueError(f"Transaction {txid} not found on Algorand TestNet")
        return txn
    except Exception as exc:
        logger.warning("Indexer lookup failed for txid %s: %s", txid, exc)
        raise ValueError(f"Could not verify transaction {txid}: {exc}") from exc


def _confirmed_group(txid: str) -> tuple[dict, list[dict]]:
    """Return a confirmed transaction and its confirmed atomic group from Indexer."""
    txn = _indexer_client().transaction(txid).get("transaction", {})
    if not txn or not txn.get("confirmed-round"):
        raise ValueError("Transaction is not confirmed on Algorand TestNet")
    group_id = txn.get("group")
    if not group_id:
        return txn, [txn]
    # Indexer responses encode the 32-byte group ID as base64 text, while
    # algosdk's IndexerClient expects the raw bytes and encodes them itself.
    # Passing the response string through causes TypeError in the SDK and turns
    # an already-confirmed user transaction into an API 500.
    group_id_bytes = base64.b64decode(group_id) if isinstance(group_id, str) else group_id
    # AlgoNode TestNet's Indexer currently returns HTTP 500 for this group
    # query when a limit parameter is supplied. A group has a bounded small
    # membership, so let the endpoint return the matching members directly.
    group = _indexer_client().search_transactions(group_id=group_id_bytes).get("transactions", [])
    if len(group) < 2 or any(t.get("confirmed-round") != txn.get("confirmed-round") for t in group):
        raise ValueError("Could not verify the complete confirmed transaction group")
    return txn, group


def _args(txn: dict) -> list[bytes]:
    return [base64.b64decode(arg) for arg in txn.get("application-transaction", {}).get("application-args", [])]


def _local_state_uint(txn: dict, wallet: str, key: bytes) -> int:
    """Read an integer set by the confirmed app call from Indexer's state delta."""
    encoded_key = base64.b64encode(key).decode("ascii")
    for account_delta in txn.get("local-state-delta", []):
        if account_delta.get("address") != wallet:
            continue
        for delta in account_delta.get("delta", []):
            value = delta.get("value", {})
            if delta.get("key") == encoded_key and value.get("action") == 2:
                return int(value["uint"])
    raise ValueError(f"Confirmed app call has no integer local-state value for {key.decode('ascii')}")


def _local_state_uint_or(txn: dict, wallet: str, key: bytes, default: int) -> int:
    """Read a state-delta uint with a fallback for legacy transactions."""
    try:
        return _local_state_uint(txn, wallet, key)
    except ValueError:
        return default


def _verified_app_call(txid: str, wallet: str, selector: bytes) -> tuple[dict, list[dict]]:
    txn, group = _confirmed_group(txid)
    app_call = txn.get("application-transaction", {})
    args = _args(txn)
    if (txn.get("sender") != wallet or txn.get("tx-type") != "appl"
            or app_call.get("application-id") != APP_ID or not args or args[0] != selector):
        raise ValueError("Transaction is not the requested staking app call from this wallet")
    return txn, group


def _inner_payment_amount(txn: dict, wallet: str) -> int:
    for inner in txn.get("inner-txns", []):
        payment = inner.get("payment-transaction", {})
        if inner.get("tx-type") == "pay" and payment.get("receiver") == wallet:
            return int(payment.get("amount", 0))
    raise ValueError("Confirmed app call has no matching on-chain payout")


# ---------------------------------------------------------------------------
# ORM helpers
# ---------------------------------------------------------------------------

def _orm_to_stake_record(stake: UserStake) -> StakeRecord:
    plan = _get_plan(stake.plan_id)
    now_ts = int(datetime.now(timezone.utc).timestamp())
    # The contract accrues from `last_claim`, not from the original start time.
    # Partial claims reset that clock; using `start_time` here overstates
    # pending rewards after every claim because of repeated integer flooring.
    last_claim = getattr(stake, "last_claim_timestamp", None) or stake.stake_start_timestamp
    accrued_reward = calculate_reward_microalgos(
        stake.staked_amount_microalgos, stake.apy_bps, max(0, now_ts - last_claim)
    )
    if stake.status == "ACTIVE":
        pending_reward = accrued_reward
    else:
        pending_reward = 0
    # The database stores naive UTC; compare against naive UTC.
    lock_expired = utc_now_naive() >= stake.lock_expires_at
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
        withdrawal_txid=stake.withdrawal_txid,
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
        conn.last_seen_at = utc_now_naive()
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
            if stake.wallet_address != req.wallet_address:
                raise ValueError("Transaction ID belongs to a different wallet")
            return _orm_to_stake_record(stake)
        raise ValueError("Transaction ID has already been processed")

    txn_data, group = _verified_app_call(req.stake_txid, req.wallet_address, b"stake")
    args = _args(txn_data)
    if len(args) != 2 or int.from_bytes(args[1], "big") != req.plan_id:
        raise ValueError("Submitted plan does not match the confirmed contract call")
    plan = _get_plan(req.plan_id)
    payment = next((t for t in group if t.get("tx-type") == "pay"), None)
    if not payment:
        raise ValueError("Stake group has no principal payment")
    payment_data = payment.get("payment-transaction", {})
    if (payment.get("sender") != req.wallet_address
            or payment_data.get("receiver") != APP_ADDRESS
            or int(payment_data.get("amount", 0)) != req.staked_amount_microalgos):
        raise ValueError("Confirmed payment does not match the requested wallet, contract, and amount")
    if req.staked_amount_microalgos < int(plan.min_stake_algo * 1_000_000):
        raise ValueError("Stake amount is below the plan minimum")
    confirmed_round = txn_data.get("confirmed-round")

    optin_data = None
    if req.optin_txid:
        optin_data = await verify_transaction_on_chain(req.optin_txid)
        optin_app = optin_data.get("application-transaction", {})
        if (optin_data.get("sender") != req.wallet_address
                or optin_data.get("tx-type") != "appl"
                or optin_app.get("application-id") != APP_ID
                or optin_app.get("on-completion") != "optin"):
            raise ValueError("Opt-in transaction is not a confirmed opt-in by this wallet for this app")

    # The contract's `start_time` local state is authoritative. Indexer's
    # block round-time can differ by a couple of seconds from the timestamp
    # actually written by Global.latest_timestamp() during execution.
    stake_start_timestamp = _local_state_uint(txn_data, req.wallet_address, b"start_time")
    if stake_start_timestamp <= 0:
        raise ValueError("Confirmed stake transaction has no round timestamp")
    # The contract also writes `last_claim` at stake creation; it equals start_time.
    last_claim_timestamp = _local_state_uint_or(
        txn_data, req.wallet_address, b"last_claim", stake_start_timestamp
    )
    lock_expires_at = epoch_to_utc_naive(stake_start_timestamp) + timedelta(seconds=plan.lock_duration_seconds)

    # Upsert wallet
    conn = await upsert_wallet_connection(db, req.wallet_address)

    stake = UserStake(
        wallet_address=req.wallet_address,
        wallet_id=conn.id,
        plan_id=req.plan_id,
        staked_amount_microalgos=req.staked_amount_microalgos,
        lock_duration_seconds=plan.lock_duration_seconds,
        apy_bps=plan.apy_bps,
        stake_start_timestamp=stake_start_timestamp,
        last_claim_timestamp=last_claim_timestamp,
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
        if existing_optin and (existing_optin.tx_type != "optin" or existing_optin.wallet_address != req.wallet_address):
            raise ValueError("Opt-in transaction ID has already been used")
        if not existing_optin:
            db.add(StakingTransaction(
                txid=req.optin_txid,
                tx_type="optin",
                wallet_address=req.wallet_address,
                confirmed_round=optin_data.get("confirmed-round"),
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
            if claim.wallet_address != req.wallet_address or claim.stake_id != req.stake_id:
                raise ValueError("Transaction ID belongs to a different wallet or stake")
            return _orm_to_claim_record(claim)
        raise ValueError("Transaction ID has already been processed")

    stake = await db.get(UserStake, req.stake_id)
    if not stake or stake.wallet_address != req.wallet_address or stake.status != "ACTIVE":
        raise ValueError("Active stake not found for this wallet")
    txn_data, _ = _verified_app_call(req.claim_txid, req.wallet_address, b"claim")
    if int(txn_data.get("round-time", 0)) < stake.stake_start_timestamp:
        raise ValueError("Claim transaction predates this stake")
    claimed_amount = _inner_payment_amount(txn_data, req.wallet_address)
    if claimed_amount <= 0:
        raise ValueError("Confirmed claim payout must be greater than zero")

    # Reconcile against the authoritative contract clock. The payout must match
    # the integer reward accrued between the previous and new `last_claim`.
    round_time = int(txn_data.get("round-time", 0))
    new_last_claim = _local_state_uint_or(txn_data, req.wallet_address, b"last_claim", round_time)
    previous_last_claim = getattr(stake, "last_claim_timestamp", None)
    if previous_last_claim and new_last_claim > previous_last_claim:
        expected = calculate_reward_microalgos(
            stake.staked_amount_microalgos, stake.apy_bps, new_last_claim - previous_last_claim
        )
        # One microAlgo tolerance covers Indexer round-time rounding.
        if claimed_amount > expected + 1:
            raise ValueError("Claim payout exceeds the reward allowed by the contract clock")
    stake.last_claim_timestamp = new_last_claim

    confirmed_round = txn_data.get("confirmed-round")
    stake.total_claimed_microalgos += claimed_amount

    claim = RewardClaim(
        stake_id=req.stake_id,
        wallet_address=req.wallet_address,
        claimed_amount_microalgos=claimed_amount,
        claim_txid=req.claim_txid,
        confirmed_round=confirmed_round,
    )
    db.add(claim)
    db.add(StakingTransaction(
        txid=req.claim_txid,
        tx_type="claim",
        wallet_address=req.wallet_address,
        amount_microalgos=claimed_amount,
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
    if stake.status == "WITHDRAWN" and stake.withdrawal_txid == req.withdrawal_txid:
        return _orm_to_stake_record(stake)
    if stake.status != "ACTIVE":
        raise ValueError("Stake is already completed")

    if existing_tx and (existing_tx.tx_type != "withdraw" or existing_tx.wallet_address != req.wallet_address):
        raise ValueError("Transaction ID has already been used for another operation")
    txn_data, _ = _verified_app_call(req.withdrawal_txid, req.wallet_address, b"withdraw")
    lock_expires_epoch = int(as_utc(stake.lock_expires_at).timestamp())
    if int(txn_data.get("round-time", 0)) < lock_expires_epoch or int(txn_data.get("round-time", 0)) < stake.stake_start_timestamp:
        raise ValueError("Stake lock period has not expired")
    payout = _inner_payment_amount(txn_data, req.wallet_address)
    if payout < stake.staked_amount_microalgos:
        raise ValueError("Confirmed withdrawal payout is below the recorded principal")
    reward_component = payout - stake.staked_amount_microalgos
    round_time = int(txn_data.get("round-time", 0))
    new_last_claim = _local_state_uint_or(txn_data, req.wallet_address, b"last_claim", round_time)
    previous_last_claim = getattr(stake, "last_claim_timestamp", None)
    if previous_last_claim and new_last_claim > previous_last_claim:
        expected_reward = calculate_reward_microalgos(
            stake.staked_amount_microalgos, stake.apy_bps, new_last_claim - previous_last_claim
        )
    else:
        # Legacy stake recorded before `last_claim` was persisted: the upper
        # bound is the full elapsed reward so no historical payout is rejected.
        expected_reward = calculate_reward_microalgos(
            stake.staked_amount_microalgos, stake.apy_bps,
            max(0, new_last_claim - stake.stake_start_timestamp),
        )
    if reward_component > expected_reward + 1:
        raise ValueError("Withdrawal reward exceeds the reward allowed by the contract clock")
    stake.last_claim_timestamp = new_last_claim
    confirmed_round = txn_data.get("confirmed-round")

    if not existing_tx:

        db.add(StakingTransaction(
            txid=req.withdrawal_txid,
            tx_type="withdraw",
            wallet_address=req.wallet_address,
            app_id=APP_ID,
            confirmed_round=confirmed_round,
        ))

    stake.status = "WITHDRAWN"
    stake.total_claimed_microalgos += payout - stake.staked_amount_microalgos
    stake.withdrawal_txid = req.withdrawal_txid
    stake.withdrawn_at = utc_now_naive()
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

    tx_result = await db.execute(
        select(StakingTransaction)
        .where(StakingTransaction.wallet_address == wallet_address)
        .order_by(StakingTransaction.processed_at.desc())
    )
    transactions = tx_result.scalars().all()
    transaction_records = [
        StakingTransactionRecord(
            txid=tx.txid,
            tx_type=tx.tx_type,
            wallet_address=tx.wallet_address,
            amount_microalgos=tx.amount_microalgos,
            confirmed_round=tx.confirmed_round,
            confirmation_status="CONFIRMED" if tx.confirmed_round else "PENDING",
            processed_at=tx.processed_at,
        )
        for tx in transactions
    ]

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
        transaction_history=transaction_records,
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
