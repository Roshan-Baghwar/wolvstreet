"""PostgreSQL validation of the Student -> UserAccount link (b8d3e6f1a2c5).

Opt-in like tests/test_postgres_migrations.py: set WOLVS_TEST_POSTGRES_URL.
Every test builds its own temporary database and drops it afterwards.
"""
import uuid
from contextlib import contextmanager
from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.models import Student
from app.scripts.bootstrap_database import migration_head
from app.services.academy_participants import link_student_identity, reconcile_student_identities
from tests.test_postgres_identity_migration import run
from tests.test_postgres_migrations import POSTGRES_URL, alembic, catalog, temporary_database, upgrade_head


pytestmark = pytest.mark.skipif(
    not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL migration tests."
)

PRIOR_REVISION = "a3f1c9e7b2d4"
LINK_REVISION = "b8d3e6f1a2c5"
CREATED_AT = datetime(2026, 2, 1, 10, 0)

ADMIN, MEMBER, DUP_USER, LONE_USER = (uuid.UUID(int=n) for n in (1, 2, 3, 4))
STAFF_STUDENT, MEMBER_STUDENT, WALK_IN, DUP_A, DUP_B = (uuid.UUID(int=n) for n in (101, 102, 103, 104, 105))
PRODUCT, ENROLLMENT = uuid.UUID(int=201), uuid.UUID(int=301)


def links(url):
    return dict(run(url, "SELECT id, user_id FROM student"))


@contextmanager
def populated_prior_database():
    """A database at the prior revision with Academy history and every
    reconciliation case (matched, unmatched, ambiguous, identity-only)."""
    with temporary_database() as url:
        result = alembic(url, "upgrade", PRIOR_REVISION)
        assert result.returncode == 0, result.stderr[-4000:]
        run(url, (
            "INSERT INTO useraccount (id, email, hashed_password, full_name, status, created_at, updated_at) VALUES "
            "(:admin, 'founder@wolvstreet.example', 'x', 'Founder', 'ACTIVE', :at, :at), "
            "(:member, 'priya@example.com', 'x', 'Priya', 'DISABLED', :at, :at), "
            "(:dup, 'twin@example.com', 'x', 'Twin', 'ACTIVE', :at, :at), "
            "(:lone, 'identity-only@example.com', 'x', 'Identity Only', 'ACTIVE', :at, :at)"
        ), {"admin": ADMIN, "member": MEMBER, "dup": DUP_USER, "lone": LONE_USER, "at": CREATED_AT})
        run(url, "INSERT INTO userrole (user_id, role, created_at) VALUES (:admin, 'ADMIN', :at)",
            {"admin": ADMIN, "at": CREATED_AT})
        run(url, (
            "INSERT INTO student (id, full_name, email, phone, created_at) VALUES "
            "(:staff, 'Founder', 'Founder@WolvStreet.example', '1', :at), "
            "(:member, 'Priya', 'priya@example.com', '2', :at), "
            "(:walkin, 'Walk-in', 'walkin@example.com', '3', :at), "
            "(:a, 'Twin A', 'Twin@example.com', '4', :at), "
            "(:b, 'Twin B', 'twin@example.com', '5', :at)"
        ), {"staff": STAFF_STUDENT, "member": MEMBER_STUDENT, "walkin": WALK_IN, "a": DUP_A, "b": DUP_B, "at": CREATED_AT})
        run(url, (
            "INSERT INTO product (id, name, type, price, billing_cycle, duration_months, is_active) "
            "VALUES (:p, 'Academy', 'ACADEMY', 30000, 'ONE_TIME', 3, true)"
        ), {"p": PRODUCT})
        run(url, (
            "INSERT INTO enrollment (id, student_id, product_id, status, fee_amount, enrolled_at) "
            "VALUES (:e, :s, :p, 'ACTIVE', 30000, :at)"
        ), {"e": ENROLLMENT, "s": WALK_IN, "p": PRODUCT, "at": CREATED_AT})
        yield url


def test_existing_database_links_only_unambiguous_students_and_keeps_history():
    with populated_prior_database() as url:
        students_before = run(url, "SELECT id, full_name, email, phone, created_at FROM student ORDER BY id")
        enrollments_before = run(url, "SELECT id, student_id, product_id, status::text FROM enrollment")

        upgrade_head(url)

        assert catalog(url)["version"] == migration_head() == LINK_REVISION
        assert links(url) == {
            STAFF_STUDENT: ADMIN,     # identity email matches case-insensitively
            MEMBER_STUDENT: MEMBER,   # account status does not affect who the person is
            WALK_IN: None,            # no identity: preserved, unresolved
            DUP_A: None, DUP_B: None,  # two students, one identity: never guessed
        }
        assert run(url, "SELECT id, full_name, email, phone, created_at FROM student ORDER BY id") == students_before
        assert run(url, "SELECT id, student_id, product_id, status::text FROM enrollment") == enrollments_before
        assert run(url, "SELECT count(*) FROM userrole") == [(1,)]  # no role is granted by linking
        constraints = {name: definition for _, name, kind, definition in catalog(url)["constraints"] if kind == "f"}
        assert constraints["fk_student_user_id_useraccount"] == "FOREIGN KEY (user_id) REFERENCES useraccount(id)"
        assert constraints["enrollment_student_id_fkey"] == "FOREIGN KEY (student_id) REFERENCES student(id)"


def test_upgrade_is_idempotent_at_head():
    with populated_prior_database() as url:
        upgrade_head(url)
        before = catalog(url), links(url)
        upgrade_head(url)
        assert (catalog(url), links(url)) == before


def test_downgrade_is_lossless_or_refused():
    with populated_prior_database() as url:
        prior_catalog = catalog(url)
        upgrade_head(url)
        derived = links(url)

        result = alembic(url, "downgrade", PRIOR_REVISION)
        assert result.returncode == 0, result.stderr[-4000:]
        assert catalog(url) == prior_catalog
        upgrade_head(url)
        assert links(url) == derived

        engine = create_engine(url)
        try:
            with Session(engine) as session:
                link_student_identity(session, DUP_A, DUP_USER)
                session.commit()
        finally:
            engine.dispose()
        refused = alembic(url, "downgrade", PRIOR_REVISION)
        assert refused.returncode != 0
        assert "reconciled explicitly" in refused.stderr
        assert catalog(url)["version"] == LINK_REVISION
        assert links(url)[DUP_A] == DUP_USER


def test_service_reconciliation_agrees_with_the_migration_rule():
    with populated_prior_database() as url:
        upgrade_head(url)
        migrated = links(url)
        run(url, "UPDATE student SET user_id = NULL")
        engine = create_engine(url)
        try:
            with Session(engine) as session:
                reconcile_student_identities(session, apply=True)
        finally:
            engine.dispose()
        assert links(url) == migrated


def test_fresh_database_enforces_the_link_constraints():
    with temporary_database() as url:
        upgrade_head(url)
        engine = create_engine(url)
        try:
            with Session(engine) as session:
                session.add(Student(full_name="Ghost", email="ghost@example.com", phone="1", user_id=uuid.uuid4()))
                with pytest.raises(IntegrityError):  # must reference a real identity
                    session.commit()
            run(url, (
                "INSERT INTO useraccount (id, email, hashed_password, full_name, status, created_at, updated_at) "
                "VALUES (:id, 'one@example.com', 'x', 'One', 'ACTIVE', now(), now())"
            ), {"id": LONE_USER})
            with Session(engine) as session:
                session.add(Student(full_name="A", email="a@example.com", phone="1", user_id=LONE_USER))
                session.add(Student(full_name="B", email="b@example.com", phone="1", user_id=LONE_USER))
                with pytest.raises(IntegrityError):  # one Academy participant record per identity
                    session.commit()
            with Session(engine) as session:
                session.add(Student(full_name="Unlinked", email="c@example.com", phone="1"))
                session.add(Student(full_name="Unlinked 2", email="d@example.com", phone="1"))
                session.commit()  # any number of unresolved records
        finally:
            engine.dispose()
