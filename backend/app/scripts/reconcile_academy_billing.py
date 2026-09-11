"""Report or apply conservative Academy payment-to-order reconciliation."""

import argparse
import json

from sqlmodel import Session

from app.core.deps import engine
from app.services.academy_billing import reconcile_academy_billing


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Persist unambiguous classifications.")
    parser.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("--limit must be between 1 and 1000")
    with Session(engine) as session:
        report = reconcile_academy_billing(session, apply=args.apply, limit=args.limit)
    print(json.dumps({"apply": args.apply, **report.__dict__}, default=str, indent=2))


if __name__ == "__main__":
    main()
