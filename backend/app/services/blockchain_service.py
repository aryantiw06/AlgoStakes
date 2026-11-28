"""Algorand Testnet Transaction Note Anchoring Service."""
import base64
import logging
from typing import Dict, Any, Tuple, Optional
from algosdk import account, mnemonic
from algosdk.v2client import algod
from algosdk.transaction import PaymentTxn, wait_for_confirmation
from backend.app.core.config import get_settings
from backend.app.core.security import serialize_canonical_json, compute_canonical_sha256
from backend.app.core.errors import BlockchainAnchorError

logger = logging.getLogger("algostakes.blockchain")
settings = get_settings()

NOTE_PREFIX = b"ALGOSTAKES:v2:"


class BlockchainService:
    """Anchors forecast commitments to Algorand Testnet via transaction note field."""

    @staticmethod
    def build_canonical_payload(forecast_data: Dict[str, Any]) -> Tuple[Dict[str, Any], str, str]:
        """
        Builds the RFC 8785 deterministic payload and computes SHA-256.
        Returns (payload_dict, canonical_json_string, sha256_hash).
        """
        payload = {
            "asset": str(forecast_data["asset_id"]),
            "baseline_price": f"{float(forecast_data['baseline_price']):.2f}",
            "direction": str(forecast_data["direction"]),
            "horizon_hours": int(forecast_data["horizon_hours"]),
            "model_version": str(forecast_data.get("model_version", settings.MODEL_VERSION)),
            "prob_bearish": f"{float(forecast_data['prob_bearish']):.4f}",
            "prob_bullish": f"{float(forecast_data['prob_bullish']):.4f}",
            "prob_neutral": f"{float(forecast_data['prob_neutral']):.4f}",
            "schema_version": str(forecast_data.get("schema_version", settings.SCHEMA_VERSION)),
            "target_timestamp": str(forecast_data["target_timestamp"]),
        }

        canonical_json = serialize_canonical_json(payload)
        sha256_hash = compute_canonical_sha256(payload)
        return payload, canonical_json, sha256_hash

    @classmethod
    async def anchor_forecast_onchain(
        cls, canonical_sha256: str
    ) -> Dict[str, Any]:
        """
        Submits a 0-ALGO transaction to Algorand Testnet containing the SHA-256 hash in its note field.
        Cost: Exactly 0.001 ALGO (1,000 microAlgos).
        """
        if not settings.ALGORAND_SPONSOR_MNEMONIC:
            logger.warning("No ALGORAND_SPONSOR_MNEMONIC configured. On-chain commitment marked PENDING_CONFIG.")
            return {
                "status": "PENDING_CONFIG",
                "tx_id": None,
                "block_round": None,
                "fee_algo": 0.001,
                "failure_reason": "ALGORAND_SPONSOR_MNEMONIC is not configured in environment.",
            }

        try:
            # 1. Initialize Algod Client
            algod_client = algod.AlgodClient(
                algod_token=settings.ALGORAND_ALGOD_TOKEN,
                algod_address=settings.ALGORAND_ALGOD_ADDRESS,
            )

            # 2. Derive Sponsor Keypair
            sponsor_sk = mnemonic.to_private_key(settings.ALGORAND_SPONSOR_MNEMONIC.strip())
            sponsor_addr = account.address_from_private_key(sponsor_sk)

            # Check account balance
            account_info = algod_client.account_info(sponsor_addr)
            balance_microalgos = account_info.get("amount", 0)
            if balance_microalgos < settings.ALGORAND_TX_FEE_MICROALGOS:
                raise BlockchainAnchorError(
                    f"Sponsor account {sponsor_addr} has insufficient balance ({balance_microalgos} microAlgos). "
                    f"Need at least 1,000 microAlgos. Fund at https://bank.testnet.algorand.network/"
                )

            # 3. Suggested Parameters
            params = algod_client.suggested_params()
            params.flat_fee = True
            params.fee = settings.ALGORAND_TX_FEE_MICROALGOS  # 0.001 ALGO

            # 4. Construct Note Field (Total ~78 bytes: 'ALGOSTAKES:v2:' + 64 hex chars)
            note_bytes = NOTE_PREFIX + canonical_sha256.encode("utf-8")

            # 5. Build 0-ALGO Self-Payment Transaction
            txn = PaymentTxn(
                sender=sponsor_addr,
                sp=params,
                receiver=sponsor_addr,
                amt=0,
                note=note_bytes,
            )

            # 6. Sign & Submit
            signed_txn = txn.sign(sponsor_sk)
            tx_id = algod_client.send_transaction(signed_txn)
            logger.info("Broadcasted Algorand Testnet note commitment transaction: %s", tx_id)

            # 7. Wait for Block Round Confirmation (sub-4s on Algorand)
            confirmed_txn = wait_for_confirmation(algod_client, tx_id, 4)
            confirmed_round = confirmed_txn.get("confirmed-round")
            logger.info("Confirmed transaction %s in Algorand Testnet round %s", tx_id, confirmed_round)

            return {
                "status": "CONFIRMED",
                "tx_id": tx_id,
                "block_round": confirmed_round,
                "fee_algo": 0.001,
                "failure_reason": None,
                "explorer_url": f"https://testnet.explorer.perawallet.app/tx/{tx_id}",
            }

        except BlockchainAnchorError as e:
            logger.error("Blockchain anchoring error: %s", e)
            return {
                "status": "FAILED",
                "tx_id": None,
                "block_round": None,
                "fee_algo": 0.001,
                "failure_reason": str(e),
            }
        except Exception as e:
            logger.error("Unexpected error submitting transaction to Algorand Testnet: %s", e)
            return {
                "status": "FAILED",
                "tx_id": None,
                "block_round": None,
                "fee_algo": 0.001,
                "failure_reason": f"Algorand Testnet node error: {str(e)}",
            }
