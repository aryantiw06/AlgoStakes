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

# Canonical Payload v2.1 fields. Every value is serialized as a fixed-precision
# string so independent clients reproduce the same SHA-256 without relying on
# language-specific float formatting.
RISK_PAYLOAD_FIELDS = (
    "confidence_score",
    "agent_disagreement_index",
    "contrarian_risk_factor",
    "rho",
    "q",
    "delta_max_bps",
    "gross_bps",
    "staking_bps",
    "hedge_bps",
    "hedge_notional_algo",
    "hedge_ratio",
    "delta_net_bps",
    "net_delta_within_tolerance",
    "directional_halted",
    "rebalance_required",
    "sigma_realized_daily",
    "sigma_target_daily",
    "beta_algo",
    "staking_apy_bps",
    "hedge_venue",
    "vault_app_id",
    "risk_schema_version",
)


def _canonical_number(value: Any, digits: int = 8) -> str:
    return f"{float(value):.{digits}f}"


class BlockchainService:
    """Anchors forecast commitments to Algorand Testnet via transaction note field."""

    @staticmethod
    def build_canonical_payload(forecast_data: Dict[str, Any]) -> Tuple[Dict[str, Any], str, str]:
        """
        Builds the deterministic canonical payload and computes SHA-256.
        Returns (payload_dict, canonical_json_string, sha256_hash).

        Canonical Payload v2.0 contains the original forecast commitment. When
        a vault risk snapshot is supplied, the payload is upgraded to v2.1 and
        also commits every risk/allocation input used by the vault. The v2 note
        prefix and 0-ALGO self-payment anchoring mechanism are unchanged.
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

        risk = forecast_data.get("vault_risk")
        if risk:
            payload["schema_version"] = settings.CANONICAL_RISK_SCHEMA_VERSION
            hedge = forecast_data.get("hedge") or {}
            payload.update({
                "confidence_score": _canonical_number(forecast_data.get("confidence_score", risk.get("calibrated_confidence", 0.0))),
                "agent_disagreement_index": _canonical_number(forecast_data.get("agent_disagreement_index", risk.get("disagreement", 0.0))),
                "contrarian_risk_factor": _canonical_number(forecast_data.get("contrarian_risk_factor", risk.get("contrarian_risk_factor", 0.0))),
                "rho": _canonical_number(risk.get("rho", 0.0)),
                "q": _canonical_number(risk.get("q", 0.0)),
                "delta_max_bps": str(int(risk.get("delta_max_bps", 0))),
                "gross_bps": str(int(risk.get("gross_bps", 0))),
                "staking_bps": str(int(risk.get("staking_bps", 0))),
                "hedge_bps": str(int(round(float(risk.get("hedge_ratio", 0.0)) * 10_000))),
                "hedge_notional_algo": _canonical_number(risk.get("hedge_notional_algo", 0.0), 2),
                "hedge_ratio": _canonical_number(risk.get("hedge_ratio", 0.0)),
                "delta_net_bps": str(int(risk.get("delta_net_bps", 0))),
                "net_delta_within_tolerance": "true" if risk.get("net_delta_within_tolerance") else "false",
                "directional_halted": "true" if risk.get("directional_halted") else "false",
                "rebalance_required": "true" if risk.get("rebalance_required") else "false",
                "sigma_realized_daily": _canonical_number(risk.get("sigma_realized_daily", 0.0)),
                "sigma_target_daily": _canonical_number(risk.get("sigma_target_daily", 0.0)),
                "beta_algo": _canonical_number(risk.get("beta_algo", 0.0), 4),
                "staking_apy_bps": str(int(risk.get("staking_apy_bps", 0))),
                "hedge_venue": str(hedge.get("venue", "simulated-perps-basis-v1")),
                "vault_app_id": str(int(forecast_data.get("vault_app_id", settings.VAULT_APP_ID))),
                "risk_schema_version": str(risk.get("risk_schema_version", settings.VAULT_RISK_SCHEMA_VERSION)),
            })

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
