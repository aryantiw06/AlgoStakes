"""Deployment script for AlgoStakes Staking Smart Contract on Algorand TestNet."""
import base64
import json
import os
import sys
from pathlib import Path

from algosdk import account, mnemonic
from algosdk.v2client import algod
from algosdk.transaction import (
    ApplicationCreateTxn,
    OnComplete,
    PaymentTxn,
    StateSchema,
    wait_for_confirmation,
)
from algosdk.logic import get_application_address
from dotenv import load_dotenv

load_dotenv()

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from blockchain.contracts.staking_contract import get_compiled_teal


def deploy_contract():
    algod_address = os.getenv("ALGORAND_ALGOD_ADDRESS", "https://testnet-api.algonode.cloud")
    algod_token = os.getenv("ALGORAND_ALGOD_TOKEN", "")
    sponsor_mn = os.getenv("ALGORAND_SPONSOR_MNEMONIC", "").strip().strip('"').strip("'")

    if not sponsor_mn:
        raise ValueError("ALGORAND_SPONSOR_MNEMONIC is not set in .env")

    # 1. Init Algod client and derive sponsor keypair
    client = algod.AlgodClient(algod_token, algod_address)
    sponsor_sk = mnemonic.to_private_key(sponsor_mn)
    sponsor_addr = account.address_from_private_key(sponsor_sk)

    print(f"Deploying from sponsor account: {sponsor_addr}")
    acct_info = client.account_info(sponsor_addr)
    balance_algo = acct_info.get("amount", 0) / 1e6
    print(f"Account balance: {balance_algo:.4f} ALGO")
    if balance_algo < 3.0:
        raise ValueError(
            f"Insufficient balance ({balance_algo} ALGO). "
            "Need at least 3 ALGO for deployment and initial pool funding."
        )

    # 2. Compile TEAL  — Algonode returns JSON with key 'result' (base64)
    print("Compiling TEAL programs...")
    app_teal, clear_teal = get_compiled_teal()
    print(f"PyTeal compilation OK — approval: {len(app_teal)} chars, clear: {len(clear_teal)} chars")

    app_resp = client.compile(app_teal)
    clear_resp = client.compile(clear_teal)
    print(f"Algod compile response keys: {list(app_resp.keys())}")

    # Algonode/Algod returns base64 in 'result', NOT hex in 'hex'
    app_bytes = base64.b64decode(app_resp["result"])
    clear_bytes = base64.b64decode(clear_resp["result"])
    print(f"App bytecode: {len(app_bytes)} bytes, Clear bytecode: {len(clear_bytes)} bytes")

    # 3. Build ApplicationCreate transaction
    # Global schema: 5 uints + 1 byte-slice (admin address)
    # Local schema:  6 uints + 0 byte-slices
    global_schema = StateSchema(num_uints=5, num_byte_slices=1)
    local_schema = StateSchema(num_uints=6, num_byte_slices=0)

    params = client.suggested_params()
    params.flat_fee = True
    params.fee = 1000  # 0.001 ALGO

    txn = ApplicationCreateTxn(
        sender=sponsor_addr,
        sp=params,
        on_complete=OnComplete.NoOpOC,
        approval_program=app_bytes,
        clear_program=clear_bytes,
        global_schema=global_schema,
        local_schema=local_schema,
    )

    signed_txn = txn.sign(sponsor_sk)
    tx_id = client.send_transaction(signed_txn)
    print(f"Submitted ApplicationCreateTxn: {tx_id}")

    confirmed_txn = wait_for_confirmation(client, tx_id, 4)
    app_id = confirmed_txn["application-index"]
    app_address = get_application_address(app_id)
    print(f"🎉 Staking Contract Deployed! App ID: {app_id}")
    print(f"Contract Application Account: {app_address}")

    # 4. Fund contract application account with 2.5 ALGO reserve
    print("Funding contract account with 2.5 ALGO reward reserve...")
    params = client.suggested_params()
    params.flat_fee = True
    params.fee = 1000

    fund_txn = PaymentTxn(
        sender=sponsor_addr,
        sp=params,
        receiver=app_address,
        amt=int(2.5 * 1e6),  # 2.5 ALGO in microAlgos
    )
    signed_fund = fund_txn.sign(sponsor_sk)
    fund_txid = client.send_transaction(signed_fund)
    wait_for_confirmation(client, fund_txid, 4)
    print(f"Contract funded! TxID: {fund_txid}")

    # 5. Persist deployment manifest
    artifacts_dir = Path(__file__).parent.parent / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "network": "algorand-testnet",
        "app_id": app_id,
        "app_address": app_address,
        "creator": sponsor_addr,
        "creation_txid": tx_id,
        "funding_txid": fund_txid,
        "explorer_url": f"https://testnet.explorer.perawallet.app/application/{app_id}",
        "creation_txn_explorer": f"https://testnet.explorer.perawallet.app/tx/{tx_id}",
    }

    manifest_path = artifacts_dir / "staking_deployment.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    print(f"\n✅ Deployment manifest saved to {manifest_path}")
    print(json.dumps(manifest, indent=2))
    return manifest


if __name__ == "__main__":
    deploy_contract()
