"""Deployment script for the AlgoStakes Delta-Neutral Adaptive Vault.

Uses backend settings when importable, otherwise environment variables.
Nothing is written unless ``--write-artifact`` is passed, and the artifact is
written only after the ApplicationCreateTxn is confirmed.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

from algosdk import account, mnemonic
from algosdk.logic import get_application_address
from algosdk.transaction import (
    ApplicationCreateTxn,
    OnComplete,
    StateSchema,
    wait_for_confirmation,
)
from algosdk.v2client import algod

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")
except ImportError:  # python-dotenv is optional
    pass

from blockchain.contracts.vault_contract import get_compiled_teal  # noqa: E402

DEFAULT_ALGOD_ADDRESS = "https://testnet-api.algonode.cloud"
ARTIFACT_PATH = REPO_ROOT / "blockchain" / "artifacts" / "vault_deployment.json"


def load_settings():
    """Return (algod_address, algod_token, sponsor_mnemonic, source)."""
    try:
        from backend.app.core.config import get_settings

        settings = get_settings()
        address = getattr(settings, "ALGORAND_ALGOD_ADDRESS", DEFAULT_ALGOD_ADDRESS)
        token = getattr(settings, "ALGORAND_ALGOD_TOKEN", "")
        sponsor = getattr(settings, "ALGORAND_SPONSOR_MNEMONIC", None)
        source = "backend.app.core.config"
    except Exception:
        address = None
        token = None
        sponsor = None
        source = "environment"

    address = address or os.getenv("ALGORAND_ALGOD_ADDRESS", DEFAULT_ALGOD_ADDRESS)
    token = token if token is not None else os.getenv("ALGORAND_ALGOD_TOKEN", os.getenv("ALGORAND_TOKEN", ""))
    sponsor = sponsor or os.getenv("ALGORAND_SPONSOR_MNEMONIC") or os.getenv("SPONSOR_MNEMONIC")
    return address, token, sponsor, source


def compile_programs(client):
    """Compile local TEAL through Algod's /v2/teal/compile endpoint."""
    approval_teal, clear_teal = get_compiled_teal()
    approval_resp = client.compile(approval_teal)
    clear_resp = client.compile(clear_teal)
    approval = base64.b64decode(approval_resp["result"])
    clear = base64.b64decode(clear_resp["result"])
    print(f"Compiled approval program: {len(approval)} bytes ({len(approval_teal)} TEAL chars)")
    print(f"Compiled clear program:    {len(clear)} bytes ({len(clear_teal)} TEAL chars)")
    print(f"approval sha256: {hashlib.sha256(approval).hexdigest()}")
    print(f"clear sha256:    {hashlib.sha256(clear).hexdigest()}")
    return approval, clear


def build_artifact(app_id, app_address, creator, tx_id, confirmed, approval, clear, source):
    return {
        "network": "algorand-testnet",
        "app_id": app_id,
        "app_address": app_address,
        "creator": creator,
        "creation_txid": tx_id,
        "confirmed_round": confirmed.get("confirmed-round", 0),
        "global_schema": {"num_uints": 8, "num_byte_slices": 8},
        "local_schema": {"num_uints": 2, "num_byte_slices": 0},
        "approval_sha256": hashlib.sha256(approval).hexdigest(),
        "clear_sha256": hashlib.sha256(clear).hexdigest(),
        "settings_source": source,
        "explorer_url": f"https://testnet.explorer.perawallet.app/application/{app_id}",
    }


def main():
    parser = argparse.ArgumentParser(description="Deploy the Delta-Neutral Adaptive Vault")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="compile and print program metadata without submitting a transaction",
    )
    parser.add_argument(
        "--write-artifact",
        action="store_true",
        help="write blockchain/artifacts/vault_deployment.json after confirmation",
    )
    args = parser.parse_args()
    if args.dry_run and args.write_artifact:
        parser.error("--dry-run cannot be combined with --write-artifact")

    algod_address, algod_token, sponsor_mn, source = load_settings()
    print(f"Settings source: {source}")
    print(f"Algod: {algod_address}")
    client = algod.AlgodClient(algod_token, algod_address)

    approval, clear = compile_programs(client)
    if args.dry_run:
        print("DRY RUN: compilation complete; no transaction submitted and no artifact written")
        return

    if not sponsor_mn:
        raise ValueError(
            "Sponsor mnemonic is missing (ALGORAND_SPONSOR_MNEMONIC / SPONSOR_MNEMONIC, "
            "or Settings.ALGORAND_SPONSOR_MNEMONIC)"
        )
    sponsor_sk = mnemonic.to_private_key(sponsor_mn.strip().strip('"').strip("'"))
    sponsor_addr = account.address_from_private_key(sponsor_sk)
    print(f"Deploying from sponsor account: {sponsor_addr}")

    sp = client.suggested_params()
    sp.flat_fee = True
    sp.fee = 1000

    txn = ApplicationCreateTxn(
        sender=sponsor_addr,
        sp=sp,
        on_complete=OnComplete.NoOpOC,
        approval_program=approval,
        clear_program=clear,
        global_schema=StateSchema(num_uints=8, num_byte_slices=8),
        local_schema=StateSchema(num_uints=2, num_byte_slices=0),
    )
    signed_txn = txn.sign(sponsor_sk)
    tx_id = client.send_transaction(signed_txn)
    print(f"Submitted ApplicationCreateTxn: {tx_id}")

    confirmed = wait_for_confirmation(client, tx_id, 4)
    app_id = confirmed.get("application-index")
    if not app_id:
        raise RuntimeError("ApplicationCreateTxn confirmed without an application-index")
    app_address = get_application_address(app_id)
    print(f"Vault deployed. App ID: {app_id}")
    print(f"Vault application address: {app_address}")
    print(f"Confirmed round: {confirmed.get('confirmed-round', 0)}")

    if args.write_artifact:
        artifact = build_artifact(
            app_id, app_address, sponsor_addr, tx_id, confirmed, approval, clear, source
        )
        ARTIFACT_PATH.parent.mkdir(parents=True, exist_ok=True)
        ARTIFACT_PATH.write_text(json.dumps(artifact, indent=2) + "\n")
        print(f"Artifact written to {ARTIFACT_PATH}")


if __name__ == "__main__":
    main()
