"""Forecast Retrieval Endpoints."""
import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.models.forecast import Forecast
from backend.app.schemas.common import ResponseEnvelope
from backend.app.schemas.forecast import (
    ForecastResponse, ProbabilityDistribution, BlockchainVerificationSummary,
    MLInferenceSummary
)
from backend.app.schemas.agent import AgentAnalysisOutput, AgentProbabilities, EvidenceItem

router = APIRouter()


def _format_forecast_response(forecast: Forecast) -> ForecastResponse:
    agent_outputs = []
    for a in forecast.agent_analyses:
        evidence_list = []
        try:
            ev_data = json.loads(a.key_evidence_json)
            evidence_list = [EvidenceItem(**item) for item in ev_data]
        except Exception:
            pass

        risks_list = []
        try:
            risks_list = json.loads(a.identified_risks_json)
        except Exception:
            pass

        agent_outputs.append(
            AgentAnalysisOutput(
                agent_role=a.agent_role,
                stance=a.stance_score,
                probabilities=AgentProbabilities(
                    bullish=a.prob_bullish,
                    neutral=a.prob_neutral,
                    bearish=a.prob_bearish,
                ),
                confidence=a.confidence,
                thesis=a.thesis,
                key_evidence=evidence_list,
                identified_risks=risks_list,
                prompt_version=a.prompt_version,
            )
        )

    # ML Inference summary
    ml_info = {}
    try:
        ml_info = json.loads(forecast.ml_inference_json)
    except Exception:
        pass

    # Blockchain summary
    b_record = forecast.blockchain_record
    blockchain_summary = BlockchainVerificationSummary(
        network="algorand-testnet",
        status=b_record.verification_status if b_record else "PENDING",
        tx_id=b_record.tx_id if b_record else None,
        block_round=b_record.block_round if b_record else None,
        fee_algo=b_record.network_fee_algo if b_record else 0.001,
        canonical_sha256=b_record.canonical_sha256 if b_record else "",
        explorer_url=f"https://testnet.explorer.perawallet.app/tx/{b_record.tx_id}" if b_record and b_record.tx_id else None,
        failure_reason=b_record.failure_reason if b_record else None,
    )

    return ForecastResponse(
        forecast_id=forecast.id,
        asset_id=forecast.asset_id,
        symbol=forecast.asset.symbol if forecast.asset else forecast.asset_id[:4].upper(),
        created_at=forecast.created_at,
        spot_timestamp=getattr(forecast, "spot_timestamp", None),
        target_timestamp=forecast.target_timestamp,
        horizon_hours=forecast.horizon_hours,
        baseline_price=forecast.baseline_price,
        predicted_price=forecast.predicted_price,
        predicted_delta_pct=forecast.predicted_delta_pct,
        expected_move_pct=getattr(forecast, "expected_move_pct", 0.0),
        direction=forecast.direction,
        probabilities=ProbabilityDistribution(
            bullish=forecast.prob_bullish,
            neutral=forecast.prob_neutral,
            bearish=forecast.prob_bearish,
        ),
        confidence_score=forecast.confidence_score,
        agent_disagreement_index=forecast.agent_disagreement_index,
        contrarian_risk_factor=forecast.contrarian_risk_factor,
        summary_thesis=forecast.summary_thesis,
        model_version=forecast.model_version,
        schema_version=forecast.schema_version,
        ml_inference=MLInferenceSummary(
            probabilities=ProbabilityDistribution(
                bullish=forecast.prob_bullish,
                neutral=forecast.prob_neutral,
                bearish=forecast.prob_bearish,
            ),
            calibration_method="isotonic_out_of_fold",
            top_signals=ml_info.get("top_signals", []),
        ),
        agent_deliberations=agent_outputs,
        blockchain=blockchain_summary,
    )


@router.get("/latest/{asset_id}", response_model=ResponseEnvelope[ForecastResponse])
async def get_latest_forecast(
    asset_id: str,
    session: AsyncSession = Depends(get_db),
):
    """Retrieve the most recent forecast for an asset."""
    stmt = (
        select(Forecast)
        .where(Forecast.asset_id == asset_id)
        .options(
            selectinload(Forecast.asset),
            selectinload(Forecast.agent_analyses),
            selectinload(Forecast.blockchain_record),
        )
        .order_by(Forecast.created_at.desc())
        .limit(1)
    )
    res = await session.execute(stmt)
    forecast = res.scalars().first()
    if not forecast:
        raise HTTPException(status_code=404, detail=f"No forecast found for asset '{asset_id}'.")

    return ResponseEnvelope(success=True, data=_format_forecast_response(forecast))


@router.get("/history", response_model=ResponseEnvelope[List[ForecastResponse]])
async def list_forecast_history(
    limit: int = Query(default=10, ge=1, le=50),
    asset_id: str | None = Query(default=None),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve historical forecasts, optionally scoped to one asset."""
    stmt = (
        select(Forecast)
        .options(
            selectinload(Forecast.asset),
            selectinload(Forecast.agent_analyses),
            selectinload(Forecast.blockchain_record),
        )
        .order_by(Forecast.created_at.desc())
        .limit(limit)
    )
    if asset_id:
        stmt = stmt.where(Forecast.asset_id == asset_id)
    res = await session.execute(stmt)
    forecasts = res.scalars().all()
    return ResponseEnvelope(
        success=True,
        data=[_format_forecast_response(f) for f in forecasts],
    )


@router.get("/{forecast_id}", response_model=ResponseEnvelope[ForecastResponse])
async def get_forecast_by_id(
    forecast_id: str,
    session: AsyncSession = Depends(get_db),
):
    """Retrieve a single forecast by ID."""
    stmt = (
        select(Forecast)
        .where(Forecast.id == forecast_id)
        .options(
            selectinload(Forecast.asset),
            selectinload(Forecast.agent_analyses),
            selectinload(Forecast.blockchain_record),
        )
    )
    res = await session.execute(stmt)
    forecast = res.scalars().first()
    if not forecast:
        raise HTTPException(status_code=404, detail=f"Forecast '{forecast_id}' not found.")

    return ResponseEnvelope(success=True, data=_format_forecast_response(forecast))
