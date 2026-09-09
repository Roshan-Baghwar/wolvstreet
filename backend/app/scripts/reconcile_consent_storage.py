"""Report or reconcile legacy consent files without deleting anything."""
import argparse
import json

from sqlmodel import Session

from app.core.deps import engine
from app.services.consent_reconciliation import reconcile_consent_storage
from app.services.consent_storage import get_consent_document_storage


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="record checksums for existing unreconciled legacy files")
    args = parser.parse_args()
    with Session(engine) as session:
        report = reconcile_consent_storage(session, get_consent_document_storage(), apply=args.apply)
    print(json.dumps(report.__dict__, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
