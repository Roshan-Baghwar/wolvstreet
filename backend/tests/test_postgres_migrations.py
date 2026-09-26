"""PostgreSQL migration-lineage validation (opt-in).

Proves that Alembic alone builds a genuinely empty PostgreSQL database into
exactly the schema the application models declare — the V2 foundation — and
that nothing from the retired legacy lineage survives.

Set WOLVS_TEST_POSTGRES_URL to a PostgreSQL URL for an account with CREATEDB
permission (for example
``postgresql+psycopg://postgres:postgres@localhost:5432/postgres``). Each test
creates its own uniquely named ``wolvs_migration_test_<hex>`` database from
template0 and always drops it afterwards. The database named in the URL is
used only as a maintenance connection and is never modified. Without the
variable, every test in this module is skipped.
"""
import os
import subprocess
import sys
import uuid
from contextlib import contextmanager
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel

from app import models  # noqa: F401 -- registers every table in SQLModel.metadata
from app.core.deps import get_current_admin, get_session
from app.main import app
from app.models import AccountStatus, IdentityRole, UserAccount, UserRole
from app.scripts.bootstrap_database import BACKEND, bootstrap_database, migration_head
from app.services.identity import create_user


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(
    not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL migration tests."
)

DATABASE_PREFIX = "wolvs_migration_test_"
# Head of the retired pre-production lineage (Git history only).
RETIRED_LEGACY_HEAD = "b8d3e6f1a2c5"


@contextmanager
def temporary_database():
    url = make_url(POSTGRES_URL)
    assert url.get_backend_name() == "postgresql", "WOLVS_TEST_POSTGRES_URL must be a PostgreSQL URL."
    name = DATABASE_PREFIX + uuid4().hex[:16]
    assert name != url.database
    control = create_engine(url, isolation_level="AUTOCOMMIT")
    created = False
    try:
        with control.connect() as connection:
            connection.exec_driver_sql(f'CREATE DATABASE "{name}" TEMPLATE template0')
        created = True
        yield url.set(database=name).render_as_string(hide_password=False)
    finally:
        if created:
            with control.connect() as connection:
                connection.execute(
                    text("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=:name AND pid<>pg_backend_pid()"),
                    {"name": name},
                )
                connection.exec_driver_sql(f'DROP DATABASE "{name}"')
        control.dispose()


def alembic(url: str, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "DATABASE_URL": url}
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=BACKEND, env=env, capture_output=True, text=True,
    )


def upgrade_head(url: str) -> None:
    result = alembic(url, "upgrade", "head")
    assert result.returncode == 0, result.stderr[-4000:]


def run(url: str, sql: str, params=None):
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            result = connection.execute(text(sql), params or {})
            return result.all() if result.returns_rows else None
    finally:
        engine.dispose()


def catalog(url: str) -> dict:
    """Full PostgreSQL catalogue of the public schema, including objects that
    Alembic's model comparison does not inspect (CHECK constraints, index
    definitions, enum label order, server defaults, triggers, functions,
    views and sequences)."""
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            def rows(sql):
                return sorted(tuple(row) for row in connection.execute(text(sql)))

            return {
                "tables": rows("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"),
                "columns": rows(
                    "SELECT table_name, column_name, udt_name, is_nullable, coalesce(column_default, ''), "
                    "coalesce(character_maximum_length, 0), coalesce(numeric_precision, 0), coalesce(numeric_scale, 0) "
                    "FROM information_schema.columns WHERE table_schema = 'public'"
                ),
                "constraints": rows(
                    "SELECT t.relname, c.conname, c.contype, pg_get_constraintdef(c.oid) FROM pg_constraint c "
                    "JOIN pg_class t ON t.oid = c.conrelid JOIN pg_namespace n ON n.oid = t.relnamespace "
                    "WHERE n.nspname = 'public'"
                ),
                "indexes": rows(
                    "SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'"
                ),
                "enums": rows(
                    "SELECT t.typname, string_agg(e.enumlabel, ',' ORDER BY e.enumsortorder) FROM pg_type t "
                    "JOIN pg_enum e ON e.enumtypid = t.oid JOIN pg_namespace n ON n.oid = t.typnamespace "
                    "WHERE n.nspname = 'public' GROUP BY t.typname"
                ),
                "triggers": rows(
                    "SELECT c.relname, t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
                    "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE n.nspname = 'public' AND NOT t.tgisinternal"
                ),
                "functions": rows(
                    "SELECT p.proname FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace WHERE n.nspname = 'public'"
                ),
                "other_relations": rows(
                    "SELECT c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public' AND c.relkind NOT IN ('r', 'i')"
                ),
                "version": connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one(),
            }
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def migrated_url():
    with temporary_database() as url:
        upgrade_head(url)
        yield url


def test_the_active_lineage_is_a_single_baseline():
    """One root, one head: the V2 foundation baseline. The retired legacy
    revisions are not part of the active lineage."""
    history = alembic(POSTGRES_URL, "history")
    assert history.returncode == 0, history.stderr[-4000:]
    revisions = [line for line in history.stdout.splitlines() if "->" in line]
    assert len(revisions) == 1 and revisions[0].startswith(f"<base> -> {migration_head()} (head)"), history.stdout
    assert RETIRED_LEGACY_HEAD not in history.stdout
    assert not (BACKEND / "alembic" / "bootstrap_e12a4b6c8d90.sql").exists()


def test_empty_database_upgrades_to_the_single_head(migrated_url):
    head = migration_head()
    current = alembic(migrated_url, "current")
    heads = alembic(migrated_url, "heads")
    assert current.returncode == 0 and heads.returncode == 0
    assert f"{head} (head)" in current.stdout
    assert heads.stdout.split() == [head, "(head)"]
    assert catalog(migrated_url)["version"] == head


def test_migrated_schema_matches_application_models(migrated_url):
    engine = create_engine(migrated_url)
    try:
        with engine.connect() as connection:
            differences = compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
    finally:
        engine.dispose()
    assert differences == []
    tables = {table for (table,) in catalog(migrated_url)["tables"]}
    assert tables == set(SQLModel.metadata.tables) | {"alembic_version"}


def test_postgres_enum_labels_match_python_enums(migrated_url):
    labels = {name: set(values.split(",")) for name, values in catalog(migrated_url)["enums"]}
    expected = {}
    for table in SQLModel.metadata.tables.values():
        for column in table.columns:
            enum_class = getattr(column.type, "enum_class", None)
            if enum_class is not None:
                expected[column.type.name] = {member.name for member in enum_class}
    assert labels == expected


def test_database_contains_no_objects_beyond_the_models(migrated_url):
    """No orphaned triggers, functions, views or sequences: every object in the
    clean database is declared by the application models."""
    schema = catalog(migrated_url)
    assert schema["triggers"] == []
    assert schema["functions"] == []
    assert schema["other_relations"] == []


def test_foundation_schema_is_the_identity_layer(migrated_url):
    schema = catalog(migrated_url)
    assert {name for name, _ in schema["enums"]} == {"accountstatus", "identityrole"}
    assert dict(schema["enums"])["identityrole"] == "MEMBER,STAFF,MENTOR,ADMIN"
    constraints = {(table, name, kind) for table, name, kind, _ in schema["constraints"]}
    assert {
        ("useraccount", "useraccount_pkey", "p"),
        ("useraccount", "ck_useraccount_email_lowercase", "c"),
        ("userrole", "pk_userrole", "p"),
        ("userrole", "fk_userrole_user_id_useraccount", "f"),
    } <= constraints
    indexes = {(table, name) for table, name, _ in schema["indexes"]}
    assert {("useraccount", "ix_useraccount_email"), ("userrole", "ix_userrole_role")} <= indexes


def test_upgrade_head_on_a_current_database_changes_nothing(migrated_url):
    before = catalog(migrated_url)
    upgrade_head(migrated_url)
    assert catalog(migrated_url) == before


def test_downgrade_to_base_leaves_an_empty_schema_and_upgrade_rebuilds_it():
    with temporary_database() as url:
        upgrade_head(url)
        built = catalog(url)
        result = alembic(url, "downgrade", "base")
        assert result.returncode == 0, result.stderr[-4000:]
        assert run(url, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'") == [("alembic_version",)]
        assert run(url, (
            "SELECT t.typname FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace "
            "WHERE n.nspname = 'public' AND t.typtype = 'e'"
        )) == []
        upgrade_head(url)
        assert catalog(url) == built


def test_bootstrap_command_uses_migrations_and_refuses_populated_databases():
    with temporary_database() as url:
        bootstrap_database(url)
        assert catalog(url)["version"] == migration_head()
        with pytest.raises(RuntimeError, match="not empty"):
            bootstrap_database(url)


def test_baseline_refuses_databases_that_already_hold_tables():
    with temporary_database() as url:
        run(url, "CREATE TABLE student (id uuid PRIMARY KEY)")
        result = alembic(url, "upgrade", "head")
        assert result.returncode != 0
        assert "application tables already exist" in result.stderr
        assert run(url, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'") == [("student",)]


def test_databases_on_the_retired_legacy_lineage_are_not_adopted():
    """A database built from the legacy lineage must be recreated, not upgraded."""
    with temporary_database() as url:
        run(url, "CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY)")
        run(url, "INSERT INTO alembic_version VALUES (:rev)", {"rev": RETIRED_LEGACY_HEAD})
        result = alembic(url, "upgrade", "head")
        assert result.returncode != 0
        assert RETIRED_LEGACY_HEAD in result.stderr


def test_application_runs_against_the_migrated_database():
    """Health, readiness, authentication and role authorisation work on a
    database built purely from migrations, and the identity constraints are
    enforced by PostgreSQL itself."""
    with temporary_database() as url:
        upgrade_head(url)
        engine = create_engine(url)

        def session_override():
            with Session(engine) as session:
                yield session

        admin_probe = FastAPI()
        admin_probe.add_api_route("/admin-probe", lambda admin=Depends(get_current_admin): {"ok": True})
        admin_probe.dependency_overrides[get_session] = session_override
        app.dependency_overrides[get_session] = session_override
        try:
            with Session(engine) as session:
                create_user(session, email="admin@example.com", password="admin-password", full_name="Admin", roles=[IdentityRole.ADMIN])
                create_user(session, email="member@example.com", password="member-password", full_name="Member", roles=[IdentityRole.MEMBER])
                disabled = create_user(session, email="disabled@example.com", password="disabled-password", full_name="Disabled",
                                       roles=[IdentityRole.ADMIN])
                disabled.status = AccountStatus.DISABLED
                session.commit()

            with TestClient(app) as client:
                assert client.get("/api/v1/health").json() == {"status": "ok"}
                assert client.get("/api/v1/ready").json() == {"status": "ready"}

                def token(email, password):
                    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
                    assert response.status_code == 200, response.text
                    return {"Authorization": f"Bearer {response.json()['access_token']}"}

                admin = token("Admin@Example.com", "admin-password")
                member = token("member@example.com", "member-password")
                assert client.get("/api/v1/auth/me", headers=admin).json()["roles"] == ["admin"]
                assert client.get("/api/v1/auth/me", headers=member).json()["roles"] == ["member"]
                assert client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "wrong"}).status_code == 401
                assert client.post("/api/v1/auth/login", json={"email": "disabled@example.com", "password": "disabled-password"}).status_code == 401

            probe = TestClient(admin_probe)
            assert probe.get("/admin-probe").status_code == 401
            assert probe.get("/admin-probe", headers=member).status_code == 403
            assert probe.get("/admin-probe", headers=admin).status_code == 200

            with Session(engine) as session:
                session.add(UserRole(user_id=uuid.uuid4(), role=IdentityRole.ADMIN))
                with pytest.raises(IntegrityError):  # role grants must reference a real identity
                    session.commit()
            with Session(engine) as session:
                session.add(UserAccount(email="Upper@Example.com", hashed_password="x", full_name="Upper"))
                with pytest.raises(IntegrityError):  # ck_useraccount_email_lowercase
                    session.commit()
            with Session(engine) as session:
                session.add(UserAccount(email="admin@example.com", hashed_password="x", full_name="Duplicate"))
                with pytest.raises(IntegrityError):  # ix_useraccount_email is unique
                    session.commit()
        finally:
            app.dependency_overrides.clear()
            engine.dispose()
