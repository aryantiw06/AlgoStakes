"""Read-only verification of a deployed Delta-Neutral Adaptive Vault.

Compares the on-chain approval program against the checked-in PyTeal source.
Accepts an app id directly or reads one from a deployment artifact.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import sys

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
DEFAULT_ARTIFACT = REPO_ROOT / "blockchain" / "artifacts" / "vault_deployment.json"


def load_settings():
    """Return (algod_address, algod_token, source)."""
    try:
        from backend.app.core.config import get_settings

        settings = get_settings()
        address = getattr(settings, "ALGORAND_ALGOD_ADDRESS", DEFAULT_ALGOD_ADDRESS)
        token = getattr(settings, "ALGORAND_ALGOD_TOKEN", "")
        source = "backend.app.core.config"
    except Exception:
        address = None
        token = None
        source = "environment"

    address = address or os.getenv("ALGORAND_ALGOD_ADDRESS", DEFAULT_ALGOD_ADDRESS)
    token = token if token is not None else os.getenv("ALGORAND_ALGOD_TOKEN", os.getenv("ALGORAND_TOKEN", ""))
    return address, token, source


def resolve_app_id(app_id_arg, artifact_path):
    if app_id_arg is not None:
        return int(app_id_arg)
    manifest = json.loads(Path(artifact_path).read_text())
    app_id = int(manifest.get("app_id", 0))
    if app_id <= 0:
        raise RuntimeError("Artifact does not contain a deployed app_id (got 0)")
    return app_id


def main():
    parser = argparse.ArgumentParser(description="Verify a deployed adaptive vault program")
    parser.add_argument("app_id", nargs="?", type=int, help="application id (or read from artifact)")
    parser.add_argument(
        "--artifact",
        default=str(DEFAULT_ARTIFACT),
        help="deployment artifact to read when no app id is given",
    )
    args = parser.parse_args()

    app_id = resolve_app_id(args.app_id, args.artifact)
    algod_address, algod_token, source = load_settings()
    print(f"Settings source: {source}")
    client = algod.AlgodClient(algod_token, algod_address)

    status = client.status()
    if not status.get("last-round"):
        raise RuntimeError("Algod did not return a valid last round")

    approval_teal, clear_teal = get_compiled_teal()
    local_approval = base64.b64decode(client.compile(approval_teal)["result"])
    local_clear = base64.b64decode(client.compile(clear_teal)["result"])

    params = client.application_info(app_id)["params"]
    deployed_approval = base64.b64decode(params["approval-program"])
    deployed_clear = base64.b64decode(params["clear-state-program"])

    approval_ok = deployed_approval == local_approval
    clear_ok = deployed_clear == local_clear
    print(f"app_id={app_id}, round={status['last-round']}")
    print(f"approval: {'MATCH' if approval_ok else 'MISMATCH'}")
    print(f"clear:    {'MATCH' if clear_ok else 'MISMATCH'}")
    print("MATCH" if approval_ok and clear_ok else "MISMATCH")
    if not (approval_ok and clear_ok):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
