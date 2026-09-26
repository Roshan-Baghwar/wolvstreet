"""Identity -> Academy participant boundary (migration b8d3e6f1a2c5).

``UserAccount`` is the identity; ``Student`` is the legacy Academy participant
record, optionally linked through ``student.user_id``. PostgreSQL coverage of
the same migration lives in tests/test_postgres_student_identity_migration.py.
"""
import ast
import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine as sa_create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import IdentityRole, Student
from app.services.academy_participants import (
    StudentIdentityLinkError,
    StudentIdentityResolution,
    academy_participant_for_user,
    link_student_identity,
    plan_student_identity_reconciliation,
    reconcile_student_identities,
)
from app.services.identity import create_user
from app.services.lab_eligibility import evaluate_lab_eligibility
from tests.identity_helpers import admin_account


BACKEND = Path(__file__).resolve().parents[1]
PRIOR_REVISION = "a3f1c9e7b2d4"
LINK_REVISION = "b8d3e6f1a2c5"
MIGRATION = BACKEND / "alembic" / "versions" / "b8d3e6f1a2c5_link_student_to_user_identity.py"

MATCHED_USER, OTHER_USER, DUP_USER, LONE_USER = (uuid.UUID(int=n) for n in (1, 2, 3, 4))
MATCHED_STUDENT, UNMATCHED_STUDENT, DUP_A, DUP_B = (uuid.UUID(int=n) for n in (101, 102, 103, 104))


# ---------------------------------------------------------------- migration

def migration_config(connection) -> Config:
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    config.attributes["connection"] = connection
    return config


@pytest.fixture
def legacy_connection():
    """A SQLite database with only the tables this revision touches, at the
    prior revision, holding every reconciliation case."""
    engine = sa_create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE useraccount (id CHAR(32) PRIMARY KEY, email VARCHAR NOT NULL UNIQUE)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE student (id CHAR(32) PRIMARY KEY, full_name VARCHAR NOT NULL, email VARCHAR NOT NULL, "
            "phone VARCHAR NOT NULL, created_at DATETIME NOT NULL)"
        )
        connection.exec_driver_sql("CREATE UNIQUE INDEX ix_student_email ON student (email)")
        connection.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)")
        connection.execute(text("INSERT INTO alembic_version VALUES (:rev)"), {"rev": PRIOR_REVISION})
        connection.execute(text("INSERT INTO useraccount VALUES (:id, :email)"), [
            {"id": MATCHED_USER.hex, "email": "asha@example.com"},
            {"id": OTHER_USER.hex, "email": "other@example.com"},
            {"id": DUP_USER.hex, "email": "dup@example.com"},
            {"id": LONE_USER.hex, "email": "identity-only@example.com"},  # identity with no Academy record
        ])
        connection.execute(text("INSERT INTO student VALUES (:id, :name, :email, '1', '2026-01-01 00:00:00')"), [
            {"id": MATCHED_STUDENT.hex, "name": "Asha", "email": " Asha@Example.com"},  # case/space differences only
            {"id": UNMATCHED_STUDENT.hex, "name": "Walk-in", "email": "walkin@example.com"},  # no identity
            {"id": DUP_A.hex, "name": "Dup A", "email": "Dup@example.com"},  # ambiguous: two students,
            {"id": DUP_B.hex, "name": "Dup B", "email": "dup@example.com"},  # one identity
        ])
    with engine.connect() as connection:
        yield connection
    engine.dispose()


def links(connection) -> dict:
    return {uuid.UUID(sid): uuid.UUID(uid) if uid else None
            for sid, uid in connection.execute(text("SELECT id, user_id FROM student"))}


def students(connection) -> list:
    return sorted(connection.execute(text("SELECT id, full_name, email, phone, created_at FROM student")).all())


def version(connection) -> str:
    return connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def test_upgrade_links_only_unambiguous_matches_and_preserves_rows(legacy_connection):
    before = students(legacy_connection)
    command.upgrade(migration_config(legacy_connection), LINK_REVISION)

    assert version(legacy_connection) == LINK_REVISION
    assert students(legacy_connection) == before  # ids and data untouched
    assert links(legacy_connection) == {
        MATCHED_STUDENT: MATCHED_USER,
        UNMATCHED_STUDENT: None,
        DUP_A: None,
        DUP_B: None,
    }
    columns = {c["name"]: c for c in inspect(legacy_connection).get_columns("student")}
    assert columns["user_id"]["nullable"] is True
    foreign_keys = inspect(legacy_connection).get_foreign_keys("student")
    assert [(fk["name"], fk["referred_table"], fk["constrained_columns"]) for fk in foreign_keys] == [
        ("fk_student_user_id_useraccount", "useraccount", ["user_id"]),
    ]
    indexes = {ix["name"]: ix for ix in inspect(legacy_connection).get_indexes("student")}
    assert indexes["uq_student_user_id"]["unique"] and indexes["ix_student_email"]["unique"]


def test_upgrade_is_idempotent_and_backfill_rerun_changes_nothing(legacy_connection):
    config = migration_config(legacy_connection)
    command.upgrade(config, LINK_REVISION)
    first = links(legacy_connection)
    command.upgrade(config, LINK_REVISION)
    assert links(legacy_connection) == first

    spec = importlib.util.spec_from_file_location("link_migration", MIGRATION)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    legacy_connection.execute(text(migration.BACKFILL_SQL))
    assert links(legacy_connection) == first


def test_downgrade_drops_derivable_links_and_reupgrade_restores_them(legacy_connection):
    config = migration_config(legacy_connection)
    command.upgrade(config, LINK_REVISION)
    first = links(legacy_connection)

    command.downgrade(config, PRIOR_REVISION)
    assert version(legacy_connection) == PRIOR_REVISION
    assert "user_id" not in {c["name"] for c in inspect(legacy_connection).get_columns("student")}
    assert "uq_student_user_id" not in {ix["name"] for ix in inspect(legacy_connection).get_indexes("student")}

    command.upgrade(config, LINK_REVISION)
    assert links(legacy_connection) == first


def test_downgrade_refuses_to_discard_explicit_links(legacy_connection):
    config = migration_config(legacy_connection)
    command.upgrade(config, LINK_REVISION)
    # An operator resolved the ambiguous pair by hand; email cannot re-derive it.
    legacy_connection.execute(text("UPDATE student SET user_id = :u WHERE id = :s"), {"u": DUP_USER.hex, "s": DUP_A.hex})

    with pytest.raises(RuntimeError, match="reconciled explicitly"):
        command.downgrade(config, PRIOR_REVISION)
    assert version(legacy_connection) == LINK_REVISION
    assert links(legacy_connection)[DUP_A] == DUP_USER


def test_migration_is_additive_and_leaves_student_foreign_keys_alone():
    source = MIGRATION.read_text()
    tree = ast.parse(source)
    assert 'down_revision = "a3f1c9e7b2d4"' in source
    calls = {node.func.attr for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
    assert not calls & {"drop_table", "rename_table", "alter_column"}
    assert "enrollment" not in source.lower()


# ------------------------------------------------------ service and API

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


@pytest.fixture
def session():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def add_student(session, email, name="Student"):
    student = Student(full_name=name, email=email, phone="1")
    session.add(student)
    session.commit()
    return student


def add_identity(session, email, *roles):
    user = create_user(session, email=email, password="identity-password", full_name="Identity", roles=roles)
    session.commit()
    return user


def test_reconciliation_classifies_every_case_and_applies_only_matches(session):
    matched = add_student(session, "Asha@Example.com")
    unmatched = add_student(session, "walkin@example.com")
    dup_a, dup_b = add_student(session, "Dup@example.com"), add_student(session, "dup@example.com")
    explicit = add_student(session, "different-address@example.com")
    shadow = add_student(session, "held@example.com")  # its identity is already linked elsewhere
    asha = add_identity(session, "asha@example.com", IdentityRole.MEMBER)
    add_identity(session, "dup@example.com")
    held = add_identity(session, "held@example.com")
    lone = add_identity(session, "identity-only@example.com")
    link_student_identity(session, explicit.id, held.id)
    session.commit()

    dry = reconcile_student_identities(session)
    assert (dry.checked, dry.already_linked) == (6, 1)
    assert [(c.student_id, c.user_id) for c in dry.linked] == [(matched.id, asha.id)]
    assert {c.student_id: c.resolution for c in dry.unresolved} == {
        unmatched.id: StudentIdentityResolution.NO_MATCHING_IDENTITY,
        dup_a.id: StudentIdentityResolution.AMBIGUOUS_STUDENT_EMAIL,
        dup_b.id: StudentIdentityResolution.AMBIGUOUS_STUDENT_EMAIL,
        shadow.id: StudentIdentityResolution.IDENTITY_ALREADY_LINKED,
    }
    session.expire_all()
    assert session.get(Student, matched.id).user_id is None  # dry run writes nothing

    applied = reconcile_student_identities(session, apply=True)
    assert len(applied.linked) == 1
    session.expire_all()
    assert session.get(Student, matched.id).user_id == asha.id
    assert academy_participant_for_user(session, asha.id).id == matched.id
    assert academy_participant_for_user(session, lone.id) is None  # identity without Academy participation
    assert all(session.get(Student, s.id).user_id is None for s in (unmatched, dup_a, dup_b, shadow))
    # Idempotent: the next run has nothing to link.
    assert reconcile_student_identities(session, apply=True).linked == []
    assert {c.resolution for c in plan_student_identity_reconciliation(session)} == {
        StudentIdentityResolution.NO_MATCHING_IDENTITY,
        StudentIdentityResolution.AMBIGUOUS_STUDENT_EMAIL,
        StudentIdentityResolution.IDENTITY_ALREADY_LINKED,
    }


def test_explicit_link_guards_one_to_one_and_changes_nothing_else(session):
    first, second = add_student(session, "first@example.com"), add_student(session, "second@example.com")
    user = add_identity(session, "person@example.com")
    other = add_identity(session, "someone-else@example.com")

    for student_id, user_id, reason in (
        (uuid.uuid4(), user.id, "student_not_found"),
        (first.id, uuid.uuid4(), "identity_not_found"),
    ):
        with pytest.raises(StudentIdentityLinkError) as refused:
            link_student_identity(session, student_id, user_id)
        assert refused.value.reason == reason

    link_student_identity(session, first.id, user.id)
    session.commit()
    assert link_student_identity(session, first.id, user.id).user_id == user.id  # repeat is a no-op
    with pytest.raises(StudentIdentityLinkError) as refused:
        link_student_identity(session, first.id, other.id)
    assert refused.value.reason == "student_already_linked"
    with pytest.raises(StudentIdentityLinkError) as refused:
        link_student_identity(session, second.id, user.id)
    assert refused.value.reason == "identity_already_linked"
    session.refresh(user)
    assert user.roles == set()  # linking grants no role


def test_database_enforces_one_student_per_identity(session):
    user = add_identity(session, "person@example.com")
    session.add(Student(full_name="A", email="a@example.com", phone="1", user_id=user.id))
    session.add(Student(full_name="B", email="b@example.com", phone="1", user_id=user.id))
    with pytest.raises(IntegrityError):
        session.commit()


def test_identity_link_does_not_create_lab_eligibility(session):
    student = add_student(session, "person@example.com")
    user = add_identity(session, "person@example.com", IdentityRole.MEMBER)
    before = evaluate_lab_eligibility(session, student.id)
    link_student_identity(session, student.id, user.id)
    session.commit()
    after = evaluate_lab_eligibility(session, student.id)
    assert after == before and after.eligible is False


def test_identity_layer_does_not_reference_product_participation():
    for module in ("app/services/identity.py", "app/models/identity.py", "app/core/deps.py", "app/api/routes/auth.py"):
        source = (BACKEND / module).read_text()
        for product_term in ("Student", "Enrollment", "academy_participants", "MembershipPeriod", "lab_"):
            assert product_term not in source, f"{module} references {product_term}"


def test_student_api_exposes_identity_link(session):
    admin = admin_account(email="admin@example.com", hashed_password=hash_password("password"), full_name="Admin")
    session.add(admin)
    session.commit()
    user = add_identity(session, "linked@example.com")

    def override():
        with Session(engine) as request_session:
            yield request_session

    app.dependency_overrides[get_session] = override
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}
        created = client.post("/api/v1/students", headers=headers,
                              json={"full_name": "Linked", "email": "linked@example.com", "phone": "1"})
        assert created.status_code == 201 and created.json()["user_id"] is None  # creation never links implicitly
        student_id = uuid.UUID(created.json()["id"])
        link_student_identity(session, student_id, user.id)
        session.commit()
        fetched = client.get(f"/api/v1/students/{student_id}", headers=headers).json()
        assert fetched["user_id"] == str(user.id) and fetched["id"] == str(student_id)
        # The identity itself still sees only identity data.
        member_token = client.post("/api/v1/auth/login", json={"email": "linked@example.com", "password": "identity-password"})
        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {member_token.json()['access_token']}"}).json()
        assert set(me) == {"id", "email", "full_name", "status", "roles"}
    finally:
        app.dependency_overrides.clear()
