"""Integration test for full end-to-end forecast generation and verification workflow."""
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select
from backend.app.main import app
from backend.app.core.database import AsyncSessionLocal
from backend.app.models.forecast_job import ForecastJob
from backend.app.services.forecast_execution_service import ForecastExecutionService
from backend.app.services.verification_service import VerificationService


@pytest.mark.asyncio
async def test_full_forecast_lifecycle():
    # 1. Ensure assets exist, then create a ForecastJob directly
    from backend.app.services.market_data_service import MarketDataService
    async with AsyncSessionLocal() as session:
        await MarketDataService.seed_assets_if_empty(session)
        job = ForecastJob(asset_id="bitcoin", horizon_hours=24, status="PENDING")
        session.add(job)
        await session.commit()
        await session.refresh(job)
        job_id = job.id

    # 2. Run the pipeline execution
    await ForecastExecutionService.run_job(job_id)

    # 3. Assert Job Completed successfully
    async with AsyncSessionLocal() as session:
        stmt = select(ForecastJob).where(ForecastJob.id == job_id)
        res = await session.execute(stmt)
        completed_job = res.scalars().first()
        assert completed_job.status == "COMPLETED"
        assert completed_job.progress_pct == 100
        assert completed_job.forecast_id is not None
        forecast_id = completed_job.forecast_id

    # 4. Verify via VerificationService
    async with AsyncSessionLocal() as session:
        verification = await VerificationService.verify_forecast(forecast_id, session)
        assert verification["verified"] is True
        assert verification["checks"]["local_canonical_hash_match"] is True
        assert len(verification["canonical_sha256"]) == 64

    # 5. Verify via API endpoints using TestClient
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Check /forecasts/{id}
        f_resp = await client.get(f"/api/v1/forecasts/{forecast_id}")
        assert f_resp.status_code == 200
        f_data = f_resp.json()["data"]
        assert f_data["asset_id"] == "bitcoin"
        assert f_data["probabilities"]["bullish"] >= 0
        assert len(f_data["agent_deliberations"]) == 4

        # Check /verify/{id}
        v_resp = await client.get(f"/api/v1/verify/{forecast_id}")
        assert v_resp.status_code == 200
        v_data = v_resp.json()["data"]
        assert v_data["verified"] is True
        assert v_data["canonical_sha256"] == f_data["blockchain"]["canonical_sha256"]
