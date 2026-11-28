"""Verification Endpoint."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.schemas.common import ResponseEnvelope
from backend.app.schemas.blockchain import ForecastVerificationResponse
from backend.app.services.verification_service import VerificationService

router = APIRouter()


@router.get("/{forecast_id}", response_model=ResponseEnvelope[ForecastVerificationResponse])
async def verify_forecast_endpoint(
    forecast_id: str,
    session: AsyncSession = Depends(get_db),
):
    """
    Perform independent on-chain & off-chain cryptographic verification of a forecast:
    1. Recomputes RFC 8785 deterministic SHA-256 hash.
    2. Queries Algorand Testnet indexer to assert the transaction note matches.
    3. Validates timestamp precedence.
    """
    result = await VerificationService.verify_forecast(forecast_id, session)
    if "error_details" in result and not result["verified"] and not result.get("canonical_sha256"):
        raise HTTPException(status_code=404, detail=result["error_details"])
    return ResponseEnvelope(success=True, data=result)
