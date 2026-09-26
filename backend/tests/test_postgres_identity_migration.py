"""PostgreSQL validation of the unified identity migration (a3f1c9e7b2d4).

Opt-in like tests/test_postgres_migrations.py: set WOLVS_TEST_POSTGRES_URL.
Every test builds its own temporary database and drops it afterwards.
"""
import uuid
from contextlib import contextmanager
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import IdentityRole, UserAccount, UserRole
from app.scripts.bootstrap_database import migration_head
from app.services.identity import create_user
from tests.test_postgres_migrations import POSTGRES_URL, alembic, catalog, temporary_database, upgrade_head


pytestmark = pytest.mark.skipif(
    not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL migration tests."
)

PRE_IDENTITY_REVISION = "9c4e7a1b3d62"
FOUNDER_PASSWORD = "founder-password-2026"
FOUNDER_ID = uuid.UUID("0b7e5d3a-1111-4c2a-9d3e-000000000001")
RETIRED_ID = uuid.UUID("0b7e5d3a-2222-4c2a-9d3e-000000000002")
CREATED_AT = datetime(2026, 1, 15, 9, 30)


def run(url, sql, params=None):
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            result = connection.execute(text(sql), params or {})
            return result.all() if result.returns_rows else None
    finally:
        engine.dispose()


def admin_foreign_keys(url, table):
    """Audit FKs into the identity table; role grants and the later Academy
    participant link (b8d3e6f1a2c5) are identity relationships, not audit."""
    return sorted(row[0] for row in run(url, (
        "SELECT c.conname FROM pg_constraint c WHERE c.contype = 'f' "
        "AND c.confrelid = to_regclass(:table) AND c.conrelid <> coalesce(to_regclass('userrole'), 0) "
        "AND c.conname <> 'fk_student_user_id_useraccount'"
    ), {"table": table}))


@contextmanager
def pre_identity_database_with_admins():
    """A database as it exists in production today: at 9c4e7a1b3d62 with an
    active administrator (mixed-case email) and a deactivated one."""
    with temporary_database() as url:
        result = alembic(url, "upgrade", PRE_IDENTITY_REVISION)
        assert result.returncode == 0, result.stderr[-4000:]
        run(url, (
            "INSERT INTO adminuser (id, email, hashed_password, full_name, is_active, created_at) VALUES "
            "(:founder, 'Founder@WolvStreet.example', :hash, 'Founder', true, :created), "
            "(:retired, 'retired@wolvstreet.example', :hash, 'Retired Admin', false, :created)"
        ), {"founder": FOUNDER_ID, "retired": RETIRED_ID, "hash": hash_password(FOUNDER_PASSWORD), "created": CREATED_AT})
        yield url


@contextmanager
def app_client(url):
    engine = create_engine(url)

    def session_override():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = session_override
    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_existing_administrators_migrate_into_unified_identity_with_admin_role():
    with pre_identity_database_with_admins() as url:
        audit_fks = admin_foreign_keys(url, "adminuser")
        assert len(audit_fks) >= 10
        pre_migration_token = create_access_token(str(FOUNDER_ID))

        upgrade_head(url)

        assert catalog(url)["version"] == migration_head()
        tables = {row[0] for row in run(url, "SELECT tablename FROM pg_tables WHERE schemaname = 'public'")}
        assert {"useraccount", "userrole"} <= tables and "adminuser" not in tables
        assert admin_foreign_keys(url, "useraccount") == audit_fks  # every audit FK follows the rename
        columns = {row[0] for row in run(url, "SELECT column_name FROM information_schema.columns WHERE table_name = 'useraccount'")}
        assert columns == {"id", "email", "hashed_password", "full_name", "status", "created_at", "updated_at"}

        accounts = run(url, "SELECT id, email, full_name, status::text, created_at, updated_at FROM useraccount ORDER BY full_name")
        assert accounts == [
            (FOUNDER_ID, "founder@wolvstreet.example", "Founder", "ACTIVE", CREATED_AT, CREATED_AT),
            (RETIRED_ID, "retired@wolvstreet.example", "Retired Admin", "DISABLED", CREATED_AT, CREATED_AT),
        ]
        roles = run(url, "SELECT user_id, role::text FROM userrole ORDER BY user_id")
        assert roles == [(FOUNDER_ID, "ADMIN"), (RETIRED_ID, "ADMIN")]

        with app_client(url) as (client, _):
            for email in ("Founder@WolvStreet.example", "founder@wolvstreet.example"):
                login = client.post("/api/v1/auth/login", json={"email": email, "password": FOUNDER_PASSWORD})
                assert login.status_code == 200, login.text
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            me = client.get("/api/v1/auth/me", headers=headers).json()
            assert me["id"] == str(FOUNDER_ID) and me["roles"] == ["admin"] and me["status"] == "active"
            for path in ("/api/v1/admin/dashboard/summary", "/api/v1/students", "/api/v1/leads"):
                assert client.get(path, headers=headers).status_code == 200, path
            # Tokens issued before the migration keep identifying the same person.
            assert client.get("/api/v1/students", headers={"Authorization": f"Bearer {pre_migration_token}"}).status_code == 200
            # A deactivated administrator stays unable to sign in.
            retired = client.post("/api/v1/auth/login", json={"email": "retired@wolvstreet.example", "password": FOUNDER_PASSWORD})
            assert retired.status_code == 401


def test_identity_migration_is_idempotent_at_head():
    with pre_identity_database_with_admins() as url:
        upgrade_head(url)
        before = catalog(url), run(url, "SELECT user_id, role::text, created_at FROM userrole ORDER BY user_id")
        upgrade_head(url)
        after = catalog(url), run(url, "SELECT user_id, role::text, created_at FROM userrole ORDER BY user_id")
        assert after == before


def test_identity_migration_refuses_case_insensitive_email_collisions_and_changes_nothing():
    with temporary_database() as url:
        assert alembic(url, "upgrade", PRE_IDENTITY_REVISION).returncode == 0
        run(url, (
            "INSERT INTO adminuser (id, email, hashed_password, full_name, is_active, created_at) VALUES "
            "(:a, 'Same@example.com', 'x', 'A', true, :created), (:b, 'same@example.com', 'x', 'B', true, :created)"
        ), {"a": uuid.uuid4(), "b": uuid.uuid4(), "created": CREATED_AT})
        before = catalog(url)
        result = alembic(url, "upgrade", "head")
        assert result.returncode != 0
        assert "case-insensitively" in result.stderr
        assert catalog(url) == before
        assert run(url, "SELECT count(*) FROM adminuser")[0][0] == 2


def test_downgrade_restores_admin_table_but_refuses_to_promote_non_admins():
    with pre_identity_database_with_admins() as url:
        before = catalog(url)
        upgrade_head(url)
        result = alembic(url, "downgrade", PRE_IDENTITY_REVISION)
        assert result.returncode == 0, result.stderr[-4000:]
        restored = catalog(url)
        assert restored["enums"] == before["enums"] and restored["constraints"] == before["constraints"]
        assert run(url, "SELECT id, email, is_active FROM adminuser ORDER BY email") == [
            (FOUNDER_ID, "founder@wolvstreet.example", True), (RETIRED_ID, "retired@wolvstreet.example", False),
        ]

        upgrade_head(url)
        engine = create_engine(url)
        try:
            with Session(engine) as session:
                create_user(session, email="member@example.com", password="member-password", full_name="Member",
                            roles=[IdentityRole.MEMBER])
                session.commit()
        finally:
            engine.dispose()
        refused = alembic(url, "downgrade", PRE_IDENTITY_REVISION)
        assert refused.returncode != 0
        assert "cannot be represented" in refused.stderr
        assert catalog(url)["version"] == migration_head()  # the failed downgrade rolled back as a whole


def test_fresh_database_supports_members_and_administrators():
    with temporary_database() as url:
        upgrade_head(url)
        with app_client(url) as (client, engine):
            with Session(engine) as session:
                create_user(session, email="admin@example.com", password="admin-password", full_name="Admin", roles=[IdentityRole.ADMIN])
                create_user(session, email="member@example.com", password="member-password", full_name="Member", roles=[IdentityRole.MEMBER])
                session.commit()

            def token(email, password):
                response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
                assert response.status_code == 200, response.text
                return {"Authorization": f"Bearer {response.json()['access_token']}"}

            admin, member = token("admin@example.com", "admin-password"), token("member@example.com", "member-password")
            assert client.get("/api/v1/auth/me", headers=member).json()["roles"] == ["member"]
            assert client.get("/api/v1/admin/dashboard/summary", headers=member).status_code == 403
            assert client.get("/api/v1/admin/dashboard/summary", headers=admin).status_code == 200
            assert client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "wrong"}).status_code == 401

            with Session(engine) as session:
                session.add(UserRole(user_id=uuid.uuid4(), role=IdentityRole.ADMIN))
                with pytest.raises(IntegrityError):  # role grants must reference a real identity
                    session.commit()
            with Session(engine) as session:
                session.add(UserAccount(email="Upper@Example.com", hashed_password="x", full_name="Upper"))
                with pytest.raises(IntegrityError):
                    session.commit()
