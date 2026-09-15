"""Report or security-clear legacy consent PDFs. Dry-run is the default."""
import argparse
import json

from sqlmodel import Session

from app.core.deps import engine
from app.services.consent_security_reconciliation import reconcile_consent_artifact_security
from app.services.consent_storage import get_consent_document_storage, get_consent_quarantine_storage
from app.services.malware_scanner import get_malware_scanner


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="persist proposed security transitions")
    parser.add_argument("--limit", type=int, default=100, choices=range(1, 1001), metavar="1..1000")
    args = parser.parse_args()
    with Session(engine) as session:
        report = reconcile_consent_artifact_security(
            session, get_consent_document_storage(), get_consent_quarantine_storage(),
            get_malware_scanner(), apply=args.apply, limit=args.limit,
        )
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
