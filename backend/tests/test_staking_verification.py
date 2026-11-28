"""Unit checks for deterministic staking math and strict Indexer reconciliation."""
import base64
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.services import staking_service
from backend.app.main import app
from backend.app.models.staking import StakingTransaction, UserStake
from backend.app.schemas.staking import RecordStakeRequest


def test_reward_calculation_uses_integer_microalgos():
    assert staking_service.calculate_reward_microalgos(10_000_000, 800, 31_536_000) == 800_000
    assert staking_service.calculate_reward_microalgos(10_000_000, 800, 0) == 0
    assert staking_service.calculate_reward_microalgos(10_000_000, 800, -1) == 0


def test_stake_reward_estimate_uses_utc_epoch_consistently():
    now_epoch = int(datetime.now(timezone.utc).timestamp())
    stake = UserStake(
        id="test-stake",
        wallet_address="RXEEXFNLWRPBGWEVMJFK6V2OTXAJ25S562FLV5JJUGFFN4ZCAODDT6PWDQ",
        plan_id=2,
        staked_amount_microalgos=10_000_000,
        lock_duration_seconds=600,
        apy_bps=1_400,
        stake_start_timestamp=now_epoch - 31_536_000,
        lock_expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1),
        stake_txid="T" * 52,
        app_id=staking_service.APP_ID,
        status="ACTIVE",
        total_claimed_microalgos=0,
        created_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    record = staking_service._orm_to_stake_record(stake)
    assert record.estimated_pending_reward_microalgos == 1_400_000
    assert record.is_withdrawable


def test_confirmed_group_requires_all_members_confirmed_together():
    idx = Mock()
    encoded_group_id = base64.b64encode(b"test-group-id").decode()
    idx.transaction.return_value = {"transaction": {"confirmed-round": 88, "group": encoded_group_id}}
    idx.search_transactions.return_value = {
        "transactions": [{"confirmed-round": 88}, {"confirmed-round": 88}]
    }
    with patch.object(staking_service, "_indexer_client", return_value=idx):
        txn, group = staking_service._confirmed_group("T" * 52)
    assert txn["confirmed-round"] == 88
    assert len(group) == 2
    idx.search_transactions.assert_called_with(group_id=b"test-group-id")

    idx.search_transactions.return_value["transactions"][1]["confirmed-round"] = 89
    with patch.object(staking_service, "_indexer_client", return_value=idx):
        with pytest.raises(ValueError, match="complete confirmed transaction group"):
            staking_service._confirmed_group("T" * 52)


def test_unconfirmed_transaction_is_rejected():
    idx = Mock()
    idx.transaction.return_value = {"transaction": {"confirmed-round": 0}}
    with patch.object(staking_service, "_indexer_client", return_value=idx):
        with pytest.raises(ValueError, match="not confirmed"):
            staking_service._confirmed_group("T" * 52)


def test_app_call_must_match_sender_app_and_selector():
    selector = base64.b64encode(b"claim").decode()
    transaction = {
        "confirmed-round": 100,
        "sender": "WALLET",
        "tx-type": "appl",
        "application-transaction": {
            "application-id": staking_service.APP_ID,
            "application-args": [selector],
        },
    }
    with patch.object(staking_service, "_confirmed_group", return_value=(transaction, [transaction])):
        result, _ = staking_service._verified_app_call("T" * 52, "WALLET", b"claim")
        assert result is transaction
        with pytest.raises(ValueError, match="requested staking app call"):
            staking_service._verified_app_call("T" * 52, "OTHER", b"claim")
        with pytest.raises(ValueError, match="requested staking app call"):
            staking_service._verified_app_call("T" * 52, "WALLET", b"withdraw")


def test_stake_start_time_comes_from_confirmed_contract_state_delta():
    txn = {
        "round-time": 1_795_868_133,
        "local-state-delta": [{
            "address": "WALLET",
            "delta": [{"key": base64.b64encode(b"start_time").decode(),
                       "value": {"action": 2, "uint": 1_795_868_131}}],
        }],
    }
    assert staking_service._local_state_uint(txn, "WALLET", b"start_time") == 1_795_868_131
    with pytest.raises(ValueError, match="no integer local-state value"):
        staking_service._local_state_uint(txn, "OTHER", b"start_time")


@pytest.mark.asyncio
async def test_historical_stake_reconciliation_preserves_confirmed_fields():
    wallet = "RXEEXFNLWRPBGWEVMJFK6V2OTXAJ25S562FLV5JJUGFFN4ZCAODDT6PWDQ"
    txid = "PMBGUMCB3BJEOLIXMYO7TVRULB5T2UHFAIQRQHL7YZKFQC7CXOCA"
    optin_txid = "IBPSENIBWK4QVSJXFZJ35SYUKYO2KJ2EBC62P6KS33XDCLB3A3GA"
    confirmed_start = 1_795_868_131
    txn = {
        "confirmed-round": 69_696_665,
        "round-time": 1_795_868_133,
        "application-transaction": {
            "application-id": 777510325,
            "application-args": [base64.b64encode(b"stake").decode(),
                                 base64.b64encode((2).to_bytes(8, "big")).decode()],
        },
        "local-state-delta": [{
            "address": wallet,
            "delta": [{"key": base64.b64encode(b"start_time").decode(),
                       "value": {"action": 2, "uint": confirmed_start}}],
        }],
    }
    group = [
        {"tx-type": "pay", "sender": wallet, "payment-transaction": {
            "receiver": staking_service.APP_ADDRESS, "amount": 5_000_000,
        }},
        {"tx-type": "appl", "sender": wallet, "application-transaction": {
            "application-id": 777510325,
        }},
    ]
    db = Mock()
    db.get = AsyncMock(side_effect=[None, None])
    db.add = Mock()
    db.flush = AsyncMock()
    connection = SimpleNamespace(id="wallet-row", is_active=True, connected_at=datetime(2026, 1, 1))

    with patch.object(staking_service, "_verified_app_call", return_value=(txn, group)), \
            patch.object(staking_service, "verify_transaction_on_chain", new=AsyncMock(return_value={
                "confirmed-round": 69_696_658,
                "sender": wallet,
                "tx-type": "appl",
                "application-transaction": {"application-id": 777510325, "on-completion": "optin"},
            })), \
            patch.object(staking_service, "upsert_wallet_connection", new=AsyncMock(return_value=connection)), \
            patch.object(staking_service, "_orm_to_stake_record", side_effect=lambda record: record):
        result = await staking_service.record_stake(db, RecordStakeRequest(
            wallet_address=wallet, plan_id=2, staked_amount_microalgos=5_000_000,
            stake_txid=txid, optin_txid=optin_txid, stake_start_timestamp=1,
        ))

    assert result.stake_txid == txid
    assert result.plan_id == 2
    assert result.staked_amount_microalgos == 5_000_000
    assert result.stake_start_timestamp == confirmed_start
    assert result.lock_expires_at == datetime.fromtimestamp(confirmed_start + 600, timezone.utc).replace(tzinfo=None)
    tx_records = [entry.args[0] for entry in db.add.call_args_list if isinstance(entry.args[0], StakingTransaction)]
    assert any(row.txid == txid and row.confirmed_round == 69_696_665 for row in tx_records)
    assert any(row.txid == optin_txid and row.confirmed_round == 69_696_658 for row in tx_records)


@pytest.mark.asyncio
async def test_repeated_stake_reconciliation_returns_existing_record_without_recredit():
    wallet = "RXEEXFNLWRPBGWEVMJFK6V2OTXAJ25S562FLV5JJUGFFN4ZCAODDT6PWDQ"
    existing_tx = StakingTransaction(txid="T" * 52, tx_type="stake", wallet_address="WALLET")
    existing_tx.wallet_address = wallet
    existing_stake = SimpleNamespace(wallet_address=wallet, stake_txid="T" * 52)
    query_result = Mock()
    query_result.scalars.return_value.first.return_value = existing_stake
    db = Mock()
    db.get = AsyncMock(return_value=existing_tx)
    db.execute = AsyncMock(return_value=query_result)
    db.add = Mock()

    with patch.object(staking_service, "_orm_to_stake_record", return_value=existing_stake), \
            patch.object(staking_service, "_verified_app_call") as chain_verification:
        result = await staking_service.record_stake(db, RecordStakeRequest(
            wallet_address=wallet, plan_id=2, staked_amount_microalgos=5_000_000,
            stake_txid="T" * 52, stake_start_timestamp=1,
        ))

    assert result is existing_stake
    db.add.assert_not_called()
    chain_verification.assert_not_called()


def test_inner_payout_is_read_from_confirmed_inner_payment():
    txn = {"inner-txns": [{
        "tx-type": "pay",
        "payment-transaction": {"receiver": "WALLET", "amount": 123_456},
    }]}
    assert staking_service._inner_payment_amount(txn, "WALLET") == 123_456
    with pytest.raises(ValueError, match="no matching on-chain payout"):
        staking_service._inner_payment_amount(txn, "OTHER")


@pytest.mark.asyncio
async def test_staking_info_and_estimate_use_deployed_testnet_configuration():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        info = await client.get("/api/v1/staking/info")
        assert info.status_code == 200
        assert info.json()["app_id"] == staking_service.APP_ID
        assert info.json()["network"] == "algorand-testnet"

        estimate = await client.get(
            "/api/v1/staking/estimate",
            params={"plan_id": 1, "principal_microalgos": 10_000_000, "duration_seconds": 31_536_000},
        )
        assert estimate.status_code == 200
        assert estimate.json()["estimated_reward_microalgos"] == 800_000

        invalid = await client.post(
            "/api/v1/staking/wallet/connect",
            json={"wallet_address": "A" * 58},
        )
        assert invalid.status_code == 422
