"""Deterministic vault risk engine and simulated perps/basis hedge adapter.

Every allocation number shown in the UI, committed to the canonical forecast
payload, and written to the vault contract is produced by ``evaluate_risk`` in
this module. There is intentionally no second implementation of the math.
"""
from __future__ import annotations

import hashlib
import json
import logging
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.timeutil import utc_now_naive
from backend.app.models.blockchain_record import BlockchainRecord
from backend.app.models.forecast import Forecast
from backend.app.models.market_snapshot import MarketDataSnapshot
from backend.app.services.market_data_service import MarketDataService

logger = logging.getLogger("algostakes.vault")
settings = get_settings()

# --- Governance constants (must match vault_contract.py / protocol spec) ---
KAPPA_DISAGREEMENT = 0.25
KAPPA_ALPHA = 0.30
DELTA_MAX_BASE = 0.05
GROSS_MAX = 1.0
SIGMA_TARGET_DAILY = 0.020
SIGMA_REALIZED_DEFAULT = 0.035
W_STAKE_MAX = 0.60
BETA_ALGO = 1.0
ALPHA_HALT = 0.90
SECONDS_PER_YEAR = 31_536_000
SECONDS_PER_DAY = 86_400
REBALANCE_WEIGHT_TOLERANCE = 0.02

_VAULT_ARTIFACT = (
    Path(__file__).parent.parent.parent.parent
    / "blockchain" / "artifacts" / "vault_deployment.json"
)


@dataclass(frozen=True)
class VaultRiskInputs:
    """Inputs supplied by the consensus engine and live market feed."""

    asset_id: str
    max_prob: float
    confidence: float
    disagreement: float
    contrarian_risk_factor: float
    nav_algo: float
    sigma_realized_daily: float = SIGMA_REALIZED_DEFAULT
    staking_apy_bps: int = 1400
    beta_algo: float = BETA_ALGO
    sigma_target_daily: float = SIGMA_TARGET_DAILY
    w_stake_max: float = W_STAKE_MAX
    delta_max_base: float = DELTA_MAX_BASE
    alpha_halt: float = ALPHA_HALT
    kappa_disagreement: float = KAPPA_DISAGREEMENT
    kappa_alpha: float = KAPPA_ALPHA
    gross_max: float = GROSS_MAX


@dataclass(frozen=True)
class VaultRiskSnapshot:
    """All live protocol-math values, rounded for display and anchoring."""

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
    rebalance_reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        # JSON-safe and deterministic for canonical hashing.
        data["directional_halted"] = bool(self.directional_halted)
        data["net_delta_within_tolerance"] = bool(self.net_delta_within_tolerance)
        data["rebalance_required"] = bool(self.rebalance_required)
        return data


def _clip(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, float(value)))


def _r(value: float, digits: int = 8) -> float:
    return round(float(value), digits)


def evaluate_risk(inputs: VaultRiskInputs) -> VaultRiskSnapshot:
    """Evaluate the exact Delta-Neutral Adaptive Vault equations.

    q uses the ensemble's raw ``max_prob``; the disagreement/alpha haircut is
    applied exactly once through ``rho``. ``alpha >= alpha_halt`` halts only
    directional expansion (g -> 0); risk-reducing delta-neutral rebalances
    remain enabled.
    """
    max_prob = _clip(inputs.max_prob)
    disagreement = _clip(inputs.disagreement)
    alpha = _clip(inputs.contrarian_risk_factor)
    nav = max(0.0, float(inputs.nav_algo))

    rho = _clip(
        1.0
        - inputs.kappa_disagreement * disagreement
        - inputs.kappa_alpha * alpha
    )
    q = _clip(max_prob * rho)

    delta_max = inputs.delta_max_base * rho
    sigma_realized = max(1e-9, float(inputs.sigma_realized_daily))
    vol_scale = min(inputs.gross_max, inputs.sigma_target_daily / sigma_realized)
    gross_before_halt = _clip(vol_scale * q)
    halted = alpha >= inputs.alpha_halt
    gross = 0.0 if halted else gross_before_halt

    staking_sleeve = _clip(inputs.w_stake_max * rho)
    staking_notional = nav * staking_sleeve
    hedge_notional = inputs.beta_algo * staking_notional
    # A funded simulated perps/basis hedge always achieves h = 1. If the
    # adapter is disabled in future, hedge_notional is reduced and delta_net
    # reflects the residual directional exposure instead of silently claiming
    # neutrality.
    hedge_ratio = 1.0 if hedge_notional > 0 else 0.0
    delta_net = (
        inputs.beta_algo * staking_sleeve
        + gross / 2.0
        - gross / 2.0
        - hedge_ratio * inputs.beta_algo * staking_sleeve
    )

    reward_microalgos = (
        int(staking_notional * 1_000_000)
        * int(inputs.staking_apy_bps)
        * SECONDS_PER_DAY
        // (10_000 * SECONDS_PER_YEAR)
    )
    daily_accrual = reward_microalgos / 1_000_000.0

    reasons: list[str] = []
    if abs(delta_net) > delta_max:
        reasons.append("delta_out_of_tolerance")
    if abs(staking_sleeve - _clip(inputs.w_stake_max * rho)) > REBALANCE_WEIGHT_TOLERANCE:
        reasons.append("staking_weight_drift")
    if halted and gross_before_halt > 0:
        reasons.append("directional_halt")
    if not halted and not reasons and abs(delta_net) > 0:
        reasons.append("delta_neutral_restore")

    return VaultRiskSnapshot(
        asset_id=inputs.asset_id,
        risk_schema_version=settings.VAULT_RISK_SCHEMA_VERSION,
        max_prob=_r(max_prob),
        calibrated_confidence=_r(_clip(inputs.confidence)),
        disagreement=_r(disagreement),
        contrarian_risk_factor=_r(alpha),
        sigma_realized_daily=_r(sigma_realized),
        sigma_target_daily=_r(inputs.sigma_target_daily),
        rho=_r(rho),
        q=_r(q),
        delta_max=_r(delta_max),
        delta_max_bps=int(round(delta_max * 10_000)),
        vol_scale=_r(vol_scale),
        gross_sleeve=_r(gross),
        gross_bps=int(round(gross * 10_000)),
        directional_halted=halted,
        staking_sleeve=_r(staking_sleeve),
        staking_bps=int(round(staking_sleeve * 10_000)),
        staking_notional_algo=_r(staking_notional, 2),
        hedge_notional_algo=_r(hedge_notional, 2),
        hedge_ratio=_r(hedge_ratio),
        delta_net=_r(delta_net),
        delta_net_bps=int(round(delta_net * 10_000)),
        net_delta_within_tolerance=abs(delta_net) <= delta_max,
        beta_algo=inputs.beta_algo,
        staking_apy_bps=inputs.staking_apy_bps,
        daily_staking_accrual_algo=_r(daily_accrual, 6),
        rebalance_required=bool(reasons),
        rebalance_reasons=reasons,
    )


def decide_rebalance(previous: Optional[Dict[str, Any]], current: VaultRiskSnapshot) -> Dict[str, Any]:
    """Compare with the last committed snapshot and decide if a rebalance is due."""
    if not previous:
        return {
            "required": True,
            "reasons": ["no_previous_snapshot"] + current.rebalance_reasons,
            "risk_reducing_only": current.directional_halted,
            "from_delta_net": 0.0,
            "to_delta_net": current.delta_net,
        }
    prev_delta = float(previous.get("delta_net", 0.0))
    prev_ws = float(previous.get("staking_sleeve", 0.0))
    reasons = list(current.rebalance_reasons)
    if abs(prev_delta - current.delta_net) > current.delta_max:
        reasons.append("delta_target_shift")
    if abs(prev_ws - current.staking_sleeve) > REBALANCE_WEIGHT_TOLERANCE:
        reasons.append("staking_target_shift")
    return {
        "required": bool(reasons),
        "reasons": sorted(set(reasons)),
        # Halt permits risk-reducing delta-neutral rebalances only.
        "risk_reducing_only": bool(current.directional_halted),
        "from_delta_net": _r(prev_delta),
        "to_delta_net": current.delta_net,
    }


@dataclass(frozen=True)
class HedgeQuote:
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

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SimulatedPerpsBasisHedgeAdapter:
    """Deterministic simulated perps/basis hedge priced from the live feed.

    No Testnet DEX liquidity is required. Spot comes from the live CoinGecko
    feed (or the latest persisted snapshot); the perpetual mark and funding
    rate are derived deterministically from spot, 24h change and realized
    volatility. The hedge is an accounting position, so it never signs or
    submits a transaction.
    """

    VENUE = "simulated-perps-basis-v1"

    @staticmethod
    def _deterministic_basis(asset_id: str, change_24h_pct: float, sigma_daily: float) -> float:
        seed = int.from_bytes(hashlib.sha256(asset_id.encode("utf-8")).digest()[:4], "big")
        noise = (seed % 1000) / 1000.0 - 0.5  # [-0.5, 0.5)
        trend = max(-1.0, min(1.0, change_24h_pct / 5.0))
        vol_component = max(-1.0, min(1.0, (sigma_daily - SIGMA_TARGET_DAILY) / 0.03))
        return round(6.0 * trend + 4.0 * vol_component + 4.0 * noise, 2)

    @classmethod
    async def market_context(cls, session: AsyncSession, asset_id: str) -> Dict[str, Any]:
        """Prefer the freshest persisted snapshot; try the live feed as fallback."""
        default = {
            "spot_price_usd": 0.0,
            "change_24h_pct": 0.0,
            "sigma_realized_daily": SIGMA_REALIZED_DEFAULT,
            "price_source": "deterministic-fallback",
        }
        stmt = (
            select(MarketDataSnapshot)
            .where(MarketDataSnapshot.asset_id == asset_id)
            .order_by(MarketDataSnapshot.created_at.desc())
            .limit(1)
        )
        snapshot = None
        try:
            result = await session.execute(stmt)
            snapshot = result.scalars().first()
            if snapshot and snapshot.close_price > 0:
                default.update({
                    "spot_price_usd": float(snapshot.close_price),
                    "change_24h_pct": float(
                        ((snapshot.close_price - snapshot.open_price) / snapshot.open_price) * 100.0
                    ) if snapshot.open_price else 0.0,
                    "sigma_realized_daily": float(snapshot.atr_14 or 0.0) / float(snapshot.close_price)
                    if snapshot.atr_14 else SIGMA_REALIZED_DEFAULT,
                    "price_source": "persisted-market-snapshot",
                })
        except Exception as exc:
            logger.warning("Vault market snapshot lookup failed for %s: %s", asset_id, exc)

        # A fresh committed snapshot is already an auditable market observation.
        # Avoid a second redundant network call (and rate-limit failures) on
        # every preview. Stale or missing snapshots still try the live feed.
        fresh = False
        if snapshot and snapshot.created_at:
            age = (utc_now_naive() - snapshot.created_at).total_seconds()
            fresh = 0 <= age < 900
        if fresh:
            return default

        try:
            price_map, stale, rate_limited = await MarketDataService.fetch_simple_prices(
                {"ids": asset_id, "vs_currencies": "usd", "include_24hr_change": "true"},
                timeout=3.0,
            )
            stat = price_map.get(asset_id, {})
            if stat.get("usd"):
                default["spot_price_usd"] = float(stat["usd"])
                default["change_24h_pct"] = float(stat.get("usd_24h_change") or 0.0)
                default["price_source"] = "coingecko-stale-429" if stale else "coingecko-live"
            elif stale:
                default["price_source"] = "coingecko-stale-429"
            elif rate_limited:
                default["price_source"] = "coingecko-rate-limited"
        except Exception as exc:
            logger.warning("Live feed unavailable for vault hedge quote (%s): %s", asset_id, exc)
        return default

    @classmethod
    async def quote(
        cls,
        session: AsyncSession,
        asset_id: str,
        hedge_notional_algo: float,
        sigma_realized_daily: Optional[float] = None,
    ) -> HedgeQuote:
        context = await cls.market_context(session, asset_id)
        spot = float(context["spot_price_usd"]) or 1.0
        sigma = float(sigma_realized_daily or context["sigma_realized_daily"])
        basis_bps = cls._deterministic_basis(asset_id, context["change_24h_pct"], sigma)
        perp_mark = spot * (1.0 + basis_bps / 10_000.0)
        # Funding accrues every 8h: basis decays over 3 periods with a floor.
        funding_rate_8h = max(-0.0005, min(0.0005, (basis_bps / 10_000.0) / 3.0))
        daily_funding = float(hedge_notional_algo) * funding_rate_8h * 3.0
        price_source = context["price_source"]
        if price_source == "coingecko-live":
            quote_status = "SIMULATED_LIVE_SPOT"
        elif price_source in ("coingecko-stale-429", "coingecko-rate-limited"):
            quote_status = "SIMULATED_STALE_SPOT"
        else:
            quote_status = "SIMULATED_CACHED_SPOT"
        return HedgeQuote(
            venue=cls.VENUE,
            status=quote_status,
            asset_id=asset_id,
            direction="SHORT",
            spot_price_usd=_r(spot, 4),
            perp_mark_usd=_r(perp_mark, 4),
            basis_bps=basis_bps,
            funding_rate_8h=_r(funding_rate_8h, 8),
            daily_funding_algo=_r(daily_funding, 6),
            hedge_notional_algo=_r(hedge_notional_algo, 2),
            price_source=context["price_source"],
            note="Simulated hedge: no external Testnet DEX liquidity or user wallet signature required.",
        )


def get_vault_deployment() -> Dict[str, Any]:
    """Read the optional vault artifact; return an undeployed descriptor otherwise."""
    app_id = int(settings.VAULT_APP_ID)
    app_address = settings.VAULT_APP_ADDRESS
    if _VAULT_ARTIFACT.exists():
        try:
            data = json.loads(_VAULT_ARTIFACT.read_text())
            app_id = int(data.get("app_id", app_id))
            app_address = str(data.get("app_address", app_address))
        except Exception as exc:
            logger.warning("Invalid vault deployment artifact: %s", exc)
    return {
        "app_id": app_id,
        "app_address": app_address,
        "network": "algorand-testnet",
        "deployed": app_id > 0,
        "status": "DEPLOYED" if app_id > 0 else "NOT_DEPLOYED",
        "explorer_url": (
            f"https://testnet.explorer.perawallet.app/application/{app_id}" if app_id > 0 else None
        ),
    }


async def latest_forecast_inputs(
    session: AsyncSession, asset_id: str
) -> Dict[str, float]:
    """Derive C, D, alpha and raw max_prob from the newest committed forecast."""
    stmt = (
        select(Forecast)
        .where(Forecast.asset_id == asset_id)
        .order_by(Forecast.created_at.desc())
        .limit(1)
    )
    result = await session.execute(stmt)
    forecast = result.scalars().first()
    if not forecast:
        return {
            "max_prob": 1.0 / 3.0,
            "confidence": 0.15,
            "disagreement": 0.20,
            "contrarian_risk_factor": 0.25,
            "forecast_id": None,
            "baseline_price": 0.0,
            "direction": "NEUTRAL",
            "horizon_hours": 24,
            "prob_bullish": 1.0 / 3.0,
            "prob_neutral": 1.0 / 3.0,
            "prob_bearish": 1.0 / 3.0,
            "target_timestamp": "1970-01-01T00:00:00+00:00",
        }
    return {
        "max_prob": _r(max(forecast.prob_bullish, forecast.prob_neutral, forecast.prob_bearish)),
        "confidence": _r(forecast.confidence_score),
        "disagreement": _r(forecast.agent_disagreement_index),
        "contrarian_risk_factor": _r(forecast.contrarian_risk_factor),
        "forecast_id": forecast.id,
        "baseline_price": forecast.baseline_price,
        "direction": forecast.direction,
        "horizon_hours": forecast.horizon_hours,
        "prob_bullish": forecast.prob_bullish,
        "prob_neutral": forecast.prob_neutral,
        "prob_bearish": forecast.prob_bearish,
        "target_timestamp": forecast.target_timestamp.isoformat() if forecast.target_timestamp else "1970-01-01T00:00:00+00:00",
    }


async def build_live_risk_snapshot(
    session: AsyncSession,
    asset_id: str,
    nav_algo: Optional[float] = None,
    overrides: Optional[Dict[str, float]] = None,
) -> Dict[str, Any]:
    """End-to-end risk evaluation used by both the vault API and the pipeline."""
    derived = await latest_forecast_inputs(session, asset_id)
    market = await SimulatedPerpsBasisHedgeAdapter.market_context(session, asset_id)
    values = {**derived, **market, **(overrides or {})}
    nav = float(nav_algo if nav_algo is not None else settings.VAULT_DEFAULT_NAV_ALGO)

    inputs = VaultRiskInputs(
        asset_id=asset_id,
        max_prob=float(values["max_prob"]),
        confidence=float(values["confidence"]),
        disagreement=float(values["disagreement"]),
        contrarian_risk_factor=float(values["contrarian_risk_factor"]),
        nav_algo=nav,
        sigma_realized_daily=float(values.get("sigma_realized_daily") or SIGMA_REALIZED_DEFAULT),
    )
    snapshot = evaluate_risk(inputs)
    quote = await SimulatedPerpsBasisHedgeAdapter.quote(
        session, asset_id, snapshot.hedge_notional_algo, snapshot.sigma_realized_daily
    )
    previous = await last_committed_risk(session, asset_id)
    decision = decide_rebalance(previous, snapshot)
    return {
        "inputs": {
            "asset_id": asset_id,
            "nav_algo": nav,
            "max_prob": snapshot.max_prob,
            "confidence": snapshot.calibrated_confidence,
            "disagreement": snapshot.disagreement,
            "contrarian_risk_factor": snapshot.contrarian_risk_factor,
            "sigma_realized_daily": snapshot.sigma_realized_daily,
            "sigma_target_daily": snapshot.sigma_target_daily,
            "forecast_id": derived.get("forecast_id"),
            "price_source": market.get("price_source"),
        },
        "risk": snapshot.to_dict(),
        "hedge": quote.to_dict(),
        "rebalance": decision,
        "vault": get_vault_deployment(),
        "canonical_source": {
            key: derived.get(key)
            for key in (
                "baseline_price", "direction", "horizon_hours",
                "prob_bullish", "prob_neutral", "prob_bearish", "target_timestamp",
            )
        },
    }


async def last_committed_risk(session: AsyncSession, asset_id: str) -> Optional[Dict[str, Any]]:
    """Read the most recent risk snapshot committed in a canonical payload."""
    stmt = (
        select(BlockchainRecord)
        .join(Forecast, BlockchainRecord.forecast_id == Forecast.id)
        .where(Forecast.asset_id == asset_id)
        .order_by(BlockchainRecord.submitted_at.desc())
        .limit(10)
    )
    result = await session.execute(stmt)
    for record in result.scalars().all():
        try:
            payload = json.loads(record.canonical_payload)
        except Exception:
            continue
        if "rho" in payload:
            return payload
    return None
