"""Record an independently checked Indus balance and acknowledged ledger expenses."""
import math
from datetime import datetime, timezone
from uuid import uuid4

from .store import Store


def reconcile(store, balance, allowance, cap, observed_at, acknowledged_ids):
    now = datetime.now(timezone.utc)
    if (observed_at.tzinfo is None or not 0 <= (now - observed_at).total_seconds() <= 3600
            or not all(map(math.isfinite, (balance, allowance, cap)))
            or not 0 < cap <= 50 or not cap <= allowance <= balance - 350):
        raise ValueError("Provide a recent balance, protected allowance and bounded action cap.")
    verified_at = observed_at.timestamp()
    checkpoint = uuid4().hex
    with store.transaction() as db:
        previous = db.execute("SELECT max(verified_at) FROM provider_budget").fetchone()[0]
        if previous is not None and verified_at <= previous:
            raise ValueError("The observation must be newer than the last checkpoint.")
        db.execute("INSERT INTO provider_budget VALUES(?,?,?,?,?)",
                   (checkpoint, verified_at, balance, allowance, cap))
        for credit_id in set(acknowledged_ids):
            row = db.execute("SELECT status,created FROM credits WHERE id=?", (credit_id,)).fetchone()
            if (not row or row[1] > verified_at or not str(row[0]).isdecimal()
                    or not 200 <= int(row[0]) < 500 or int(row[0]) == 408):
                raise ValueError("An acknowledged reservation is missing, newer, or unresolved.")
            db.execute("INSERT INTO provider_reconciled VALUES(?,?) ON CONFLICT(credit_id) DO NOTHING",
                       (credit_id, checkpoint))


if __name__ == "__main__":
    import argparse
    import os
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--balance", required=True, type=float)
    parser.add_argument("--allowance", required=True, type=float)
    parser.add_argument("--action-cap", required=True, type=float)
    parser.add_argument("--observed-at", required=True, type=datetime.fromisoformat)
    parser.add_argument("--acknowledged", type=Path, help="Private file of confirmed ledger IDs, one per line.")
    args = parser.parse_args()
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith(("postgresql://", "postgres://")):
        parser.error("Load the authorized PostgreSQL configuration privately first.")
    identifiers = args.acknowledged.read_text().splitlines() if args.acknowledged else []
    reconcile(Store(url), args.balance, args.allowance, args.action_cap,
              args.observed_at, [line.strip() for line in identifiers if line.strip()])
    print("Provider budget checkpoint recorded.")
