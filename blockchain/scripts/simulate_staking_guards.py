"""Read-only simulations of deployed contract rejection paths; submits no transactions."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from algosdk import account, mnemonic
from algosdk.atomic_transaction_composer import AtomicTransactionComposer, EmptySigner, TransactionWithSigner
from algosdk.transaction import ApplicationNoOpTxn, PaymentTxn
from algosdk.v2client import algod, models

from backend.app.core.config import get_settings


def _simulate(client, transactions):
    composer = AtomicTransactionComposer()
    for txn in transactions:
        composer.add_transaction(TransactionWithSigner(txn, EmptySigner()))
    return composer.simulate(client, models.SimulateRequest(txn_groups=[], allow_empty_signatures=True))


def _failure(result) -> str:
    message = getattr(result, "failure_message", "")
    if not message:
        response = getattr(result, "simulate_response", {})
        message = response.get("txn-groups", [{}])[0].get("failure-message", "")
    return message.lower()


def main() -> None:
    settings = get_settings()
    manifest = json.loads((Path(__file__).parent.parent / "artifacts" / "staking_deployment.json").read_text())
    if manifest.get("network") != "algorand-testnet" or int(manifest["app_id"]) != 777510325:
        raise RuntimeError("Unexpected staking deployment; refusing simulation")
    if not settings.ALGORAND_SPONSOR_MNEMONIC:
        raise RuntimeError("Sponsor configuration is required to select a funded simulation sender")

    client = algod.AlgodClient(settings.ALGORAND_ALGOD_TOKEN, settings.ALGORAND_ALGOD_ADDRESS)
    sender = account.address_from_private_key(mnemonic.to_private_key(settings.ALGORAND_SPONSOR_MNEMONIC.strip()))
    local_apps = client.account_info(sender).get("apps-local-state", [])
    if any(int(app.get("id", 0)) == int(manifest["app_id"]) for app in local_apps):
        raise RuntimeError("Simulation sender is opted in; cannot use it for the no-opt-in guard check")

    params = client.suggested_params()
    params.flat_fee = True
    params.fee = 1000
    payment = PaymentTxn(sender, params, manifest["app_address"], 1_000_000)
    invalid_stake = ApplicationNoOpTxn(
        sender, params, int(manifest["app_id"]), app_args=[b"stake", (99).to_bytes(8, "big")]
    )
    grouped = [payment, invalid_stake]
    try:
        invalid_plan_result = _simulate(client, grouped)
        invalid_plan_failure = _failure(invalid_plan_result)
    except Exception as exc:
        invalid_plan_failure = str(exc).lower()
    if "assert" not in invalid_plan_failure and "logic eval" not in invalid_plan_failure:
        raise AssertionError(f"Invalid plan was not rejected by the deployed contract: {invalid_plan_failure!r}")

    params = client.suggested_params()
    params.flat_fee = True
    params.fee = 1000
    below_min_payment = PaymentTxn(sender, params, manifest["app_address"], 999_999)
    valid_plan_stake = ApplicationNoOpTxn(
        sender, params, int(manifest["app_id"]), app_args=[b"stake", (1).to_bytes(8, "big")]
    )
    try:
        below_min_result = _simulate(client, [below_min_payment, valid_plan_stake])
        below_min_failure = _failure(below_min_result)
    except Exception as exc:
        below_min_failure = str(exc).lower()
    if "assert" not in below_min_failure and "logic eval" not in below_min_failure:
        raise AssertionError(f"Below-minimum deposit was not rejected: {below_min_failure!r}")

    params = client.suggested_params()
    params.flat_fee = True
    params.fee = 2000
    unauthorized_claim = ApplicationNoOpTxn(
        sender, params, int(manifest["app_id"]), app_args=[b"claim"]
    )
    try:
        claim_result = _simulate(client, [unauthorized_claim])
        claim_failure = _failure(claim_result)
    except Exception as exc:
        claim_failure = str(exc).lower()
    if not claim_failure:
        raise AssertionError("Claim from a non-opted-in account was not rejected")

    params = client.suggested_params()
    params.flat_fee = True
    params.fee = 2000
    unauthorized_withdraw = ApplicationNoOpTxn(
        sender, params, int(manifest["app_id"]), app_args=[b"withdraw"]
    )
    try:
        withdraw_result = _simulate(client, [unauthorized_withdraw])
        withdraw_failure = _failure(withdraw_result)
    except Exception as exc:
        withdraw_failure = str(exc).lower()
    if not withdraw_failure:
        raise AssertionError("Withdraw from a non-opted-in account was not rejected")

    print("Deployed contract simulations passed: invalid plan, below-minimum deposit, non-opted-in claim, and non-opted-in withdrawal rejected; no transactions broadcast.")


if __name__ == "__main__":
    main()
