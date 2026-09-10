"""Report or apply deterministic WOLVS Lab expiry/cancellation transitions."""
import argparse

from sqlmodel import Session

from app.core.deps import engine
from app.services.lab_membership import reconcile_memberships


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Persist the reported transitions. The default is a read-only report.",
    )
    args = parser.parse_args()
    with Session(engine) as session:
        checked, changes, recovered = reconcile_memberships(session, apply=args.apply)
        mode = "APPLIED" if args.apply else "DRY RUN"
        print(f"{mode}: checked={checked} transitions={len(changes)} paid_orders_recovered={recovered}")
        for change in changes:
            print(
                f"subscription={change.subscription_id} enrollment={change.enrollment_id} "
                f"{change.previous_status.value}->{change.next_status.value} reason={change.reason}"
            )


if __name__ == "__main__":
    main()
