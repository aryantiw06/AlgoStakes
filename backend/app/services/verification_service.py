"""Independent On-Chain and Off-Chain Hash Verification Service."""
import base64
import json
import logging
from typing import Dict, Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import get_settings
from backend.app.core.security import compute_canonical_sha256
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
        2. On-chain check: Queries AlgoNode Indexer for the tx note; asserts the hash matches.
        3. Timing check: Asserts forecast creation strictly precedes target maturity.

        A forecast is only "verified" when ALL three checks pass. A locally
        computed hash alone is never sufficient: an unanchored or failed
        transaction must not be reported as verified.
        """
        f_stmt = select(Forecast).where(Forecast.id == forecast_id)
        f_res = await session.execute(f_stmt)
        forecast = f_res.scalars().first()
        if not forecast:
            return {
                "forecast_id": forecast_id,
                "verified": False,
                "checks": {
                    "local_canonical_hash_match": False,
                    "onchain_note_hash_match": False,
                    "timestamp_precedes_target": False,
                },
                "canonical_sha256": "",
                "canonical_payload": "",
                "verification_status": "NOT_FOUND",
                "error_details": f"Forecast '{forecast_id}' not found.",
            }

        b_stmt = select(BlockchainRecord).where(BlockchainRecord.forecast_id == forecast.id)
        b_res = await session.execute(b_stmt)
        b_record = b_res.scalars().first()
        if not b_record:
            return {
                "forecast_id": forecast.id,
                "verified": False,
                "checks": {
                    "local_canonical_hash_match": False,
                    "onchain_note_hash_match": False,
                    "timestamp_precedes_target": forecast.created_at < forecast.target_timestamp,
                },
                "canonical_sha256": "",
                "canonical_payload": "",
                "verification_status": "NO_RECORD",
                "error_details": "No blockchain record exists for this forecast.",
            }

        # Check 1: Local Canonical Hash
        try:
            payload_dict = json.loads(b_record.canonical_payload)
            recalculated_hash = compute_canonical_sha256(payload_dict)
        except Exception as exc:
            logger.warning("Could not recompute canonical hash for %s: %s", forecast.id, exc)
            payload_dict = {}
            recalculated_hash = ""
        local_match = bool(
            recalculated_hash
            and recalculated_hash.lower() == (b_record.canonical_sha256 or "").lower()
        )

        # Check 3: Timing integrity
        timing_valid = forecast.created_at < forecast.target_timestamp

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
                            if note_bytes.startswith(NOTE_PREFIX):
                                onchain_hash = note_bytes[len(NOTE_PREFIX):].decode("utf-8")
                                onchain_match = onchain_hash.lower() == (b_record.canonical_sha256 or "").lower()
                                if onchain_match:
                                    onchain_details = {
                                        "network": "algorand-testnet",
                                        "tx_id": b_record.tx_id,
                                        "confirmed_round": tx_data.get("confirmed-round", b_record.block_round),
                                        "note_prefix": NOTE_PREFIX.decode("utf-8"),
                                        "note_hash": onchain_hash,
                                        "explorer_url": f"https://testnet.explorer.perawallet.app/tx/{b_record.tx_id}",
                                    }
            except Exception as exc:
                logger.warning("Could not query Algorand indexer for %s: %s", b_record.tx_id, exc)

        status = b_record.verification_status or "PENDING"
        overall_verified = bool(local_match and timing_valid and onchain_match)
        error_details = b_record.failure_reason
        if not overall_verified and not error_details:
            if status == "PENDING_CONFIG":
                error_details = "On-chain anchor was not configured (ALGORAND_SPONSOR_MNEMONIC missing)."
            elif status == "FAILED":
                error_details = "On-chain anchoring failed."
            elif not onchain_match:
                error_details = "On-chain note hash does not match the stored canonical hash."
            elif not local_match:
                error_details = "Stored canonical payload does not reproduce the stored SHA-256 hash."

        return {
            "forecast_id": forecast.id,
            "verified": overall_verified,
            "checks": {
                "local_canonical_hash_match": local_match,
                "onchain_note_hash_match": onchain_match,
                "timestamp_precedes_target": timing_valid,
            },
            "canonical_sha256": b_record.canonical_sha256 or "",
            "onchain_record": onchain_details,
            "canonical_payload": b_record.canonical_payload,
            "verification_status": status,
            "error_details": error_details,
        }
