"""Delta-Neutral Adaptive Vault API endpoints.

All math is evaluated by ``vault_risk_service``; these endpoints only expose
the shared result. Nothing here signs or submits a transaction.
"""
from __future__ import annotations

import base64
import json
import logging
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from algosdk.v2client import algod

from backend.app.core.config import get_settings
from backend.app.core.database import get_db
from backend.app.schemas.common import ResponseEnvelope
from backend.app.schemas.vault import (
    VaultConstantsResponse,
    VaultDeploymentResponse,
    VaultInfoResponse,
    VaultPreviewResponse,
    VaultSnapshotRecord,
    VaultSnapshotsResponse,
    VaultStateResponse,
)
from backend.app.services.blockchain_service import BlockchainService, NOTE_PREFIX
from backend.app.services.vault_risk_service import (
    ALPHA_HALT,
    BETA_ALGO,
    DELTA_MAX_BASE,
    GROSS_MAX,
    KAPPA_ALPHA,
    KAPPA_DISAGREEMENT,
    REBALANCE_WEIGHT_TOLERANCE,
    SIGMA_TARGET_DAILY,
    W_STAKE_MAX,
    SimulatedPerpsBasisHedgeAdapter,
    build_live_risk_snapshot,
    get_vault_deployment,
    last_committed_risk,
)

logger = logging.getLogger("algostakes.vault_api")
settings = get_settings()
router = APIRouter()


@router.get("/info", response_model=ResponseEnvelope[VaultInfoResponse])
async def vault_info():
    """Return deployment state, governance constants, and hedge venue."""
    return ResponseEnvelope(data=VaultInfoResponse(
        deployment=VaultDeploymentResponse(**get_vault_deployment()),
        constants=VaultConstantsResponse(
            kappa_disagreement=KAPPA_DISAGREEMENT,
            kappa_alpha=KAPPA_ALPHA,
            delta_max_base=DELTA_MAX_BASE,
            gross_max=GROSS_MAX,
            sigma_target_daily=SIGMA_TARGET_DAILY,
            w_stake_max=W_STAKE_MAX,
            beta_algo=BETA_ALGO,
            alpha_halt=ALPHA_HALT,
            rebalance_weight_tolerance=REBALANCE_WEIGHT_TOLERANCE,
        ),
        hedge_venue=SimulatedPerpsBasisHedgeAdapter.VENUE,
        risk_schema_version=settings.VAULT_RISK_SCHEMA_VERSION,
        canonical_schema_version=settings.CANONICAL_RISK_SCHEMA_VERSION,
        canonical_note_prefix=NOTE_PREFIX.decode("utf-8"),
        status="READY",
    ))


@router.get("/preview", response_model=ResponseEnvelope[VaultPreviewResponse])
async def vault_preview(
    asset_id: str = Query(default="bitcoin", min_length=1),
    nav_algo: float = Query(default=0.0, ge=0.0),
    confidence: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    max_prob: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    disagreement: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    contrarian_risk_factor: Optional[float] = Query(default=None, ge=0.0, le=1.0),
    session: AsyncSession = Depends(get_db),
):
    """Live protocol-math preview with canonical payload hash."""
    overrides: Dict[str, float] = {}
    for key, value in (
        ("confidence", confidence),
        ("max_prob", max_prob),
        ("disagreement", disagreement),
        ("contrarian_risk_factor", contrarian_risk_factor),
    ):
        if value is not None:
            overrides[key] = value

    snapshot = await build_live_risk_snapshot(
        session,
        asset_id,
        nav_algo=nav_algo if nav_algo > 0 else None,
        overrides=overrides,
    )
    source = snapshot["canonical_source"]
    canonical_payload, _, canonical_hash = BlockchainService.build_canonical_payload({
        "asset_id": asset_id,
        "baseline_price": source["baseline_price"] or 0.0,
        "direction": source["direction"] or "NEUTRAL",
        "horizon_hours": source["horizon_hours"] or 24,
        "prob_bullish": source["prob_bullish"] or 1 / 3,
        "prob_neutral": source["prob_neutral"] or 1 / 3,
        "prob_bearish": source["prob_bearish"] or 1 / 3,
        "target_timestamp": source["target_timestamp"],
        "confidence_score": snapshot["risk"]["calibrated_confidence"],
        "agent_disagreement_index": snapshot["risk"]["disagreement"],
        "contrarian_risk_factor": snapshot["risk"]["contrarian_risk_factor"],
        "vault_risk": snapshot["risk"],
        "hedge": snapshot["hedge"],
        "vault_app_id": snapshot["vault"]["app_id"],
    })
    return ResponseEnvelope(data=VaultPreviewResponse(
        inputs=snapshot["inputs"],
        risk=snapshot["risk"],
        hedge=snapshot["hedge"],
        rebalance=snapshot["rebalance"],
        vault=snapshot["vault"],
        canonical_payload=canonical_payload,
        canonical_sha256=canonical_hash,
    ))


def _read_onchain_vault_state(app_id: int) -> Optional[Dict[str, Any]]:
    if app_id <= 0:
        return None
    try:
        client = algod.AlgodClient(
            settings.ALGORAND_ALGOD_TOKEN, settings.ALGORAND_ALGOD_ADDRESS
        )
        application = client.application_info(app_id).get("application", {})
        decoded: Dict[str, Any] = {}
        for entry in application.get("global-state", []):
            key = base64.b64decode(entry.get("key", "")).decode("utf-8", "replace")
            value = entry.get("value", {})
            decoded[key] = value.get("uint", value.get("bytes", ""))
        return decoded
    except Exception as exc:
        logger.warning("Could not read vault app %s state: %s", app_id, exc)
        return None


@router.get("/state", response_model=ResponseEnvelope[VaultStateResponse])
async def vault_state(
    asset_id: str = Query(default="bitcoin", min_length=1),
    nav_algo: float = Query(default=0.0, ge=0.0),
    session: AsyncSession = Depends(get_db),
):
    """Return derived vault state; on-chain state is included once deployed."""
    snapshot = await build_live_risk_snapshot(
        session, asset_id, nav_algo=nav_algo if nav_algo > 0 else None
    )
    deployment = snapshot["vault"]
    onchain = _read_onchain_vault_state(deployment["app_id"])
    nav_per_share = float(onchain.get("nav_per_share", 1_000_000)) / 1_000_000.0 if onchain else 1.0
    total_shares = float(onchain.get("total_shares", 0)) / 1_000_000.0 if onchain else 0.0
    return ResponseEnvelope(data=VaultStateResponse(
        deployment=VaultDeploymentResponse(**deployment),
        asset_id=asset_id,
        nav_algo=snapshot["inputs"]["nav_algo"],
        nav_per_share=nav_per_share,
        total_shares=total_shares,
        staking_notional_algo=snapshot["risk"]["staking_notional_algo"],
        hedge_notional_algo=snapshot["risk"]["hedge_notional_algo"],
        delta_net=snapshot["risk"]["delta_net"],
        delta_max=snapshot["risk"]["delta_max"],
        onchain_state=onchain,
        note=(
            "Derived from the shared risk engine; no vault app deployed yet."
            if not deployment["deployed"]
            else "On-chain state read from the deployed vault app."
        ),
    ))


@router.get("/snapshots", response_model=ResponseEnvelope[VaultSnapshotsResponse])
async def vault_snapshots(
    asset_id: str = Query(default="bitcoin", min_length=1),
    limit: int = Query(default=10, ge=1, le=50),
    session: AsyncSession = Depends(get_db),
):
    """Read risk snapshots committed in historical canonical payloads."""
    from sqlalchemy import select, desc
    from backend.app.models.blockchain_record import BlockchainRecord
    from backend.app.models.forecast import Forecast

    stmt = (
        select(BlockchainRecord, Forecast)
        .join(Forecast, BlockchainRecord.forecast_id == Forecast.id)
        .where(Forecast.asset_id == asset_id)
        .order_by(desc(BlockchainRecord.submitted_at))
        .limit(limit)
    )
    result = await session.execute(stmt)
    records: list[VaultSnapshotRecord] = []
    for blockchain_record, forecast in result.all():
        try:
            payload = json.loads(blockchain_record.canonical_payload)
        except Exception:
            continue
        if "rho" not in payload:
            continue
        records.append(VaultSnapshotRecord(
            forecast_id=forecast.id,
            asset_id=asset_id,
            submitted_at=blockchain_record.submitted_at,
            canonical_sha256=blockchain_record.canonical_sha256,
            risk=payload,
        ))
    return ResponseEnvelope(data=VaultSnapshotsResponse(snapshots=records))
