"""Report or apply links between legacy Academy Student records and UserAccount identities."""
import argparse
from uuid import UUID

from sqlmodel import Session

from app.core.deps import engine
from app.services.academy_participants import (
    StudentIdentityLinkError,
    link_student_identity,
    reconcile_student_identities,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Persist unambiguous email matches; default is dry-run.")
    parser.add_argument("--link-student", type=UUID, help="Explicitly link this student (requires --to-user).")
    parser.add_argument("--to-user", type=UUID, help="Identity to link --link-student to.")
    args = parser.parse_args()
    if (args.link_student is None) != (args.to_user is None):
        parser.error("--link-student and --to-user must be given together")

    with Session(engine) as session:
        if args.link_student is not None:
            try:
                link_student_identity(session, args.link_student, args.to_user)
            except StudentIdentityLinkError as error:
                parser.exit(1, f"refused reason={error.reason}: {error}\n")
            session.commit()
            print(f"LINKED: student={args.link_student} user={args.to_user}")
            return

        report = reconcile_student_identities(session, apply=args.apply)
        print(f"{'APPLIED' if args.apply else 'DRY RUN'}: checked={report.checked} already_linked={report.already_linked} "
              f"linked={len(report.linked)} unresolved={len(report.unresolved)}")
        for candidate in report.linked:
            print(f"link student={candidate.student_id} user={candidate.user_id}")
        for candidate in report.unresolved:
            print(f"unresolved student={candidate.student_id} reason={candidate.resolution.value}")


if __name__ == "__main__":
    main()
