"""Read-only Indexer audit of the staking app deployed before the current manifest."""
import base64
import json
from pathlib import Path
import sys

from algosdk.v2client import indexer

sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from backend.app.core.config import get_settings


LEGACY_APP_ID = 777508563


def main() -> None:
    settings = get_settings()
    client = indexer.IndexerClient(settings.ALGORAND_INDEXER_TOKEN, settings.ALGORAND_INDEXER_ADDRESS)
    counts = {"stake": 0, "claim": 0, "withdraw": 0, "optin": 0}
    token = None
    while True:
        result = client.search_transactions(application_id=LEGACY_APP_ID, txn_type="appl", limit=1000, next_page=token)
        for txn in result.get("transactions", []):
            app_txn = txn.get("application-transaction", {})
            args = app_txn.get("application-args", [])
            selector = base64.b64decode(args[0]).decode("utf-8", errors="ignore") if args else ""
            if selector in counts:
                counts[selector] += 1
            if app_txn.get("on-completion") == "optin":
                counts["optin"] += 1
        token = result.get("next-token")
        if not token:
            break

    print(json.dumps({"legacy_app_id": LEGACY_APP_ID, "confirmed_app_calls": counts}, sort_keys=True))
    if counts["stake"]:
        print("Legacy stake calls exist; those positions must remain visible and use the legacy contract for exits.")


if __name__ == "__main__":
    main()
