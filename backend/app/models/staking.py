"""SQLAlchemy ORM models for staking, rewards, and wallet records."""
import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Integer, BigInteger, Float, Boolean,
    DateTime, Text, ForeignKey, UniqueConstraint, Index
)
from sqlalchemy.orm import relationship
from backend.app.core.database import Base
from backend.app.core.timeutil import utc_now_naive


def _uuid():
    return str(uuid.uuid4())


def _now():
    return utc_now_naive()


class WalletConnection(Base):
    """Links an Algorand wallet address to an AlgoStakes session."""
    __tablename__ = "wallet_connections"

    id = Column(String, primary_key=True, default=_uuid)
    wallet_address = Column(String(58), nullable=False, index=True)
    # Optional: link to user identity; NULL = anonymous / session-only
    user_identifier = Column(String, nullable=True, index=True)
    network = Column(String(32), nullable=False, default="algorand-testnet")
    connected_at = Column(DateTime, nullable=False, default=_now)
    last_seen_at = Column(DateTime, nullable=False, default=_now, onupdate=_now)
    is_active = Column(Boolean, nullable=False, default=True)

    stakes = relationship("UserStake", back_populates="wallet", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_wallet_address_active", "wallet_address", "is_active"),
    )


class UserStake(Base):
    """Records a single staking position created by a user wallet."""
    __tablename__ = "user_stakes"

    id = Column(String, primary_key=True, default=_uuid)
    wallet_address = Column(String(58), nullable=False, index=True)
    wallet_id = Column(String, ForeignKey("wallet_connections.id", ondelete="SET NULL"), nullable=True)

    # Plan & amounts (all amounts in microAlgos; 1 ALGO = 1_000_000 microAlgos)
    plan_id = Column(Integer, nullable=False)           # 1, 2, or 3
    staked_amount_microalgos = Column(BigInteger, nullable=False)
    lock_duration_seconds = Column(Integer, nullable=False)
    apy_bps = Column(Integer, nullable=False)           # e.g. 800 = 8.00%

    # Timing
    stake_start_timestamp = Column(Integer, nullable=False)   # UNIX epoch from contract
    lock_expires_at = Column(DateTime, nullable=False)        # local wall-clock for display
    created_at = Column(DateTime, nullable=False, default=_now)

    # On-chain verification
    optin_txid = Column(String(64), nullable=True)            # opt-in app call txid
    stake_txid = Column(String(64), nullable=True, unique=True)  # grouped stake txid
    app_id = Column(Integer, nullable=False)                  # AlgoStakes contract app_id

    # Status management
    status = Column(String(16), nullable=False, default="ACTIVE")
    # Statuses: ACTIVE | WITHDRAWN | FAILED

    total_claimed_microalgos = Column(BigInteger, nullable=False, default=0)
    # UNIX epoch written by the contract on stake/claim/withdraw. Pending
    # rewards must accrue from this value, never from the original start time.
    last_claim_timestamp = Column(Integer, nullable=True)
    withdrawn_at = Column(DateTime, nullable=True)
    withdrawal_txid = Column(String(64), nullable=True)

    wallet = relationship("WalletConnection", back_populates="stakes")
    reward_claims = relationship("RewardClaim", back_populates="stake", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_stake_wallet_status", "wallet_address", "status"),
    )


class RewardClaim(Base):
    """Records each partial reward claim transaction."""
    __tablename__ = "reward_claims"

    id = Column(String, primary_key=True, default=_uuid)
    stake_id = Column(String, ForeignKey("user_stakes.id", ondelete="CASCADE"), nullable=False)
    wallet_address = Column(String(58), nullable=False, index=True)

    # Amount in microAlgos
    claimed_amount_microalgos = Column(BigInteger, nullable=False)
    claim_txid = Column(String(64), nullable=False, unique=True)
    claimed_at = Column(DateTime, nullable=False, default=_now)
    confirmed_round = Column(Integer, nullable=True)
    status = Column(String(16), nullable=False, default="CONFIRMED")

    stake = relationship("UserStake", back_populates="reward_claims")


class StakingTransaction(Base):
    """Idempotency ledger — every Algorand txid ever processed."""
    __tablename__ = "staking_transactions"

    txid = Column(String(64), primary_key=True)
    tx_type = Column(String(32), nullable=False)   # optin | stake | claim | withdraw | fund_pool
    wallet_address = Column(String(58), nullable=False, index=True)
    amount_microalgos = Column(BigInteger, nullable=True)
    confirmed_round = Column(Integer, nullable=True)
    processed_at = Column(DateTime, nullable=False, default=_now)
    app_id = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
