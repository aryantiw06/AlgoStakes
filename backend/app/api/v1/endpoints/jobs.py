"""Forecast Job Endpoints for Asynchronous Execution."""
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.models.forecast_job import ForecastJob
from backend.app.schemas.common import ResponseEnvelope
from backend.app.schemas.job import CreateJobRequest, JobStatusResponse
from backend.app.services.forecast_execution_service import ForecastExecutionService

router = APIRouter()


@router.post("/jobs", response_model=ResponseEnvelope[JobStatusResponse], status_code=202)
async def create_forecast_job(
    request: CreateJobRequest,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_db),
):
    """
    Submits an asynchronous forecast generation job.
    Returns immediately with 202 Accepted and job_id for non-blocking client polling.
    """
    # Ensure tracked assets exist
    from backend.app.services.market_data_service import MarketDataService
    await MarketDataService.seed_assets_if_empty(session)

    job = ForecastJob(
        asset_id=request.asset_id,
        horizon_hours=request.horizon_hours,
        status="PENDING",
        progress_pct=0,
        current_step="Queued for execution",
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)

    # Dispatch to background tasks
    background_tasks.add_task(ForecastExecutionService.run_job, job.id)

    response_data = JobStatusResponse(
        job_id=job.id,
        asset_id=job.asset_id,
        horizon_hours=job.horizon_hours,
        status=job.status,
        progress_pct=job.progress_pct,
        current_step=job.current_step,
        poll_url=f"/api/v1/forecasts/jobs/{job.id}",
        forecast_id=job.forecast_id,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )
    return ResponseEnvelope(success=True, data=response_data)


@router.get("/jobs/{job_id}", response_model=ResponseEnvelope[JobStatusResponse])
async def get_job_status(
    job_id: str,
    session: AsyncSession = Depends(get_db),
):
    """Poll the status and progress of a ForecastJob."""
    stmt = select(ForecastJob).where(ForecastJob.id == job_id)
    res = await session.execute(stmt)
    job = res.scalars().first()
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    response_data = JobStatusResponse(
        job_id=job.id,
        asset_id=job.asset_id,
        horizon_hours=job.horizon_hours,
        status=job.status,
        progress_pct=job.progress_pct,
        current_step=job.current_step,
        poll_url=f"/api/v1/forecasts/jobs/{job.id}",
        forecast_id=job.forecast_id,
        error_code=job.error_code,
        error_message=job.error_message,
        created_at=job.created_at,
        completed_at=job.completed_at,
    )
    return ResponseEnvelope(success=True, data=response_data)
