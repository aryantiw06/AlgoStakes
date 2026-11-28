"""Read-only verification of the current Algorand TestNet staking deployment."""
import base64
import json
from pathlib import Path
import sys

from algosdk.v2client import algod, indexer

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.app.core.config import get_settings
from blockchain.contracts.staking_contract import get_compiled_teal


def main() -> None:
    settings = get_settings()
    manifest_path = Path(__file__).parent.parent / "artifacts" / "staking_deployment.json"
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("network") != "algorand-testnet":
        raise RuntimeError("Refusing to inspect a non-TestNet deployment")

    client = algod.AlgodClient(settings.ALGORAND_ALGOD_TOKEN, settings.ALGORAND_ALGOD_ADDRESS)
    status = client.status()
    if not status.get("last-round"):
        raise RuntimeError("Algod did not return a valid TestNet round")

    approval_teal, clear_teal = get_compiled_teal()
    app_info = client.application_info(int(manifest["app_id"]))
    params = app_info["params"]
    if base64.b64decode(params["approval-program"]) != base64.b64decode(client.compile(approval_teal)["result"]):
        raise RuntimeError("Deployed approval program does not match the checked-in contract source")
    if base64.b64decode(params["clear-state-program"]) != base64.b64decode(client.compile(clear_teal)["result"]):
        raise RuntimeError("Deployed clear-state program does not match the checked-in contract source")

    app_balance = client.account_info(manifest["app_address"]).get("amount", 0)
    if app_balance < 2_500_000:
        raise RuntimeError("Staking application reward reserve is below 2.5 ALGO")

    idx = indexer.IndexerClient(settings.ALGORAND_INDEXER_TOKEN, settings.ALGORAND_INDEXER_ADDRESS)
    creation = idx.transaction(manifest["creation_txid"]).get("transaction", {})
    funding = idx.transaction(manifest["funding_txid"]).get("transaction", {})
    if creation.get("confirmed-round", 0) <= 0 or funding.get("confirmed-round", 0) <= 0:
        raise RuntimeError("Deployment or reserve funding transaction is not confirmed")
    created_app_id = creation.get("created-application-index") or creation.get("application-transaction", {}).get("created-application-index")
    if created_app_id != int(manifest["app_id"]):
        raise RuntimeError("Deployment transaction does not create the manifest application")

    print(
        "Verified TestNet deployment: "
        f"app_id={manifest['app_id']}, round={status['last-round']}, "
        f"reserve_microalgos={app_balance}, "
        f"creation_round={creation['confirmed-round']}, funding_round={funding['confirmed-round']}"
    )


if __name__ == "__main__":
    main()
