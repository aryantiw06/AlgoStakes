"""Verification test for live Algorand TestNet connectivity, sponsor account, and indexer."""
import pytest
from algosdk import account, mnemonic
from algosdk.v2client import algod, indexer
from algosdk.transaction import PaymentTxn, wait_for_confirmation
from backend.app.core.config import get_settings

settings = get_settings()


@pytest.mark.asyncio
async def test_algorand_connectivity_and_sponsor():
    # 1. Algod connectivity
    algod_client = algod.AlgodClient(
        algod_token=settings.ALGORAND_ALGOD_TOKEN,
        algod_address=settings.ALGORAND_ALGOD_ADDRESS,
    )
    status = algod_client.status()
    assert "last-round" in status
    assert status["last-round"] > 0
    print("Algod connected. Current round:", status["last-round"])

    # 2. Sponsor account derivation
    assert settings.ALGORAND_SPONSOR_MNEMONIC, "Sponsor mnemonic must be set in .env"
    mn = settings.ALGORAND_SPONSOR_MNEMONIC.strip().strip('"').strip("'")
    sk = mnemonic.to_private_key(mn)
    sponsor_addr = account.address_from_private_key(sk)
    assert len(sponsor_addr) == 58
    print("Sponsor Address:", sponsor_addr)

    # 3. Sponsor account balance
    acct_info = algod_client.account_info(sponsor_addr)
    microalgos = acct_info.get("amount", 0)
    assert microalgos >= 1_000_000, f"Sponsor account must have at least 1 ALGO, has {microalgos / 1e6} ALGO"
    print(f"Sponsor Balance: {microalgos / 1e6} ALGO")

    # 4. Indexer connectivity & history
    idx_client = indexer.IndexerClient(
        indexer_token=settings.ALGORAND_INDEXER_TOKEN,
        indexer_address=settings.ALGORAND_INDEXER_ADDRESS,
    )
    txns = idx_client.search_transactions_by_address(sponsor_addr, limit=5)
    assert "transactions" in txns
    print("Recent transactions count:", len(txns["transactions"]))
