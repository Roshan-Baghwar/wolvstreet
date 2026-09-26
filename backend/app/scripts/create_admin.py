"""Create an administrator identity (a UserAccount holding the ADMIN role). Run manually, once, from the server / your machine:

    python -m app.scripts.create_admin

You'll be prompted for email, full name, and password. There is no public
API endpoint that does this — that's intentional, since only people who
already have access to run this script should be able to create admin
accounts.
"""
import getpass
from pydantic import EmailStr, TypeAdapter, ValidationError

from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, create_engine

from app.core.config import get_settings
from app.models import IdentityRole
from app.services.identity import create_user, find_user_by_email

settings = get_settings()


def main() -> None:
    engine = create_engine(settings.DATABASE_URL)
    if not inspect(engine).has_table("alembic_version") or not inspect(engine).has_table("userrole"):
        raise RuntimeError("Provision the database first; see docs/academy-database-provisioning.md.")

    email = input("Admin email: ").strip().lower()
    full_name = input("Full name: ").strip()
    try:
        email = str(TypeAdapter(EmailStr).validate_python(email))
    except ValidationError:
        raise SystemExit("A valid admin email is required.")
    if not full_name:
        raise SystemExit("Full name is required.")
    password = getpass.getpass("Password: ")
    confirm = getpass.getpass("Confirm password: ")

    if password != confirm:
        raise SystemExit("Passwords don't match. Aborting.")
    if len(password) < 8:
        raise SystemExit("Password should be at least 8 characters. Aborting.")
    if len(password.encode("utf-8")) > 72:
        raise SystemExit("Password exceeds bcrypt's 72-byte limit. Aborting.")
    if settings.ENVIRONMENT in {"production", "staging"} and len(password) < 12:
        raise SystemExit("Production admin passwords require at least 12 characters.")

    with Session(engine) as session:
        # An existing identity is never silently promoted to administrator.
        if find_user_by_email(session, email):
            raise SystemExit("An account with that email already exists. Aborting.")

        create_user(session, email=email, password=password, full_name=full_name, roles=[IdentityRole.ADMIN])
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise SystemExit("Admin could not be created; check for an existing email.")
        print(f"Admin account created: {email}")


if __name__ == "__main__":
    main()
