"""Report or apply deterministic Academy term and course-end transitions."""
import argparse
from datetime import datetime
from uuid import UUID

from sqlmodel import Session

from app.core.deps import engine
from app.services.academy_lifecycle import reconcile_academy_terms


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Persist deterministic changes; default is dry-run.")
    parser.add_argument("--enrollment-id", type=UUID)
    parser.add_argument("--cohort-id", type=UUID)
    parser.add_argument("--due-before", type=datetime.fromisoformat)
    parser.add_argument("--limit", type=int, default=200)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error("--limit must be between 1 and 1000")
    with Session(engine) as session:
        report = reconcile_academy_terms(session, apply=args.apply, enrollment_id=args.enrollment_id,
            cohort_id=args.cohort_id, due_before=args.due_before, limit=args.limit)
        print(f"{'APPLIED' if args.apply else 'DRY RUN'}: checked={report.checked} terms={len(report.terms_created)} completed={len(report.due_completed)} ambiguous={len(report.ambiguous)} failed={len(report.failed)}")
        for enrollment_id in report.terms_created:
            print(f"term enrollment={enrollment_id}")
        for enrollment_id in report.due_completed:
            print(f"completion_due enrollment={enrollment_id}")
        for enrollment_id in report.ambiguous:
            print(f"ambiguous enrollment={enrollment_id} reason=legacy_academy_term_reconciliation_required")
        for failure in report.failed:
            print(f"failed enrollment={failure['enrollment_id']} reason={failure['reason']}")


if __name__ == "__main__":
    main()
