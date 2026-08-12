"""Create an admin account. Run manually, once, from the server / your machine:

    python -m app.scripts.create_admin

You'll be prompted for email, full name, and password. There is no public
API endpoint that does this — that's intentional, since only people who
already have access to run this script should be able to create admin
accounts.
"""
import getpass

from sqlmodel import Session, create_engine, select

from app.core.config import get_settings
from app.core.security import hash_password
from app.models import AdminUser
from app import models  # noqa: F401 — registers all tables before create_all

settings = get_settings()


def main() -> None:
    from sqlmodel import SQLModel

    engine = create_engine(settings.DATABASE_URL)
    SQLModel.metadata.create_all(engine)

    email = input("Admin email: ").strip().lower()
    full_name = input("Full name: ").strip()
    password = getpass.getpass("Password: ")
    confirm = getpass.getpass("Confirm password: ")

    if password != confirm:
        print("Passwords don't match. Aborting.")
        return
    if len(password) < 8:
        print("Password should be at least 8 characters. Aborting.")
        return

    with Session(engine) as session:
        existing = session.exec(select(AdminUser).where(AdminUser.email == email)).first()
        if existing:
            print(f"An admin with email {email} already exists. Aborting.")
            return

        admin = AdminUser(email=email, full_name=full_name, hashed_password=hash_password(password))
        session.add(admin)
        session.commit()
        print(f"Admin account created: {email}")


if __name__ == "__main__":
    main()