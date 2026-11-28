"""Comprehensive API integration tests for all v1 REST controllers."""
import pytest
from httpx import AsyncClient, ASGITransport
from backend.app.main import app
from backend.app.core.database import AsyncSessionLocal
from backend.app.services.market_data_service import MarketDataService
from backend.app.services.forecast_execution_service import ForecastExecutionService
from backend.app.models.forecast_job import ForecastJob


@pytest.mark.asyncio
async def test_api_endpoints_suite():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Health Endpoint
        h_res = await client.get("/api/v1/health")
        assert h_res.status_code == 200
        assert h_res.json()["data"]["status"] == "healthy"

        # 2. Assets Endpoint
        a_res = await client.get("/api/v1/assets")
        assert a_res.status_code == 200
        assets = a_res.json()["data"]
        assert len(assets) >= 4
        asset_ids = [a["id"] for a in assets]
        assert "bitcoin" in asset_ids
        assert "algorand" in asset_ids

        # 3. Create Job Endpoint (202 Accepted)
        j_res = await client.post("/api/v1/forecasts/jobs", json={"asset_id": "bitcoin", "horizon_hours": 24})
        assert j_res.status_code == 202
        job_data = j_res.json()["data"]
        job_id = job_data["job_id"]
        assert job_data["status"] == "PENDING"

        # 4. Poll Job Endpoint
        poll_res = await client.get(f"/api/v1/forecasts/jobs/{job_id}")
        assert poll_res.status_code == 200
        assert poll_res.json()["data"]["job_id"] == job_id

        # 5. Execute job and verify completion
        await ForecastExecutionService.run_job(job_id)

        completed_poll = await client.get(f"/api/v1/forecasts/jobs/{job_id}")
        assert completed_poll.status_code == 200
        c_data = completed_poll.json()["data"]
        assert c_data["status"] == "COMPLETED"
        forecast_id = c_data["forecast_id"]
        assert forecast_id is not None

        # 6. Retrieve Latest Forecast Endpoint
        latest_res = await client.get("/api/v1/forecasts/latest/bitcoin")
        assert latest_res.status_code == 200
        latest_data = latest_res.json()["data"]
        assert latest_data["forecast_id"] == forecast_id
        assert "probabilities" in latest_data
        assert "agent_deliberations" in latest_data
        assert len(latest_data["agent_deliberations"]) == 4

        # 7. Forecast History Endpoint
        hist_res = await client.get("/api/v1/forecasts/history?limit=5")
        assert hist_res.status_code == 200
        history_list = hist_res.json()["data"]
        assert len(history_list) >= 1

        # 8. Verification Endpoint
        v_res = await client.get(f"/api/v1/verify/{forecast_id}")
        assert v_res.status_code == 200
        v_data = v_res.json()["data"]
        assert v_data["verified"] is True
        assert v_data["checks"]["local_canonical_hash_match"] is True
