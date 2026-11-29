"""Asynchronous Forecast Execution Pipeline Coordinator."""
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.database import AsyncSessionLocal
from backend.app.core.timeutil import as_utc
from backend.app.models.asset import Asset
from backend.app.models.forecast_job import ForecastJob
from backend.app.models.forecast import Forecast
from backend.app.models.agent_analysis import AgentAnalysis
from backend.app.models.blockchain_record import BlockchainRecord
from backend.app.models.market_snapshot import MarketDataSnapshot
from backend.app.services.market_data_service import MarketDataService
from backend.app.ml.inference import MLInferenceService
from backend.app.agents.orchestrator import AgentOrchestrator
from backend.app.services.consensus_engine import ConsensusEngine
from backend.app.services.blockchain_service import BlockchainService
from backend.app.services.vault_risk_service import (
    VaultRiskInputs,
    build_live_risk_snapshot,
    evaluate_risk,
)
from backend.app.schemas.agent import (
    AgentAnalysisOutput, AgentRoleEnum, AgentProbabilities, EvidenceItem
)

logger = logging.getLogger("algostakes.forecast_execution")
settings = get_settings()


class ForecastExecutionService:
    """Coordinates the asynchronous background execution of a ForecastJob."""

    @classmethod
    async def run_job(cls, job_id: str) -> None:
        """Executes the full pipeline in an independent async database session."""
        async with AsyncSessionLocal() as session:
            stmt = select(ForecastJob).where(ForecastJob.id == job_id)
            res = await session.execute(stmt)
            job = res.scalars().first()
            if not job:
                logger.error("ForecastJob [%s] not found.", job_id)
                return

            try:
                # ----------------------------------------------------
                # Step 1: Ingest Real Market Data & Create Snapshot
                # ----------------------------------------------------
                job.status = "INGESTING"
                job.progress_pct = 15
                job.current_step = "Ingesting fresh live spot & verified market data"
                await session.commit()

                # A manual Run forecast always bypasses the SQLite snapshot TTL
                # and every cached/stale spot price. OHLCV bars may still come
                # from the short-lived indicator cache; the frozen baseline is
                # always the fresh live spot captured for this run.
                ohlcv_df = await MarketDataService.fetch_ohlcv(job.asset_id, days=14)
                snapshot = await MarketDataService.get_or_create_snapshot(
                    job.asset_id, session, force_refresh=True
                )
                spot_timestamp_naive = as_utc(snapshot.snapshot_timestamp).replace(tzinfo=None)

                # ----------------------------------------------------
                # Step 2: Quantitative ML Inference
                # ----------------------------------------------------
                job.status = "COMPUTING"
                job.progress_pct = 40
                job.current_step = "Running Quantitative Walk-Forward ML Classifier"
                await session.commit()

                ml_distribution, ml_metadata = MLInferenceService.run_inference(ohlcv_df)

                # ----------------------------------------------------
                # Step 3: Multi-Agent Reasoning Swarm
                # ----------------------------------------------------
                job.progress_pct = 65
                job.current_step = "Executing Specialist AI Reasoning Swarm (Google GenAI)"
                await session.commit()

                # Fetch Asset entity explicitly to avoid lazy-loading Greenlet error
                asset_stmt = select(Asset).where(Asset.id == job.asset_id)
                asset_res = await session.execute(asset_stmt)
                asset_obj = asset_res.scalars().first()
                asset_name = asset_obj.name if asset_obj else job.asset_id.title()
                asset_symbol = asset_obj.symbol if asset_obj else job.asset_id[:4].upper()

                agent_context = {
                    "asset_id": snapshot.asset_id,
                    "asset_name": asset_name,
                    "symbol": asset_symbol,
                    "close_price": snapshot.close_price,
                    "volume_24h": snapshot.volume_24h,
                    "market_cap": snapshot.market_cap or 0.0,
                    "rsi_14": snapshot.rsi_14 or 50.0,
                    "macd_histogram": snapshot.macd_histogram or 0.0,
                    "bb_width": snapshot.bb_width or 0.0,
                    "atr_14": snapshot.atr_14 or 0.0,
                    "change_24h_pct": ((snapshot.close_price - snapshot.open_price) / snapshot.open_price) * 100.0,
                }

                # Try calling live Google GenAI agents; if API key unconfigured, generate deterministic evidence analysis
                agent_analyses: List[AgentAnalysisOutput] = []
                try:
                    agent_analyses = await AgentOrchestrator.run_swarm(agent_context)
                except Exception as e:
                    logger.warning("GenAI execution fallback triggered: %s", e)
                    agent_analyses = cls._generate_evidence_heuristic_agents(agent_context)

                # ----------------------------------------------------
                # Step 4: Calibrated Consensus & Adversarial Dampening
                # ----------------------------------------------------
                job.progress_pct = 80
                job.current_step = "Calculating Three-Class Calibrated Consensus"
                await session.commit()

                consensus = ConsensusEngine.calculate_consensus(
                    ml_distribution=ml_distribution,
                    agent_analyses=agent_analyses,
                    baseline_price=snapshot.close_price,
                    horizon_hours=job.horizon_hours,
                )

                # ----------------------------------------------------
                # Step 5: Persist Forecast Entity
                # ----------------------------------------------------
                # Anchor both the displayed baseline label and the maturity
                # target to the exact instant the live spot was captured, not
                # to the later completion time after agent inference.
                target_timestamp = (
                    as_utc(spot_timestamp_naive) + timedelta(hours=job.horizon_hours)
                )

                forecast = Forecast(
                    job_id=job.id,
                    asset_id=job.asset_id,
                    snapshot_id=snapshot.id,
                    created_at=spot_timestamp_naive,
                    spot_timestamp=spot_timestamp_naive,
                    target_timestamp=target_timestamp,
                    horizon_hours=job.horizon_hours,
                    baseline_price=snapshot.close_price,
                    predicted_price=consensus["predicted_price"],
                    predicted_delta_pct=consensus["predicted_delta_pct"],
                    expected_move_pct=consensus["expected_move_pct"],
                    direction=consensus["direction"].value,
                    prob_bullish=consensus["probabilities"].bullish,
                    prob_neutral=consensus["probabilities"].neutral,
                    prob_bearish=consensus["probabilities"].bearish,
                    confidence_score=consensus["confidence_score"],
                    agent_disagreement_index=consensus["agent_disagreement_index"],
                    contrarian_risk_factor=consensus["contrarian_risk_factor"],
                    summary_thesis=consensus["summary_thesis"],
                    ml_inference_json=json.dumps(ml_metadata),
                    model_version=settings.MODEL_VERSION,
                    schema_version=settings.SCHEMA_VERSION,
                    status="ACTIVE",
                )
                session.add(forecast)
                await session.flush()  # populate forecast.id

                # Save individual agent analyses
                for a in agent_analyses:
                    analysis_record = AgentAnalysis(
                        forecast_id=forecast.id,
                        agent_role=a.agent_role.value,
                        stance_score=a.stance,
                        prob_bullish=a.probabilities.bullish,
                        prob_neutral=a.probabilities.neutral,
                        prob_bearish=a.probabilities.bearish,
                        confidence=a.confidence,
                        thesis=a.thesis,
                        key_evidence_json=json.dumps([e.model_dump() for e in a.key_evidence]),
                        identified_risks_json=json.dumps(a.identified_risks),
                        prompt_version=a.prompt_version,
                    )
                    session.add(analysis_record)

                # ----------------------------------------------------
                # Step 6: Canonical Serialization & Algorand Note Anchor
                # ----------------------------------------------------
                job.progress_pct = 90
                job.current_step = "Committing SHA-256 State Hash to Algorand Testnet Note"
                await session.commit()

                # Evaluate the vault protocol math from this forecast's raw
                # max_prob (single rho haircut) and commit it in Canonical v2.1.
                consensus_overrides = {
                    "max_prob": max(
                        consensus["probabilities"].bullish,
                        consensus["probabilities"].neutral,
                        consensus["probabilities"].bearish,
                    ),
                    "confidence": consensus["confidence_score"],
                    "disagreement": consensus["agent_disagreement_index"],
                    "contrarian_risk_factor": consensus["contrarian_risk_factor"],
                }
                try:
                    vault_snapshot = await build_live_risk_snapshot(
                        session, job.asset_id, overrides=consensus_overrides
                    )
                except Exception as exc:
                    # Risk anchoring must never fail an otherwise valid forecast.
                    logger.warning("Vault risk snapshot unavailable: %s", exc)
                    fallback = evaluate_risk(VaultRiskInputs(
                        asset_id=job.asset_id,
                        **consensus_overrides,
                        nav_algo=settings.VAULT_DEFAULT_NAV_ALGO,
                    ))
                    vault_snapshot = {
                        "risk": fallback.to_dict(),
                        "hedge": {"venue": "simulated-perps-basis-v1"},
                        "vault": {"app_id": settings.VAULT_APP_ID},
                    }

                forecast_dict = {
                    "asset_id": forecast.asset_id,
                    "baseline_price": forecast.baseline_price,
                    "direction": forecast.direction,
                    "horizon_hours": forecast.horizon_hours,
                    "model_version": forecast.model_version,
                    "prob_bearish": forecast.prob_bearish,
                    "prob_bullish": forecast.prob_bullish,
                    "prob_neutral": forecast.prob_neutral,
                    "schema_version": forecast.schema_version,
                    "target_timestamp": target_timestamp.isoformat(),
                    "confidence_score": consensus["confidence_score"],
                    "agent_disagreement_index": consensus["agent_disagreement_index"],
                    "contrarian_risk_factor": consensus["contrarian_risk_factor"],
                    "vault_risk": vault_snapshot["risk"],
                    "hedge": vault_snapshot["hedge"],
                    "vault_app_id": vault_snapshot["vault"]["app_id"],
                }

                _, canonical_json, sha256_hash = BlockchainService.build_canonical_payload(forecast_dict)

                # Anchor onto Algorand Testnet
                anchor_res = await BlockchainService.anchor_forecast_onchain(sha256_hash)

                blockchain_record = BlockchainRecord(
                    forecast_id=forecast.id,
                    network="algorand-testnet",
                    tx_id=anchor_res.get("tx_id"),
                    block_round=anchor_res.get("block_round"),
                    network_fee_algo=anchor_res.get("fee_algo", 0.001),
                    canonical_sha256=sha256_hash,
                    canonical_payload=canonical_json,
                    verification_status=anchor_res.get("status", "PENDING_CONFIG"),
                    failure_reason=anchor_res.get("failure_reason"),
                )
                session.add(blockchain_record)

                # ----------------------------------------------------
                # Step 7: Mark Job Completed
                # ----------------------------------------------------
                job.status = "COMPLETED"
                job.progress_pct = 100
                job.current_step = "Forecast generation complete & anchored"
                job.forecast_id = forecast.id
                job.completed_at = datetime.now(timezone.utc)
                await session.commit()
                logger.info("Successfully completed ForecastJob [%s] -> Forecast [%s]", job.id, forecast.id)

            except Exception as e:
                # A failed flush leaves the session in a rollback-only state;
                # recover it before attempting to persist the failure status.
                await session.rollback()
                job = await session.get(ForecastJob, job_id)
                logger.error("ForecastJob [%s] failed: %s", job_id, e, exc_info=True)
                job.status = "FAILED"
                job.error_code = "PIPELINE_ERROR"
                job.error_message = str(e)
                job.completed_at = datetime.now(timezone.utc)
                await session.commit()

    @classmethod
    def _generate_evidence_heuristic_agents(cls, context: Dict[str, Any]) -> List[AgentAnalysisOutput]:
        """Evidence-based analytical heuristic fallback when Gemini API key is unconfigured."""
        rsi = context.get("rsi_14", 50.0)
        macd = context.get("macd_histogram", 0.0)
        atr = context.get("atr_14", 100.0)
        close = context.get("close_price", 1000.0)
        change_24h = context.get("change_24h_pct", 0.0)

        # 1. Technical Analyst
        tech_stance = 0.5 if (rsi > 52 and macd > 0) else (-0.5 if (rsi < 48 and macd < 0) else 0.1)
        tech = AgentAnalysisOutput(
            agent_role=AgentRoleEnum.TECHNICAL_ANALYST,
            stance=tech_stance,
            probabilities=AgentProbabilities(
                bullish=0.55 if tech_stance > 0 else 0.25,
                neutral=0.30,
                bearish=0.15 if tech_stance > 0 else 0.45,
            ),
            confidence=0.78,
            thesis=f"RSI-14 at {rsi:.1f} and MACD histogram at {macd:.3f} indicate {('positive' if tech_stance > 0 else 'subdued')} momentum.",
            key_evidence=[
                EvidenceItem(source="RSI_14", value=f"{rsi:.1f}", interpretation="Constructive range" if rsi > 50 else "Weak range"),
                EvidenceItem(source="MACD_Hist", value=f"{macd:.4f}", interpretation="Bullish momentum" if macd > 0 else "Bearish momentum"),
            ],
            identified_risks=["Potential momentum divergence near resistance"],
            prompt_version="tech-v2.0-fallback",
        )

        # 2. Macro Sentiment Analyst
        macro_stance = 0.3 if change_24h > 0 else -0.3
        macro = AgentAnalysisOutput(
            agent_role=AgentRoleEnum.MACRO_SENTIMENT_ANALYST,
            stance=macro_stance,
            probabilities=AgentProbabilities(
                bullish=0.50 if macro_stance > 0 else 0.25,
                neutral=0.35,
                bearish=0.15 if macro_stance > 0 else 0.40,
            ),
            confidence=0.72,
            thesis=f"24h price action ({change_24h:+.2f}%) reflects current crypto liquidity dynamics.",
            key_evidence=[
                EvidenceItem(source="Change_24h", value=f"{change_24h:+.2f}%", interpretation="Directional participation"),
                EvidenceItem(source="Volume_24h", value=f"${context.get('volume_24h', 0):,.0f}", interpretation="Trading activity volume"),
            ],
            identified_risks=["Broader macroeconomic rate uncertainty"],
            prompt_version="macro-v2.0-fallback",
        )

        # 3. Quantitative Risk Analyst
        atr_pct = (atr / close) * 100.0 if close else 2.5
        risk_stance = -0.2 if atr_pct > 3.5 else 0.2
        risk = AgentAnalysisOutput(
            agent_role=AgentRoleEnum.QUANT_RISK_ANALYST,
            stance=risk_stance,
            probabilities=AgentProbabilities(bullish=0.40, neutral=0.45, bearish=0.15),
            confidence=0.84,
            thesis=f"ATR-14 is ${atr:,.2f} ({atr_pct:.2f}% of price), indicating a {('high' if atr_pct > 3.5 else 'manageable')} volatility regime.",
            key_evidence=[
                EvidenceItem(source="ATR_14", value=f"${atr:,.2f}", interpretation=f"{atr_pct:.2f}% daily price fluctuation range"),
                EvidenceItem(source="Stop_Loss_Distance", value=f"${atr*1.5:,.2f}", interpretation="1.5x ATR dynamic volatility stop buffer"),
            ],
            identified_risks=["Sudden liquidity flash crashes"],
            prompt_version="risk-v2.0-fallback",
        )

        # 4. Adversarial Contrarian Agent
        contrarian = AgentAnalysisOutput(
            agent_role=AgentRoleEnum.ADVERSARIAL_CONTRARIAN,
            stance=-0.35,
            probabilities=AgentProbabilities(bullish=0.20, neutral=0.35, bearish=0.45),
            confidence=0.75,
            thesis="Consensus assumes trend continuation without accounting for overhead supply clustering and potential false breakouts.",
            key_evidence=[
                EvidenceItem(source="Contrarian_Filter", value="Bull_Trap_Alert", interpretation="Over-crowded directional conviction"),
            ],
            identified_risks=["False breakout above recent high", "Liquidity sweep below EMA-50"],
            contrarian_risk_factor=0.38,
            prompt_version="contrarian-v2.0-fallback",
        )

        return [tech, macro, risk, contrarian]
