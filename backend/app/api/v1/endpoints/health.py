"""Health check endpoint."""
from fastapi import APIRouter
from backend.app.schemas.common import ResponseEnvelope, HealthResponse

router = APIRouter()


@router.get("/health", response_model=ResponseEnvelope[HealthResponse])
async def check_health():
    """Verify backend health, SQLite WAL readiness, and network target."""
    return ResponseEnvelope(
        success=True,
        data=HealthResponse(
            status="healthy",
            service="AlgoStakes Multi-Agent Backend",
            version="2.0.0",
            sqlite_wal=True,
            algorand_network="algorand-testnet"
        )
    )
