"""PostgreSQL migration-chain validation (opt-in).

Proves that Alembic alone can build a genuinely empty PostgreSQL database into
the schema the current application requires.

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
from contextlib import contextmanager
from decimal import Decimal
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel

from app import models
from app.core.security import hash_password
from app.scripts.bootstrap_database import BACKEND, bootstrap_database, migration_head
from tests.identity_helpers import admin_account


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(
    not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL migration tests."
)

DATABASE_PREFIX = "wolvs_migration_test_"
SNAPSHOT_SQL = BACKEND / "alembic" / "bootstrap_e12a4b6c8d90.sql"

# The frozen snapshot declared this unique constraint without a name, so
# PostgreSQL generated one. Revision 9f2c4b7a1d30 names it explicitly, which is
# what the migration chain (and every database upgraded through it) produces.
SNAPSHOT_CONSTRAINT_NAMES = {
    ("legalconsent", "legalconsent_document_storage_key_key"): "uq_legalconsent_document_storage_key",
    # Alembic names its own version-table key alembic_version_pkc.
    ("alembic_version", "alembic_version_pkey"): "alembic_version_pkc",
}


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


def catalog(url: str) -> dict:
    """Full PostgreSQL catalogue of the public schema, including objects that
    Alembic's model comparison does not inspect (CHECK constraints, partial
    index predicates, enum label order and server defaults)."""
    engine = create_engine(url)
    try:
        with engine.connect() as connection:
            def rows(sql):
                return sorted(tuple(row) for row in connection.execute(text(sql)))

            return {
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
                "version": connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one(),
            }
    finally:
        engine.dispose()


def normalise_snapshot_names(snapshot: dict) -> dict:
    renamed = dict(snapshot)
    renamed["constraints"] = sorted(
        (table, SNAPSHOT_CONSTRAINT_NAMES.get((table, name), name), kind, definition)
        for table, name, kind, definition in snapshot["constraints"]
    )
    indexes = []
    for table, name, definition in snapshot["indexes"]:
        new = SNAPSHOT_CONSTRAINT_NAMES.get((table, name), name)
        indexes.append((table, new, definition.replace(f"INDEX {name} ON", f"INDEX {new} ON")))
    renamed["indexes"] = sorted(indexes)
    return renamed


@pytest.fixture(scope="module")
def migrated_url():
    with temporary_database() as url:
        upgrade_head(url)
        yield url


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
    tables = {table for table, *_ in catalog(migrated_url)["columns"]}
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


def test_migrated_schema_is_equivalent_to_frozen_snapshot_provisioning(migrated_url):
    """The previous provisioning path (frozen SQL snapshot, then upgrade) and
    the pure migration chain must produce the same catalogue."""
    with temporary_database() as legacy_url:
        engine = create_engine(legacy_url)
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql(SNAPSHOT_SQL.read_text())
        finally:
            engine.dispose()
        upgrade_head(legacy_url)
        assert catalog(migrated_url) == normalise_snapshot_names(catalog(legacy_url))


def test_upgrade_head_on_a_current_database_changes_nothing(migrated_url):
    before = catalog(migrated_url)
    upgrade_head(migrated_url)
    assert catalog(migrated_url) == before


def test_bootstrap_command_uses_migrations_and_refuses_populated_databases():
    with temporary_database() as url:
        bootstrap_database(url)
        assert catalog(url)["version"] == migration_head()
        with pytest.raises(RuntimeError, match="not empty"):
            bootstrap_database(url)


def test_initial_revision_refuses_legacy_tables_without_history():
    with temporary_database() as url:
        engine = create_engine(url)
        try:
            with engine.begin() as connection:
                connection.exec_driver_sql("CREATE TABLE student (id uuid PRIMARY KEY)")
        finally:
            engine.dispose()
        result = alembic(url, "upgrade", "head")
        assert result.returncode != 0
        assert "application tables already exist" in result.stderr


def test_application_runs_against_the_migrated_database(migrated_url):
    from fastapi.testclient import TestClient

    from app.core.deps import get_session
    from app.main import app

    engine = create_engine(migrated_url)

    def session_override():
        with Session(engine) as session:
            yield session

    with Session(engine) as session:
        session.add(admin_account(
            email="migration-smoke@example.com",
            hashed_password=hash_password("migration-smoke-password"),
            full_name="Migration Smoke",
        ))
        session.commit()

    app.dependency_overrides[get_session] = session_override
    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/ready").json() == {"status": "ready"}
            lead = client.post("/api/v1/leads", json={
                "full_name": "Smoke Lead", "email": "lead@example.com", "phone": "+91 9000000000",
                "interested_in": "lab",
            })
            assert lead.status_code == 201, lead.text
            token = client.post("/api/v1/auth/login", json={
                "email": "migration-smoke@example.com", "password": "migration-smoke-password",
            }).json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
            student = client.post("/api/v1/students", headers=headers, json={
                "full_name": "Smoke Student", "email": "student@example.com", "phone": "1",
            })
            assert student.status_code == 201, student.text
            product = client.post("/api/v1/products", headers=headers, json={
                "name": "Smoke Academy", "type": "academy", "price": "30000.00",
                "billing_cycle": "one_time", "duration_months": 3,
            })
            assert product.status_code == 201, product.text
            cohort = client.post("/api/v1/cohorts", headers=headers, json={
                "name": "Smoke Cohort", "city": "Ranchi", "start_date": "2026-10-01", "end_date": "2026-12-31",
            })
            assert cohort.status_code == 201, cohort.text
            enrollment = client.post("/api/v1/enrollments", headers=headers, json={
                "student_id": student.json()["id"], "product_id": product.json()["id"],
                "cohort_id": cohort.json()["id"],
            })
            assert enrollment.status_code == 201, enrollment.text
            assert Decimal(str(enrollment.json()["fee_amount"])) == Decimal("30000.00")
            enrollment_id = enrollment.json()["id"]
            for path in (
                f"/api/v1/enrollments/{enrollment_id}/readiness",
                f"/api/v1/enrollments/{enrollment_id}/academy-lifecycle",
                f"/api/v1/enrollments/{enrollment_id}/academy-billing",
                f"/api/v1/students/{student.json()['id']}/lab-eligibility",
                "/api/v1/enrollments/management",
                "/api/v1/leads",
                "/api/v1/admin/dashboard/summary",
                "/api/v1/admin/dashboard/operations",
                "/api/v1/admin/finance/summary",
                "/api/v1/admin/operations/summary",
                "/api/v1/consent-templates",
            ):
                response = client.get(path, headers=headers)
                assert response.status_code == 200, (path, response.text)
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_concurrent_billing_and_product_lockdown_on_the_migrated_database():
    """Reuses the existing PostgreSQL concurrency/lockdown verification against
    a database built purely from migrations."""
    from app.scripts.verify_database_bootstrap import verify_payment_locks

    with temporary_database() as url:
        upgrade_head(url)
        engine = create_engine(url)
        try:
            verify_payment_locks(engine)
        finally:
            engine.dispose()
