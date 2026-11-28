"""Independent On-Chain and Off-Chain Hash Verification Service."""
import base64
import logging
from typing import Dict, Any, Optional
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.config import get_settings
from backend.app.core.security import compute_canonical_sha256, verify_canonical_hash
from backend.app.models.forecast import Forecast
from backend.app.models.blockchain_record import BlockchainRecord
from backend.app.services.blockchain_service import NOTE_PREFIX

logger = logging.getLogger("algostakes.verification")
settings = get_settings()


class VerificationService:
    """Verifies that a stored forecast's state hash matches both local computation and on-chain note."""

    @classmethod
    async def verify_forecast(cls, forecast_id: str, session: AsyncSession) -> Dict[str, Any]:
        """
        Performs 3 independent verification checks:
        1. Local check: Recomputes RFC 8785 canonical hash from stored payload; asserts exact match.
        2. On-chain check: Queries AlgoNode Indexer for the tx note field; asserts note hash matches.
        3. Timing check: Asserts forecast creation timestamp strictly precedes the target maturity time.
        """
        # Fetch Forecast & BlockchainRecord
        f_stmt = select(Forecast).where(Forecast.id == forecast_id)
        f_res = await session.execute(f_stmt)
        forecast = f_res.scalars().first()
        if not forecast:
            return {"verified": False, "error_details": f"Forecast '{forecast_id}' not found."}

        b_stmt = select(BlockchainRecord).where(BlockchainRecord.forecast_id == forecast_id)
        b_res = await session.execute(b_stmt)
        b_record = b_res.scalars().first()

        # Check 1: Local Canonical Hash
        import json
        payload_dict = json.loads(b_record.canonical_payload)
        recalculated_hash = compute_canonical_sha256(payload_dict)
        local_match = (recalculated_hash.lower() == b_record.canonical_sha256.lower())

        # Check 3: Timing integrity (creation strictly precedes target maturity)
        timing_valid = (forecast.created_at < forecast.target_timestamp)

        # Check 2: On-Chain Indexer Verification
        onchain_match = False
        onchain_details = None

        if b_record.tx_id and b_record.verification_status == "CONFIRMED":
            try:
                indexer_url = f"{settings.ALGORAND_INDEXER_ADDRESS}/v2/transactions/{b_record.tx_id}"
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(indexer_url)
                    if resp.status_code == 200:
                        tx_data = resp.json().get("transaction", {})
                        raw_note_b64 = tx_data.get("note")
                        if raw_note_b64:
                            note_bytes = base64.b64decode(raw_note_b64)
                            prefix_str = NOTE_PREFIX.decode("utf-8")
                            if note_bytes.startswith(NOTE_PREFIX):
                                onchain_hash = note_bytes[len(NOTE_PREFIX):].decode("utf-8")
                                onchain_match = (onchain_hash.lower() == b_record.canonical_sha256.lower())
                                onchain_details = {
                                    "network": "algorand-testnet",
                                    "tx_id": b_record.tx_id,
                                    "confirmed_round": tx_data.get("confirmed-round", b_record.block_round),
                                    "note_prefix": prefix_str,
                                    "note_hash": onchain_hash,
                                    "explorer_url": f"https://testnet.explorer.perawallet.app/tx/{b_record.tx_id}",
                                }
            except Exception as e:
                logger.warning("Could not query Algorand indexer for %s: %s", b_record.tx_id, e)

        overall_verified = local_match and timing_valid and (onchain_match or b_record.verification_status != "CONFIRMED")

        return {
            "forecast_id": forecast.id,
            "verified": overall_verified,
            "checks": {
                "local_canonical_hash_match": local_match,
                "onchain_note_hash_match": onchain_match,
                "timestamp_precedes_target": timing_valid,
            },
            "canonical_sha256": b_record.canonical_sha256,
            "onchain_record": onchain_details,
            "canonical_payload": b_record.canonical_payload,
            "error_details": b_record.failure_reason,
        }
