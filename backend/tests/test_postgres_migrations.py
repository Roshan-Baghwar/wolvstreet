"""PostgreSQL migration-lineage validation (opt-in).

Proves that Alembic alone builds a genuinely empty PostgreSQL database into
exactly the schema the application models declare — the V2 foundation baseline
plus the additive V2 revisions on top of it — and that nothing from the retired
legacy lineage survives.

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
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import Depends, FastAPI
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DataError, IntegrityError
from sqlmodel import Session, SQLModel, select

from app import models  # noqa: F401 -- registers every table in SQLModel.metadata
from app.core.deps import get_current_admin, get_session
from app.core.time import utc_now_naive
from app.main import app
from app.models import (
    AcademyAttendanceStatus,
    AcademyDeliveryMode,
    AcademyEvent,
    AcademyEventSession,
    AcademyEventStatus,
    AcademyEventType,
    AcademyParticipant,
    AcademyParticipationPolicy,
    AcademyRegistration,
    AcademyRegistrationAcknowledgement,
    AcademyRegistrationSource,
    AcademyRegistrationStatus,
    AcademyResource,
    AcademyResourceType,
    AcademyResourceVisibility,
    AcademySessionAttendance,
    AccountStatus,
    EmailVerificationToken,
    IdentityRole,
    LegalConsent,
    LegalDocumentType,
    PasswordResetToken,
    SecurityEmailIntent,
    SessionRevocationReason,
    UserAccount,
    UserRole,
)
from app.services.auth_sessions import create_session, resolve_session
from app.scripts.bootstrap_database import BACKEND, alembic_config, bootstrap_database, migration_head
from app.services.identity import apply_registration, create_user, prepare_registration
from tests.auth_helpers import app_client, sign_in
from tests.identity_helpers import issue_verification_token


POSTGRES_URL = os.getenv("WOLVS_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(
    not POSTGRES_URL, reason="Set WOLVS_TEST_POSTGRES_URL to run PostgreSQL migration tests."
)

DATABASE_PREFIX = "wolvs_migration_test_"
# Head of the retired pre-production lineage (Git history only).
RETIRED_LEGACY_HEAD = "b8d3e6f1a2c5"
# Root of the active lineage: the V2 foundation baseline (identity only).
V2_BASELINE = "67d220efa493"
# The Academy domain foundation, below the attendance audit revision.
ACADEMY_FOUNDATION = "36509b07b02c"
# The attendance audit revision, below the identity email-verification revision.
ACADEMY_ATTENDANCE_AUDIT = "15cfe65f434a"
# The identity email-verification revision, below the Layer 1 identity foundation.
EMAIL_VERIFICATION = "3ae223a8368d"
# The Layer 1 identity foundation, below the server-side session revision.
IDENTITY_FOUNDATION = "38eeed05f0b0"
# The server-side session revision (Phase 03A), below the login throttle revision.
AUTH_SESSIONS = "643cc0a017ba"
# The login throttle revision (Phase 03B), below the pending-registration lifecycle revision.
LOGIN_THROTTLE = "d27a193d68ca"
# The security-email due-intent index (pending lifecycle slice 2), below the event policy coverage revision.
SECURITY_EMAIL_DUE_INDEX = "5c8e2a7d4f19"
# Academy event participation-policy coverage (OQ-4 Backend Slice B), below the acknowledgement revision.
EVENT_POLICY_COVERAGE = "1a3c9ef407e6"
# Academy registration acknowledgement evidence (OQ-4 Slice C), below the password reset revision.
REGISTRATION_ACKNOWLEDGEMENT = "91f916993193"
ACKNOWLEDGEMENT_TABLE = "academy_registration_acknowledgement"
# Password reset tokens and the PASSWORD_RESET purpose (G-2A, Issue #136).
PASSWORD_RESET = "c4e7a19b2d63"
RESET_TABLE = "password_reset_token"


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


def test_the_active_lineage_is_linear_from_the_v2_baseline():
    """One root (the V2 foundation baseline), one head, no branches or merges.
    The retired legacy revisions are not part of the active lineage."""
    scripts = ScriptDirectory.from_config(alembic_config())
    assert scripts.get_bases() == [V2_BASELINE]
    chain = list(scripts.walk_revisions())  # head first
    assert chain[0].revision == migration_head() and chain[-1].revision == V2_BASELINE
    assert all(isinstance(script.down_revision, str) for script in chain[:-1])
    assert all(len(script.nextrev) <= 1 for script in chain)
    assert RETIRED_LEGACY_HEAD not in {script.revision for script in chain}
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


def test_identity_foundation_schema_is_intact(migrated_url):
    schema = catalog(migrated_url)
    enums = dict(schema["enums"])
    assert enums["accountstatus"] == "PENDING_VERIFICATION,ACTIVE,SUSPENDED,DEACTIVATED"
    assert enums["identityrole"] == "STAFF,MENTOR,ADMIN"
    assert enums["legaldocumenttype"] == "TERMS_OF_SERVICE,PRIVACY_POLICY"
    constraints = {(table, name, kind) for table, name, kind, _ in schema["constraints"]}
    assert {
        ("useraccount", "useraccount_pkey", "p"),
        ("useraccount", "ck_useraccount_email_lowercase", "c"),
        ("userrole", "pk_userrole", "p"),
        ("userrole", "fk_userrole_user_id_useraccount", "f"),
        ("email_verification_token", "email_verification_token_pkey", "p"),
        ("email_verification_token", "uq_email_verification_token_token_hash", "u"),
        ("email_verification_token", "fk_email_verification_token_user_id_useraccount", "f"),
        ("email_verification_token", "ck_email_verification_token_expiry", "c"),
        ("useraccount", "ck_useraccount_status_email_verification", "c"),
        ("legal_consent", "legal_consent_pkey", "p"),
        ("legal_consent", "fk_legal_consent_user_id_useraccount", "f"),
        ("legal_consent", "ck_legal_consent_document_version_not_blank", "c"),
    } <= constraints
    indexes = {(table, name) for table, name, _ in schema["indexes"]}
    assert {("useraccount", "ix_useraccount_email"), ("userrole", "ix_userrole_role"),
            ("email_verification_token", "ix_email_verification_token_user_id"),
            ("legal_consent", "ix_legal_consent_user_id_document_type_accepted_at")} <= indexes
    columns = {(table, column): (udt, nullable) for table, column, udt, nullable, *_ in schema["columns"]}
    assert columns[("useraccount", "email_verified_at")] == ("timestamp", "YES")
    assert columns[("email_verification_token", "token_hash")] == ("varchar", "NO")
    assert columns[("useraccount", "status")] == ("accountstatus", "NO")
    assert columns[("userrole", "role")] == ("identityrole", "NO")
    assert {column: columns[("legal_consent", column)]
            for column in ("user_id", "document_type", "document_version", "accepted_at")} == {
        "user_id": ("uuid", "NO"), "document_type": ("legaldocumenttype", "NO"),
        "document_version": ("varchar", "NO"), "accepted_at": ("timestamp", "NO")}
    definitions = {name: definition for _, name, _, definition in schema["constraints"]}
    assert "ON DELETE CASCADE" in definitions["fk_email_verification_token_user_id_useraccount"]
    assert "ON DELETE" not in definitions["fk_legal_consent_user_id_useraccount"]


IDENTITY_TABLES = {"useraccount", "userrole", "email_verification_token", "legal_consent", "auth_session",
                   "login_throttle", "security_email_intent"}
ACADEMY_TABLES = {"academy_participant", "academy_event", "academy_event_session", "academy_registration",
                  "academy_session_attendance", "academy_session_attendance_audit", "academy_resource"}


def test_academy_schema_is_the_v2_domain_foundation(migrated_url):
    """The Academy revision adds only the V2 Academy tables, their enum types
    and their constraints; the identity layer is the only other schema."""
    schema = catalog(migrated_url)
    assert {table for (table,) in schema["tables"]} == \
        ACADEMY_TABLES | {ACKNOWLEDGEMENT_TABLE, RESET_TABLE} | IDENTITY_TABLES | {"alembic_version"}
    enums = dict(schema["enums"])
    assert {name for name in enums if not name.startswith("academy")} == {"accountstatus", "identityrole", "legaldocumenttype"}
    assert enums["academyeventtype"] == "OPEN_SESSION,WORKSHOP,WEEKEND_BOOTCAMP,INTENSIVE_BOOTCAMP,OTHER_PROGRAMME"
    assert enums["academyregistrationstatus"] == "CONFIRMED,WAITLISTED,CANCELLED"
    assert enums["academyattendancestatus"] == "ATTENDED,PARTIAL,ABSENT"
    assert enums["academyattendancemethod"] == "MANUAL"
    assert enums["academyattendanceauditaction"] == "CORRECTED"
    assert enums["academyparticipationpolicy"] == "ACADEMY_PARTICIPATION"
    columns = {(table, column): (udt, nullable) for table, column, udt, nullable, *_ in schema["columns"]}
    assert columns[("academy_session_attendance", "method")] == ("academyattendancemethod", "NO")
    for column in ("previous_status", "new_status"):
        assert columns[("academy_session_attendance_audit", column)] == ("academyattendancestatus", "NO")
    for column in ("previous_method", "new_method"):
        assert columns[("academy_session_attendance_audit", column)] == ("academyattendancemethod", "NO")
    constraints = {(table, name, kind) for table, name, kind, _ in schema["constraints"]}
    assert {
        ("academy_participant", "uq_academy_participant_user_id", "u"),
        ("academy_event", "uq_academy_event_slug", "u"),
        ("academy_event_session", "ck_academy_event_session_time_order", "c"),
        ("academy_registration", "uq_academy_registration_event_id_participant_id", "u"),
        ("academy_session_attendance", "uq_academy_session_attendance_session_id_registration_id", "u"),
        ("academy_session_attendance", "fk_academy_session_attendance_session_academy_event_session", "f"),
        ("academy_session_attendance", "fk_academy_session_attendance_registration_academy_registration", "f"),
        ("academy_resource", "fk_academy_resource_session_academy_event_session", "f"),
        ("academy_resource", "ck_academy_resource_url_scheme", "c"),
        ("academy_session_attendance_audit", "fk_academy_session_attendance_audit_attendance_id", "f"),
        ("academy_session_attendance_audit", "fk_academy_session_attendance_audit_changed_by_id_useraccount", "f"),
        ("academy_event", "ck_academy_event_participation_policy_online", "c"),
    } <= constraints
    indexes = {(table, name) for table, name, _ in schema["indexes"]}
    assert ("academy_session_attendance_audit", "ix_academy_session_attendance_audit_attendance_id_changed_at")         in indexes
    definitions = {name: definition for _, name, _, definition in schema["constraints"]}
    assert "ON DELETE CASCADE" in definitions["fk_academy_event_session_event_id_academy_event"]
    assert "ON DELETE" not in definitions["fk_academy_registration_event_id_academy_event"]
    assert "ON DELETE" not in definitions["fk_academy_session_attendance_session_academy_event_session"]
    assert "ON DELETE" not in definitions["fk_academy_session_attendance_audit_attendance_id"]


def test_downgrade_to_the_baseline_removes_only_the_academy_foundation():
    with temporary_database() as url:
        upgrade_head(url)
        built = catalog(url)
        result = alembic(url, "downgrade", V2_BASELINE)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert {table for (table,) in schema["tables"]} == {"alembic_version", "useraccount", "userrole"}
        assert {name for name, _ in schema["enums"]} == {"accountstatus", "identityrole"}
        assert schema["version"] == V2_BASELINE
        upgrade_head(url)
        assert catalog(url) == built


def test_downgrade_of_the_attendance_audit_removes_only_its_table_and_enum():
    with temporary_database() as url:
        upgrade_head(url)
        built = catalog(url)
        result = alembic(url, "downgrade", ACADEMY_FOUNDATION)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert {table for (table,) in schema["tables"]} ==             ACADEMY_TABLES - {"academy_session_attendance_audit"} | {"alembic_version", "useraccount", "userrole"}
        enums = dict(schema["enums"])
        assert "academyattendanceauditaction" not in enums
        assert enums["academyattendancestatus"] == "ATTENDED,PARTIAL,ABSENT"  # still owned by the foundation
        assert enums["academyattendancemethod"] == "MANUAL"
        assert schema["version"] == ACADEMY_FOUNDATION
        upgrade_head(url)
        assert catalog(url) == built


def test_downgrade_of_email_verification_removes_only_its_table_and_column():
    with temporary_database() as url:
        upgrade_head(url)
        built = catalog(url)
        result = alembic(url, "downgrade", ACADEMY_ATTENDANCE_AUDIT)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert {table for (table,) in schema["tables"]} == ACADEMY_TABLES | {"alembic_version", "useraccount", "userrole"}
        assert ("useraccount", "email_verified_at") not in {(table, column) for table, column, *_ in schema["columns"]}
        assert dict(schema["enums"])["accountstatus"] == "ACTIVE,DISABLED"
        assert schema["version"] == ACADEMY_ATTENDANCE_AUDIT
        upgrade_head(url)
        assert catalog(url) == built


def test_email_verification_upgrade_marks_operator_provisioned_accounts_verified():
    """Accounts existing before public registration were provisioned by an
    operator; the upgrade keeps them able to sign in."""
    with temporary_database() as url:
        result = alembic(url, "upgrade", ACADEMY_ATTENDANCE_AUDIT)
        assert result.returncode == 0, result.stderr[-4000:]
        created = datetime(2026, 9, 1, 8, 0)
        run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, created_at, updated_at) "
                 "VALUES (:id, 'operator@example.com', 'x', 'Operator', 'ACTIVE', :at, :at)",
            {"id": uuid4(), "at": created})
        upgrade_head(url)
        assert run(url, "SELECT email_verified_at FROM useraccount") == [(created,)]


def _register(session, email, password="a-long-enough-passphrase"):
    """Public registration, as the route applies it."""
    apply_registration(session, prepare_registration(
        email=email, password=password, full_name="Registrant",
        accepted_terms_of_service_version="terms-test-1", accepted_privacy_policy_version="privacy-test-1"))
    session.commit()
    return session.exec(select(UserAccount).where(UserAccount.email == email)).one().id


def _remove_identity(url, user_id):
    # Consent rows are a retention decision and do not cascade; roles do not either.
    run(url, "DELETE FROM legal_consent WHERE user_id = :id", {"id": user_id})
    run(url, "DELETE FROM userrole WHERE user_id = :id", {"id": user_id})
    run(url, "DELETE FROM useraccount WHERE id = :id", {"id": user_id})


def test_postgres_enforces_the_email_verification_invariants(migrated_url):
    engine = create_engine(migrated_url)
    now = utc_now_naive()
    try:
        with Session(engine) as session:
            user_id = _register(session, "pg-registrant@example.com")
            issue_verification_token(session, user_id)
            session.commit()
            token = session.exec(select(EmailVerificationToken).where(EmailVerificationToken.user_id == user_id)).one()
            digest, intent_id = token.token_hash, token.intent_id

        def violates(row, constraint):
            with Session(engine) as session:
                session.add(row)
                with pytest.raises(IntegrityError, match=constraint):
                    session.commit()

        later = now + timedelta(hours=1)
        violates(EmailVerificationToken(user_id=user_id, intent_id=intent_id, token_hash=digest, expires_at=later),
                 "uq_email_verification_token_token_hash")
        violates(EmailVerificationToken(user_id=user_id, intent_id=intent_id, token_hash="0" * 64, created_at=now,
                                        expires_at=now),
                 "ck_email_verification_token_expiry")
        violates(EmailVerificationToken(user_id=uuid.uuid4(), intent_id=intent_id, token_hash="1" * 64,
                                        expires_at=later),
                 "fk_email_verification_token_user_id_useraccount")
        violates(EmailVerificationToken(user_id=user_id, intent_id=uuid.uuid4(), token_hash="2" * 64, expires_at=later),
                 "fk_email_verification_token_intent_id_security_email_intent")
        violates(EmailVerificationToken(user_id=user_id, intent_id=None, token_hash="3" * 64, expires_at=later),
                 "intent_id")
        # Tokens and intents are disposable: they go with their identity.
        _remove_identity(migrated_url, user_id)
        for table in ("email_verification_token", "security_email_intent"):
            assert run(migrated_url, f"SELECT count(*) FROM {table} WHERE user_id = :id", {"id": user_id}) == [(0,)]
    finally:
        engine.dispose()


def test_postgres_enforces_the_security_email_intent_invariants(migrated_url):
    engine = create_engine(migrated_url)
    now = utc_now_naive()
    try:
        with Session(engine) as session:
            user_id = _register(session, "pg-intent@example.com")
            [pending] = session.exec(select(SecurityEmailIntent).where(SecurityEmailIntent.user_id == user_id)).all()
            assert (pending.purpose, pending.state) == ("EMAIL_VERIFICATION", "PENDING")

        def intent(**fields):
            row = {"user_id": user_id, "purpose": "EMAIL_VERIFICATION", "state": "CANCELLED", "created_at": now,
                   "send_deadline": now + timedelta(hours=1), "attempt_count": 0, "next_attempt_at": None,
                   "finished_at": now, "failure_class": None}
            row.update(fields)
            return SecurityEmailIntent(**row)

        def violates(constraint, **fields):
            with Session(engine) as session:
                session.add(intent(**fields))
                with pytest.raises(IntegrityError, match=constraint):
                    session.commit()

        with Session(engine) as session:  # terminal intents are kept, any number of them
            session.add_all([intent(), intent(), intent(state="SENT"),
                             intent(state="FAILED", failure_class="RETRIES_EXHAUSTED")])
            session.commit()
        # At most one unsent intent per identity and purpose.
        violates("uq_security_email_intent_unsent", state="PENDING", finished_at=None, next_attempt_at=now)
        violates("ck_security_email_intent_purpose", purpose="EMAIL_CHANGE")
        violates("ck_security_email_intent_state", state="RETRYING")
        violates("ck_security_email_intent_failure_class", state="FAILED", failure_class="TRANSIENT")
        violates("ck_security_email_intent_send_deadline", send_deadline=now)
        violates("ck_security_email_intent_attempt_count", attempt_count=-1)
        violates("ck_security_email_intent_lifecycle", finished_at=None)
        violates("ck_security_email_intent_lifecycle", next_attempt_at=now)
        violates("ck_security_email_intent_lifecycle", state="FAILED")
        violates("ck_security_email_intent_lifecycle", failure_class="PERMANENT")
        violates("ck_security_email_intent_finished_at", finished_at=now - timedelta(seconds=1))
        violates("fk_security_email_intent_user_id_useraccount", user_id=uuid.uuid4())
        _remove_identity(migrated_url, user_id)
        assert run(migrated_url, "SELECT count(*) FROM security_email_intent WHERE user_id = :id",
                   {"id": user_id}) == [(0,)]
    finally:
        engine.dispose()


def test_pending_registration_schema_is_intact(migrated_url):
    schema = catalog(migrated_url)
    indexes = {name: definition for _, name, definition in schema["indexes"]}
    assert "UNIQUE INDEX uq_security_email_intent_unsent" in indexes["uq_security_email_intent_unsent"]
    assert "WHERE ((state)::text = 'PENDING'::text)" in indexes["uq_security_email_intent_unsent"]
    # The security-email worker's due-intent scan (revision 5c8e2a7d4f19).
    assert "(next_attempt_at) WHERE ((state)::text = 'PENDING'::text)" in indexes["ix_security_email_intent_due"]
    definitions = {name: definition for _, name, _, definition in schema["constraints"]}
    assert "ON DELETE CASCADE" in definitions["fk_security_email_intent_user_id_useraccount"]
    assert "ON DELETE CASCADE" in definitions["fk_email_verification_token_intent_id_security_email_intent"]
    columns = {column for table, column, *_ in schema["columns"] if table == "security_email_intent"}
    assert columns == {"id", "user_id", "purpose", "state", "created_at", "send_deadline", "attempt_count",
                       "next_attempt_at", "finished_at", "failure_class"}  # no token, recipient or credential


def test_pending_registration_upgrade_discards_only_undeliverable_tokens():
    """Pre-D-53 tokens were generated synchronously and their plaintext was
    discarded, so nobody holds one: the upgrade deletes them, keeps every
    identity, and the downgrade removes only the intent table and column."""
    with temporary_database() as url:
        assert alembic(url, "upgrade", LOGIN_THROTTLE).returncode == 0
        built = catalog(url)
        at, user_id = datetime(2026, 10, 1, 8, 0), uuid4()
        run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, created_at, updated_at) "
                 "VALUES (:id, 'pending@example.com', 'x', 'Pending', 'PENDING_VERIFICATION', :at, :at)",
            {"id": user_id, "at": at})
        run(url, "INSERT INTO email_verification_token (id, user_id, token_hash, created_at, expires_at) "
                 "VALUES (:id, :user, :hash, :at, :expires)",
            {"id": uuid4(), "user": user_id, "hash": "a" * 64, "at": at, "expires": at + timedelta(days=1)})
        accounts = run(url, "SELECT * FROM useraccount")
        upgrade_head(url)
        assert run(url, "SELECT count(*) FROM email_verification_token") == [(0,)]
        assert run(url, "SELECT * FROM useraccount") == accounts
        assert run(url, "SELECT count(*) FROM security_email_intent") == [(0,)]
        head = catalog(url)
        result = alembic(url, "downgrade", LOGIN_THROTTLE)
        assert result.returncode == 0, result.stderr[-4000:]
        assert catalog(url) == built
        upgrade_head(url)
        assert catalog(url) == head


def test_downgrade_of_the_identity_foundation_restores_the_previous_identity_schema():
    with temporary_database() as url:
        upgrade_head(url)
        built = catalog(url)
        result = alembic(url, "downgrade", EMAIL_VERIFICATION)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert {table for (table,) in schema["tables"]} == \
            ACADEMY_TABLES | IDENTITY_TABLES - {"legal_consent", "auth_session", "login_throttle",
                                                "security_email_intent"} | {"alembic_version"}
        enums = dict(schema["enums"])
        assert enums["accountstatus"] == "ACTIVE,DISABLED"
        assert enums["identityrole"] == "MEMBER,STAFF,MENTOR,ADMIN"
        assert "legaldocumenttype" not in enums
        assert "ck_useraccount_status_email_verification" not in {name for _, name, _, _ in schema["constraints"]}
        assert schema["version"] == EMAIL_VERIFICATION
        upgrade_head(url)
        assert catalog(url) == built


def test_identity_foundation_upgrade_maps_existing_identities_without_losing_them():
    """Existing identities survive the enum replacement: states are mapped,
    the retired MEMBER grants are removed, every other row and value is kept;
    the downgrade maps the states back."""
    with temporary_database() as url:
        result = alembic(url, "upgrade", EMAIL_VERIFICATION)
        assert result.returncode == 0, result.stderr[-4000:]
        at = datetime(2026, 9, 1, 8, 0)
        people = {  # email: (previous status, verified, previous roles)
            "admin@example.com": ("ACTIVE", True, ("ADMIN", "MEMBER")),
            "registrant@example.com": ("ACTIVE", False, ("MEMBER",)),
            "closed@example.com": ("DISABLED", True, ("MEMBER",)),
            "closed-unverified@example.com": ("DISABLED", False, ("STAFF",)),
        }
        for email, (status, verified, roles) in people.items():
            user_id = uuid4()
            run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, email_verified_at, "
                     "created_at, updated_at) VALUES (:id, :email, :hash, :name, :status, :verified, :at, :at)",
                {"id": user_id, "email": email, "hash": f"hash-{email}", "name": email.split("@")[0],
                 "status": status, "verified": at if verified else None, "at": at})
            for role in roles:
                run(url, "INSERT INTO userrole (user_id, role, created_at) VALUES (:id, :role, :at)",
                    {"id": user_id, "role": role, "at": at})

        def identities():
            rows = run(url, "SELECT email, status::text, id, email_verified_at, hashed_password, full_name, "
                            "created_at, updated_at FROM useraccount")
            return {email: (status, rest) for email, status, *rest in rows}

        def grants():
            return sorted(run(url, "SELECT u.email, r.role::text, r.created_at FROM userrole r "
                                   "JOIN useraccount u ON u.id = r.user_id"))

        before = identities()
        kept_grants = [("admin@example.com", "ADMIN", at), ("closed-unverified@example.com", "STAFF", at)]
        upgrade_head(url)
        after = identities()
        assert {email: status for email, (status, _) in after.items()} == {
            "admin@example.com": "ACTIVE",
            "registrant@example.com": "PENDING_VERIFICATION",
            "closed@example.com": "DEACTIVATED",
            "closed-unverified@example.com": "DEACTIVATED",
        }
        assert {email: rest for email, (_, rest) in after.items()} == {email: rest for email, (_, rest) in before.items()}
        assert grants() == kept_grants

        result = alembic(url, "downgrade", EMAIL_VERIFICATION)
        assert result.returncode == 0, result.stderr[-4000:]
        assert identities() == before
        assert grants() == kept_grants  # retired MEMBER grants are not recreated


def test_identity_foundation_downgrade_refuses_while_an_identity_is_suspended():
    with temporary_database() as url:
        upgrade_head(url)
        run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, email_verified_at, "
                 "created_at, updated_at) VALUES (:id, 'held@example.com', 'x', 'Held', 'SUSPENDED', :at, :at, :at)",
            {"id": uuid4(), "at": datetime(2026, 9, 1)})
        built = catalog(url)
        result = alembic(url, "downgrade", EMAIL_VERIFICATION)
        assert result.returncode != 0
        assert "SUSPENDED" in result.stderr
        assert catalog(url) == built  # nothing was changed


def test_postgres_enforces_the_identity_lifecycle_and_role_model(migrated_url):
    engine = create_engine(migrated_url)
    now = utc_now_naive()

    def identity(email, status, verified):
        return UserAccount(email=email, hashed_password="x", full_name="Person", status=status,
                           email_verified_at=now if verified else None)

    try:
        lifecycle = {  # every state, with the verification state it implies
            "lifecycle-pending@example.com": (AccountStatus.PENDING_VERIFICATION, False),
            "lifecycle-active@example.com": (AccountStatus.ACTIVE, True),
            "lifecycle-suspended@example.com": (AccountStatus.SUSPENDED, True),
            "lifecycle-deactivated@example.com": (AccountStatus.DEACTIVATED, True),
            # A DISABLED identity that never verified migrates to this.
            "lifecycle-legacy@example.com": (AccountStatus.DEACTIVATED, False),
        }
        with Session(engine) as session:
            session.add_all([identity(email, *state) for email, state in lifecycle.items()])
            session.commit()
        with Session(engine) as session:
            stored = session.exec(select(UserAccount).where(UserAccount.email.like("lifecycle-%"))).all()
            assert {user.email: (user.status, user.email_verified) for user in stored} == lifecycle
            assert {user.email for user in stored if user.can_authenticate} == {"lifecycle-active@example.com"}

        for email, status, verified in (("verified-pending@example.com", AccountStatus.PENDING_VERIFICATION, True),
                                        ("unverified-active@example.com", AccountStatus.ACTIVE, False)):
            with Session(engine) as session:
                session.add(identity(email, status, verified))
                with pytest.raises(IntegrityError, match="ck_useraccount_status_email_verification"):
                    session.commit()

        for status in ("DISABLED", "ACADEMY_ACTIVE", "MEMBER_ACTIVE", "active"):
            with pytest.raises(DataError, match="invalid input value for enum accountstatus"):
                run(migrated_url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, "
                                  "created_at, updated_at) VALUES (:id, 'bad-state@example.com', 'x', 'X', :status, "
                                  ":at, :at)", {"id": uuid4(), "status": status, "at": now})

        [(active_id,)] = run(migrated_url, "SELECT id FROM useraccount WHERE email = 'lifecycle-active@example.com'")
        with Session(engine) as session:
            session.add_all([UserRole(user_id=active_id, role=role) for role in IdentityRole])
            session.commit()
        assert sorted(run(migrated_url, "SELECT role::text FROM userrole WHERE user_id = :id", {"id": active_id})) == \
            [("ADMIN",), ("MENTOR",), ("STAFF",)]
        with pytest.raises(DataError, match="invalid input value for enum identityrole"):
            run(migrated_url, "INSERT INTO userrole (user_id, role, created_at) VALUES (:id, 'MEMBER', :at)",
                {"id": active_id, "at": now})
    finally:
        engine.dispose()


def test_auth_session_schema_is_intact(migrated_url):
    schema = catalog(migrated_url)
    constraints = {(table, name, kind) for table, name, kind, _ in schema["constraints"] if table == "auth_session"}
    assert constraints == {
        ("auth_session", "auth_session_pkey", "p"),
        ("auth_session", "uq_auth_session_token_hash", "u"),
        ("auth_session", "fk_auth_session_user_id_useraccount", "f"),
        ("auth_session", "ck_auth_session_token_hash_sha256_hex", "c"),
        ("auth_session", "ck_auth_session_absolute_expiry", "c"),
        ("auth_session", "ck_auth_session_last_seen_at", "c"),
        ("auth_session", "ck_auth_session_revocation", "c"),
        ("auth_session", "ck_auth_session_revoked_at", "c"),
        ("auth_session", "ck_auth_session_revoked_reason", "c"),
    }
    definitions = {name: definition for _, name, _, definition in schema["constraints"]}
    assert "ON DELETE CASCADE" in definitions["fk_auth_session_user_id_useraccount"]
    indexes = {name: definition for table, name, definition in schema["indexes"] if table == "auth_session"}
    assert set(indexes) == {"auth_session_pkey", "uq_auth_session_token_hash", "ix_auth_session_user_id_active",
                            "ix_auth_session_absolute_expires_at"}
    assert indexes["ix_auth_session_user_id_active"].endswith("(user_id) WHERE (revoked_at IS NULL)")
    assert indexes["ix_auth_session_absolute_expires_at"].endswith("(absolute_expires_at)")
    columns = {column: (udt, nullable, length) for table, column, udt, nullable, _, length, *_ in schema["columns"]
               if table == "auth_session"}
    assert columns == {
        "id": ("uuid", "NO", 0), "user_id": ("uuid", "NO", 0), "token_hash": ("varchar", "NO", 64),
        "created_at": ("timestamp", "NO", 0), "last_seen_at": ("timestamp", "NO", 0),
        "absolute_expires_at": ("timestamp", "NO", 0), "revoked_at": ("timestamp", "YES", 0),
        "revoked_reason": ("varchar", "YES", 32),
    }


def test_downgrade_of_auth_sessions_removes_only_its_table():
    with temporary_database() as url:
        assert alembic(url, "upgrade", LOGIN_THROTTLE).returncode == 0
        built = catalog(url)
        result = alembic(url, "downgrade", IDENTITY_FOUNDATION)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert {table for (table,) in schema["tables"]} == \
            ACADEMY_TABLES | IDENTITY_TABLES - {"auth_session", "login_throttle", "security_email_intent"} | \
            {"alembic_version"}
        assert {key: value for key, value in schema.items() if key != "version"} == {
            key: [row for row in value if "auth_session" not in row and "login_throttle" not in row]
            for key, value in built.items() if key != "version"}
        assert schema["version"] == IDENTITY_FOUNDATION
        assert alembic(url, "upgrade", LOGIN_THROTTLE).returncode == 0
        assert catalog(url) == built


def test_auth_session_upgrade_keeps_a_populated_database_intact():
    """The session revision is additive: on a database that already holds
    identities, roles, verification tokens and consents, it changes no row,
    and sessions can be created for the existing identities afterwards."""
    with temporary_database() as url:
        result = alembic(url, "upgrade", IDENTITY_FOUNDATION)
        assert result.returncode == 0, result.stderr[-4000:]
        at = datetime(2026, 9, 1, 8, 0)
        people = {"admin@example.com": ("ACTIVE", at, "ADMIN"), "member@example.com": ("ACTIVE", at, None),
                  "pending@example.com": ("PENDING_VERIFICATION", None, None),
                  "held@example.com": ("SUSPENDED", at, "STAFF")}
        ids = {}
        for email, (status, verified, role) in people.items():
            ids[email] = uuid4()
            run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, email_verified_at, "
                     "created_at, updated_at) VALUES (:id, :email, :hash, 'Person', :status, :verified, :at, :at)",
                {"id": ids[email], "email": email, "hash": f"hash-{email}", "status": status, "verified": verified,
                 "at": at})
            if role:
                run(url, "INSERT INTO userrole (user_id, role, created_at) VALUES (:id, :role, :at)",
                    {"id": ids[email], "role": role, "at": at})
        run(url, "INSERT INTO email_verification_token (id, user_id, token_hash, created_at, expires_at) "
                 "VALUES (:id, :user, :hash, :at, :expires)",
            {"id": uuid4(), "user": ids["pending@example.com"], "hash": "a" * 64, "at": at,
             "expires": at + timedelta(days=1)})
        run(url, "INSERT INTO legal_consent (id, user_id, document_type, document_version, accepted_at) "
                 "VALUES (:id, :user, 'TERMS_OF_SERVICE', '2026-09', :at)",
            {"id": uuid4(), "user": ids["member@example.com"], "at": at})

        def contents():
            return {table: sorted(map(tuple, run(url, f"SELECT * FROM {table}")), key=repr)
                    for table in ("useraccount", "userrole", "email_verification_token", "legal_consent")}

        before = contents()
        result = alembic(url, "upgrade", LOGIN_THROTTLE)
        assert result.returncode == 0, result.stderr[-4000:]
        assert contents() == before
        assert run(url, "SELECT count(*) FROM auth_session") == [(0,)]

        engine = create_engine(url)
        try:
            with Session(engine) as session:
                issued = create_session(session, user_id=ids["admin@example.com"],
                                        verified_password_hash="hash-admin@example.com")
                session.commit()
            with Session(engine) as session:
                assert resolve_session(session, issued.token).user.email == "admin@example.com"
        finally:
            engine.dispose()


def test_postgres_enforces_the_auth_session_invariants(migrated_url):
    engine = create_engine(migrated_url)
    now = utc_now_naive()
    expires = now + timedelta(days=90)
    try:
        with Session(engine) as session:
            user = create_user(session, email="session-invariants@example.com", password="session-invariants-pw",
                               full_name="Sessions")
            session.commit()
            user_id = user.id

        def insert(**fields):
            row = {"id": uuid4(), "user_id": user_id, "token_hash": uuid4().hex * 2, "created_at": now,
                   "last_seen_at": now, "absolute_expires_at": expires, "revoked_at": None, "revoked_reason": None}
            row.update(fields)
            run(migrated_url, "INSERT INTO auth_session (id, user_id, token_hash, created_at, last_seen_at, "
                              "absolute_expires_at, revoked_at, revoked_reason) VALUES (:id, :user_id, :token_hash, "
                              ":created_at, :last_seen_at, :absolute_expires_at, :revoked_at, :revoked_reason)", row)

        def violates(constraint, **fields):
            with pytest.raises(IntegrityError, match=constraint):
                insert(**fields)

        insert(token_hash="0" * 64)
        violates("uq_auth_session_token_hash", token_hash="0" * 64)
        violates("ck_auth_session_token_hash_sha256_hex", token_hash="A" * 64)
        violates("ck_auth_session_token_hash_sha256_hex", token_hash="g" * 64)
        violates("ck_auth_session_token_hash_sha256_hex", token_hash="0" * 63 + " ")
        violates("ck_auth_session_token_hash_sha256_hex", token_hash="x" * 43)  # a raw token is not a digest
        violates("ck_auth_session_absolute_expiry", absolute_expires_at=now)
        violates("ck_auth_session_last_seen_at", last_seen_at=now - timedelta(seconds=1))
        violates("ck_auth_session_last_seen_at", last_seen_at=expires + timedelta(seconds=1))
        violates("ck_auth_session_revocation", revoked_at=now)
        violates("ck_auth_session_revocation", revoked_reason="LOGOUT")
        violates("ck_auth_session_revoked_at", revoked_at=now - timedelta(seconds=1), revoked_reason="LOGOUT")
        violates("ck_auth_session_revoked_reason", revoked_at=now, revoked_reason="SUPERSEDED")
        violates("ck_auth_session_revoked_reason", revoked_at=now, revoked_reason="logout")
        violates("fk_auth_session_user_id_useraccount", user_id=uuid4())
        for reason in SessionRevocationReason:
            insert(revoked_at=now, revoked_reason=reason.value)
        # Sessions are disposable: they go with their identity.
        run(migrated_url, "DELETE FROM useraccount WHERE id = :id", {"id": user_id})
        assert run(migrated_url, "SELECT count(*) FROM auth_session WHERE user_id = :id", {"id": user_id}) == [(0,)]
    finally:
        engine.dispose()


def test_postgres_enforces_the_legal_consent_record(migrated_url):
    engine = create_engine(migrated_url)
    accepted = datetime(2026, 10, 2, 9, 15, 30, 123456)
    terms, privacy = LegalDocumentType.TERMS_OF_SERVICE, LegalDocumentType.PRIVACY_POLICY
    try:
        with Session(engine) as session:
            user = create_user(session, email="consenting@example.com", password="consenting-password",
                               full_name="Consenting Person")
            session.flush()
            session.add_all([
                LegalConsent(user_id=user.id, document_type=terms, document_version="2026-09-01", accepted_at=accepted),
                LegalConsent(user_id=user.id, document_type=privacy, document_version="2026-09-01", accepted_at=accepted),
                # A later version is a new row; the earlier acceptance stays on record.
                LegalConsent(user_id=user.id, document_type=terms, document_version="2026-10-01",
                             accepted_at=accepted + timedelta(days=30)),
            ])
            session.commit()
            user_id = user.id

        assert sorted(run(migrated_url, "SELECT document_type::text, document_version, accepted_at FROM legal_consent "
                                        "WHERE user_id = :id", {"id": user_id})) == [
            ("PRIVACY_POLICY", "2026-09-01", accepted), ("TERMS_OF_SERVICE", "2026-09-01", accepted),
            ("TERMS_OF_SERVICE", "2026-10-01", accepted + timedelta(days=30))]
        with Session(engine) as session:  # an identity's accepted version of a document is its latest row
            def latest(document_type):
                return session.exec(select(LegalConsent.document_version)
                                    .where(LegalConsent.user_id == user_id, LegalConsent.document_type == document_type)
                                    .order_by(LegalConsent.accepted_at.desc())).first()
            assert (latest(terms), latest(privacy)) == ("2026-10-01", "2026-09-01")

        def violates(row, constraint):
            with Session(engine) as session:
                session.add(row)
                with pytest.raises(IntegrityError, match=constraint):
                    session.commit()

        violates(LegalConsent(user_id=uuid.uuid4(), document_type=terms, document_version="2026-09-01"),
                 "fk_legal_consent_user_id_useraccount")
        violates(LegalConsent(user_id=user_id, document_type=privacy, document_version="  "),
                 "ck_legal_consent_document_version_not_blank")
        insert = ("INSERT INTO legal_consent (id, user_id, document_type, document_version, accepted_at) "
                  "VALUES (:id, :user_id, :document_type, :document_version, :accepted_at)")
        for column in ("document_type", "document_version", "accepted_at"):
            values = {"id": uuid4(), "user_id": user_id, "document_type": "PRIVACY_POLICY",
                      "document_version": "v1", "accepted_at": accepted} | {column: None}
            with pytest.raises(IntegrityError, match="not-null"):
                run(migrated_url, insert, values)
        with pytest.raises(DataError, match="invalid input value for enum legaldocumenttype"):
            run(migrated_url, insert, {"id": uuid4(), "user_id": user_id, "document_type": "COOKIE_POLICY",
                                       "document_version": "v1", "accepted_at": accepted})
        # Consent is not deleted with its identity: removing such an identity is a retention decision.
        with pytest.raises(IntegrityError, match="fk_legal_consent_user_id_useraccount"):
            run(migrated_url, "DELETE FROM useraccount WHERE id = :id", {"id": user_id})
        assert run(migrated_url, "SELECT count(*) FROM legal_consent WHERE user_id = :id", {"id": user_id}) == [(3,)]
    finally:
        engine.dispose()


def test_postgres_enforces_the_academy_invariants(migrated_url):
    """The Academy constraints hold in PostgreSQL itself, not only in SQLite."""
    engine = create_engine(migrated_url)
    start = datetime(2026, 10, 3, 4, 30)

    def violates(row, constraint):
        with Session(engine) as session:
            session.add(row)
            with pytest.raises(IntegrityError, match=constraint):
                session.commit()

    try:
        with Session(engine) as session:
            operator = create_user(session, email="academy-admin@example.com", password="admin-password",
                                   full_name="Academy Admin", roles=[IdentityRole.ADMIN])
            member = create_user(session, email="academy-member@example.com", password="member-password",
                                 full_name="Academy Member")
            session.flush()  # create_user only stages the identities
            events = [
                AcademyEvent(slug=slug, title=slug, event_type=AcademyEventType.OPEN_SESSION,
                             delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
                             status=AcademyEventStatus.PUBLISHED, published_at=start,
                             created_by_id=operator.id, updated_by_id=operator.id)
                for slug in ("market-structure", "risk-basics")
            ]
            session.add_all(events)
            session.flush()
            sessions = [
                AcademyEventSession(event_id=event.id, starts_at=start, ends_at=start + timedelta(hours=2),
                                    delivery_mode=AcademyDeliveryMode.ONLINE,
                                    created_by_id=operator.id, updated_by_id=operator.id)
                for event in events
            ]
            participant = AcademyParticipant(user_id=member.id)
            session.add_all([*sessions, participant])
            session.flush()
            registration = AcademyRegistration(event_id=events[0].id, participant_id=participant.id,
                                               status=AcademyRegistrationStatus.CONFIRMED, confirmed_at=start,
                                               source=AcademyRegistrationSource.SELF_SERVICE)
            session.add(registration)
            session.commit()
            operator_id, event_ids, session_ids = operator.id, [e.id for e in events], [s.id for s in sessions]
            member_id, participant_id, registration_id = member.id, participant.id, registration.id

        def attendance(session_id, status):
            return AcademySessionAttendance(event_id=event_ids[0], session_id=session_id,
                                            registration_id=registration_id, status=status, recorded_by_id=operator_id)

        def resource(**fields):
            return AcademyResource(**({"event_id": event_ids[0], "title": "Slides", "url": "https://example.com/s",
                                       "resource_type": AcademyResourceType.PRESENTATION,
                                       "visibility": AcademyResourceVisibility.PUBLIC,
                                       "created_by_id": operator_id} | fields))

        violates(AcademyParticipant(user_id=member_id), "uq_academy_participant_user_id")
        violates(AcademyRegistration(event_id=event_ids[0], participant_id=participant_id,
                                     status=AcademyRegistrationStatus.WAITLISTED, waitlisted_at=start,
                                     source=AcademyRegistrationSource.ADMIN),
                 "uq_academy_registration_event_id_participant_id")
        violates(AcademyRegistration(event_id=event_ids[1], participant_id=participant_id,
                                     status=AcademyRegistrationStatus.CONFIRMED,
                                     source=AcademyRegistrationSource.SELF_SERVICE),
                 "ck_academy_registration_confirmed_at")
        violates(AcademyEventSession(event_id=event_ids[0], starts_at=start, ends_at=start,
                                     delivery_mode=AcademyDeliveryMode.ONLINE,
                                     created_by_id=operator_id, updated_by_id=operator_id),
                 "ck_academy_event_session_time_order")
        # The session belongs to another event than the registration.
        violates(attendance(session_ids[1], AcademyAttendanceStatus.ATTENDED),
                 "fk_academy_session_attendance_session_academy_event_session")
        violates(resource(session_id=session_ids[1]), "fk_academy_resource_session_academy_event_session")
        violates(resource(url="javascript:alert(1)"), "ck_academy_resource_url_scheme")

        with Session(engine) as session:
            session.add(attendance(session_ids[0], AcademyAttendanceStatus.PARTIAL))
            session.commit()
            assert session.execute(text("SELECT method::text FROM academy_session_attendance")).all() == [("MANUAL",)]
        violates(attendance(session_ids[0], AcademyAttendanceStatus.ABSENT),
                 "uq_academy_session_attendance_session_id_registration_id")
        with Session(engine) as session:  # registrations and attendance history block event deletion
            session.delete(session.get(AcademyEvent, event_ids[0]))
            with pytest.raises(IntegrityError, match="fk_academy_"):
                session.commit()
    finally:
        engine.dispose()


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
                create_user(session, email="member@example.com", password="member-password", full_name="Member")
                disabled = create_user(session, email="disabled@example.com", password="disabled-password", full_name="Disabled",
                                       roles=[IdentityRole.ADMIN])
                disabled.status = AccountStatus.DEACTIVATED
                session.commit()

            with app_client() as client:
                assert client.get("/api/v1/health").json() == {"status": "ok"}
                assert client.get("/api/v1/ready").json() == {"status": "ready"}

                def token(email, password):
                    return sign_in(client, email, password)

                admin = token("Admin@Example.com", "admin-password")
                member = token("member@example.com", "member-password")
                assert client.get("/api/v1/auth/me", headers=admin).json()["roles"] == ["admin"]
                assert client.get("/api/v1/auth/me", headers=member).json()["roles"] == []
                assert client.post("/api/v1/auth/login", json={"email": "member@example.com", "password": "wrong"}).status_code == 401
                assert client.post("/api/v1/auth/login", json={"email": "disabled@example.com", "password": "disabled-password"}).status_code == 401

                # Public account acquisition: registered, unable to sign in until verified.
                registrant = {"email": "Registrant@Example.com", "password": "registrant-passphrase",
                              "full_name": "Registrant", "accepted_terms_of_service_version": "terms-test-1",
                              "accepted_privacy_policy_version": "privacy-test-1"}
                assert client.post("/api/v1/auth/register", json=registrant).status_code == 202
                assert client.post("/api/v1/auth/register", json=registrant).status_code == 202  # restart: same answer
                assert client.post("/api/v1/auth/login", json={"email": "registrant@example.com",
                                                                "password": "registrant-passphrase"}).status_code == 403
                with Session(engine) as session:
                    registered = session.exec(select(UserAccount).where(UserAccount.email == "registrant@example.com")).one()
                    verification = issue_verification_token(session, registered.id)  # the worker's step
                    session.commit()
                proofs = {"token": verification, "password": "registrant-passphrase"}
                assert client.post("/api/v1/auth/verify-email", json={"token": verification}).status_code == 422
                assert client.post("/api/v1/auth/verify-email", json=proofs).status_code == 200
                assert client.post("/api/v1/auth/verify-email", json=proofs).status_code == 400
                registrant_token = token("registrant@example.com", "registrant-passphrase")
                assert client.get("/api/v1/auth/me", headers=registrant_token).json()["roles"] == []

            probe = app_client(admin_probe)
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


# --- Login throttle (Phase 03B, D-41) -------------------------------------------------

def test_login_throttle_schema_is_intact(migrated_url):
    schema = catalog(migrated_url)
    constraints = {(name, kind) for table, name, kind, _ in schema["constraints"] if table == "login_throttle"}
    assert constraints == {("login_throttle_pkey", "p"), ("ck_login_throttle_key_hash_hmac_hex", "c"),
                           ("ck_login_throttle_attempts_positive", "c")}
    indexes = {name: definition for table, name, definition in schema["indexes"] if table == "login_throttle"}
    assert set(indexes) == {"login_throttle_pkey", "ix_login_throttle_window_started_at"}
    assert indexes["ix_login_throttle_window_started_at"].endswith("(window_started_at)")
    columns = {column: (udt, nullable, length) for table, column, udt, nullable, _, length, *_ in schema["columns"]
               if table == "login_throttle"}
    assert columns == {"key_hash": ("varchar", "NO", 64), "window_started_at": ("timestamp", "NO", 0),
                       "attempts": ("int4", "NO", 0)}


def test_postgres_enforces_the_login_throttle_invariants(migrated_url):
    now = utc_now_naive()

    def insert(key_hash, attempts=1):
        run(migrated_url, "INSERT INTO login_throttle (key_hash, window_started_at, attempts) "
                          "VALUES (:key, :at, :attempts)", {"key": key_hash, "at": now, "attempts": attempts})

    insert("0" * 64)
    for key_hash, attempts, constraint in (("0" * 64, 1, "login_throttle_pkey"),
                                           ("A" * 64, 1, "ck_login_throttle_key_hash_hmac_hex"),
                                           ("person@example.com", 1, "ck_login_throttle_key_hash_hmac_hex"),
                                           ("203.0.113.7", 1, "ck_login_throttle_key_hash_hmac_hex"),
                                           ("1" * 64, 0, "ck_login_throttle_attempts_positive")):
        with pytest.raises(IntegrityError, match=constraint):
            insert(key_hash, attempts)


def test_downgrade_of_the_login_throttle_removes_only_its_table():
    with temporary_database() as url:
        assert alembic(url, "upgrade", LOGIN_THROTTLE).returncode == 0
        built = catalog(url)
        result = alembic(url, "downgrade", AUTH_SESSIONS)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert {table for (table,) in schema["tables"]} == \
            ACADEMY_TABLES | IDENTITY_TABLES - {"login_throttle", "security_email_intent"} | {"alembic_version"}
        assert {key: value for key, value in schema.items() if key != "version"} == {
            key: [row for row in value if "login_throttle" not in row] for key, value in built.items() if key != "version"}
        assert schema["version"] == AUTH_SESSIONS
        assert alembic(url, "upgrade", LOGIN_THROTTLE).returncode == 0
        assert catalog(url) == built


def test_login_throttle_upgrade_keeps_a_populated_database_intact():
    """Additive: identities and sessions created before the revision are
    untouched and keep authenticating."""
    with temporary_database() as url:
        result = alembic(url, "upgrade", AUTH_SESSIONS)
        assert result.returncode == 0, result.stderr[-4000:]
        engine = create_engine(url)
        try:
            with Session(engine) as session:
                user = create_user(session, email="before-throttle@example.com", password="before-throttle-pw",
                                   full_name="Before")
                session.commit()
                issued = create_session(session, user_id=user.id, verified_password_hash=user.hashed_password)
                session.commit()

            def contents():
                return {table: sorted(map(tuple, run(url, f"SELECT * FROM {table}")), key=repr)
                        for table in ("useraccount", "userrole", "auth_session")}

            before = contents()
            upgrade_head(url)
            assert contents() == before
            assert run(url, "SELECT count(*) FROM login_throttle") == [(0,)]
            with Session(engine) as session:
                assert resolve_session(session, issued.token).user.email == "before-throttle@example.com"
        finally:
            engine.dispose()


# --- Academy event participation-policy coverage (OQ-4 Backend Slice B, revision 1a3c9ef407e6) ------

def _insert_event(url, slug, *, delivery_mode="ONLINE", policy=None):
    """A raw academy_event row, so it works below and at the coverage revision."""
    user_id = run(url, "SELECT id FROM useraccount WHERE email = 'coverage-admin@example.com'")
    if not user_id:
        run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, email_verified_at, "
                 "created_at, updated_at) VALUES (:id, 'coverage-admin@example.com', 'x', 'Coverage', 'ACTIVE', "
                 ":at, :at, :at)", {"id": uuid4(), "at": datetime(2026, 10, 1, 8, 0)})
        user_id = run(url, "SELECT id FROM useraccount WHERE email = 'coverage-admin@example.com'")
    columns = ("id, slug, title, event_type, status, delivery_mode, waitlist_enabled, timezone, created_by_id, "
               "updated_by_id, created_at, updated_at")
    values = ":id, :slug, :slug, 'OPEN_SESSION', 'DRAFT', :mode, false, 'Asia/Kolkata', :user, :user, :at, :at"
    params = {"id": uuid4(), "slug": slug, "mode": delivery_mode, "user": user_id[0][0],
              "at": datetime(2026, 10, 1, 8, 0)}
    if policy is not None:
        columns, values, params = columns + ", participation_policy", values + ", :policy", params | {"policy": policy}
    run(url, f"INSERT INTO academy_event ({columns}) VALUES ({values})", params)


def test_event_policy_coverage_column_is_nullable_without_a_default(migrated_url):
    columns = {(table, column): (udt, nullable, default)
               for table, column, udt, nullable, default, *_ in catalog(migrated_url)["columns"]}
    assert columns[("academy_event", "participation_policy")] == ("academyparticipationpolicy", "YES", "")
    definitions = {name: definition for _, name, _, definition in catalog(migrated_url)["constraints"]}
    assert "participation_policy IS NULL" in definitions["ck_academy_event_participation_policy_online"]


def test_postgres_enforces_online_only_event_coverage(migrated_url):
    _insert_event(migrated_url, "coverage-online", policy="ACADEMY_PARTICIPATION")
    _insert_event(migrated_url, "uncovered-physical", delivery_mode="PHYSICAL")
    for mode in ("PHYSICAL", "HYBRID"):
        with pytest.raises(IntegrityError, match="ck_academy_event_participation_policy_online"):
            _insert_event(migrated_url, f"covered-{mode.lower()}", delivery_mode=mode,
                          policy="ACADEMY_PARTICIPATION")
    with pytest.raises(DataError):
        _insert_event(migrated_url, "unknown-policy", policy="OTHER_POLICY")


def test_event_policy_coverage_upgrade_leaves_existing_events_uncovered():
    """Additive, no backfill: events created before the revision keep every
    value and become NULL (not cleared for registration)."""
    with temporary_database() as url:
        assert alembic(url, "upgrade", SECURITY_EMAIL_DUE_INDEX).returncode == 0
        _insert_event(url, "before-online")
        _insert_event(url, "before-hybrid", delivery_mode="HYBRID")
        before = run(url, "SELECT * FROM academy_event ORDER BY slug")
        upgrade_head(url)
        after = run(url, "SELECT * FROM academy_event ORDER BY slug")
        assert [row[:len(before[0])] for row in after] == before
        assert run(url, "SELECT slug, participation_policy FROM academy_event ORDER BY slug") == [
            ("before-hybrid", None), ("before-online", None)]


def test_downgrade_of_event_policy_coverage_removes_only_its_column_constraint_and_enum():
    """Scoped to its own revision: built at EVENT_POLICY_COVERAGE, not head, so
    later revisions' objects are not part of the comparison."""
    with temporary_database() as url:
        assert alembic(url, "upgrade", EVENT_POLICY_COVERAGE).returncode == 0
        built = catalog(url)
        result = alembic(url, "downgrade", SECURITY_EMAIL_DUE_INDEX)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert ("academy_event", "participation_policy") not in {(t, c) for t, c, *_ in schema["columns"]}
        assert "academyparticipationpolicy" not in dict(schema["enums"])
        assert "ck_academy_event_participation_policy_online" not in {name for _, name, _, _ in schema["constraints"]}
        assert {key: value for key, value in schema.items() if key != "version"} == {
            key: [row for row in value if "participation_policy" not in repr(row) and "participationpolicy" not in repr(row)]
            for key, value in built.items() if key != "version"}
        assert schema["version"] == SECURITY_EMAIL_DUE_INDEX
        assert alembic(url, "upgrade", EVENT_POLICY_COVERAGE).returncode == 0
        assert catalog(url) == built


# --- Academy registration acknowledgement evidence (OQ-4 Slice C, revision 91f916993193) ------------

def test_acknowledgement_schema_is_intact(migrated_url):
    schema = catalog(migrated_url)
    columns = {column: (udt, nullable, default, length)
               for table, column, udt, nullable, default, length, *_ in schema["columns"]
               if table == ACKNOWLEDGEMENT_TABLE}
    assert columns == {
        "id": ("uuid", "NO", "", 0),
        "registration_id": ("uuid", "NO", "", 0),
        "policy": ("academyparticipationpolicy", "NO", "", 0),  # Slice B's type, reused
        "policy_version": ("varchar", "NO", "", 64),
        "acknowledged_at": ("timestamp", "NO", "", 0),  # set by the application, no database default
    }  # no IP address, user agent or other evidence
    definitions = {name: definition for table, name, _, definition in schema["constraints"]
                   if table == ACKNOWLEDGEMENT_TABLE}
    fk = definitions["fk_academy_registration_acknowledgement_registration_id"]
    assert "REFERENCES academy_registration(id)" in fk and "ON DELETE" not in fk
    assert "[^[:space:]]" in definitions["ck_academy_registration_ack_policy_version_not_blank"]
    indexes = {name: definition for table, name, definition in schema["indexes"] if table == ACKNOWLEDGEMENT_TABLE}
    assert "(registration_id, acknowledged_at)" in \
        indexes["ix_academy_registration_ack_registration_id_acknowledged_at"]
    assert not [row for row in schema["triggers"] if row[0] == ACKNOWLEDGEMENT_TABLE]


def test_postgres_enforces_the_acknowledgement_invariants(migrated_url):
    engine = create_engine(migrated_url)
    covered, now = AcademyParticipationPolicy.ACADEMY_PARTICIPATION, datetime(2026, 10, 10, 8, 0)
    try:
        with Session(engine) as session:
            operator = create_user(session, email="ack-admin@example.com", password="admin-password",
                                   full_name="Ack Admin", roles=[IdentityRole.ADMIN])
            member = create_user(session, email="ack-member@example.com", password="member-password",
                                 full_name="Ack Member")
            session.flush()
            event = AcademyEvent(slug="ack-event", title="Ack", event_type=AcademyEventType.OPEN_SESSION,
                                 delivery_mode=AcademyDeliveryMode.ONLINE, timezone="Asia/Kolkata",
                                 status=AcademyEventStatus.PUBLISHED, published_at=now, participation_policy=covered,
                                 created_by_id=operator.id, updated_by_id=operator.id)
            participant = AcademyParticipant(user_id=member.id)
            session.add_all([event, participant])
            session.flush()
            registration = AcademyRegistration(event_id=event.id, participant_id=participant.id,
                                               status=AcademyRegistrationStatus.CONFIRMED,
                                               source=AcademyRegistrationSource.SELF_SERVICE,
                                               registered_at=now, confirmed_at=now)
            session.add(registration)
            session.flush()
            session.add(AcademyRegistrationAcknowledgement(registration_id=registration.id, policy=covered,
                                                           policy_version="policy-1", acknowledged_at=now))
            session.commit()
            registration_id = registration.id

        def violates(error, **fields):
            values = dict(registration_id=registration_id, policy=covered, policy_version="policy-1",
                          acknowledged_at=now)
            with Session(engine) as session:
                session.add(AcademyRegistrationAcknowledgement(**(values | fields)))
                with pytest.raises(error):
                    session.commit()

        violates(IntegrityError, registration_id=uuid4())  # no such registration
        # Empty or whitespace-only, tabs, newlines and the other POSIX space characters included.
        for blank in ("", "   ", "\t", "\n", "\r\n", " \t\r\n\f\v "):
            violates(IntegrityError, policy_version=blank)
        with Session(engine) as session:  # any non-whitespace character is enough
            session.add(AcademyRegistrationAcknowledgement(registration_id=registration_id, policy=covered,
                                                           policy_version="\tv1\n", acknowledged_at=now))
            session.commit()
        violates(DataError, policy_version="x" * 65)
        # Evidence never goes with its registration: deleting one that has evidence fails (no ON DELETE).
        with pytest.raises(IntegrityError, match="fk_academy_registration_acknowledgement_registration_id"):
            run(migrated_url, "DELETE FROM academy_registration WHERE id = :id", {"id": registration_id})
        assert run(migrated_url, f"SELECT count(*) FROM {ACKNOWLEDGEMENT_TABLE} WHERE registration_id = :id",
                   {"id": registration_id}) == [(2,)]
    finally:
        engine.dispose()


def test_downgrade_of_the_acknowledgement_removes_only_its_table_and_keeps_the_policy_enum():
    """Scoped to its own revision: built at REGISTRATION_ACKNOWLEDGEMENT, not
    head, so later revisions' objects are not part of the comparison."""
    with temporary_database() as url:
        assert alembic(url, "upgrade", REGISTRATION_ACKNOWLEDGEMENT).returncode == 0
        built = catalog(url)
        result = alembic(url, "downgrade", EVENT_POLICY_COVERAGE)
        assert result.returncode == 0, result.stderr[-4000:]
        schema = catalog(url)
        assert ACKNOWLEDGEMENT_TABLE not in {table for (table,) in schema["tables"]}
        assert dict(schema["enums"])["academyparticipationpolicy"] == "ACADEMY_PARTICIPATION"  # owned by Slice B
        assert {key: value for key, value in schema.items() if key != "version"} == {
            key: [row for row in value if ACKNOWLEDGEMENT_TABLE not in repr(row)]
            for key, value in built.items() if key != "version"}
        assert schema["version"] == EVENT_POLICY_COVERAGE
        assert alembic(url, "upgrade", REGISTRATION_ACKNOWLEDGEMENT).returncode == 0
        assert catalog(url) == built


def test_acknowledgement_upgrade_keeps_existing_registrations_intact():
    """Additive: registrations made before the revision keep every value and
    have no evidence (none is invented for them)."""
    with temporary_database() as url:
        assert alembic(url, "upgrade", EVENT_POLICY_COVERAGE).returncode == 0
        _insert_event(url, "before-acknowledgement")
        member, at = uuid4(), datetime(2026, 10, 1, 8, 0)
        run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, email_verified_at, "
                 "created_at, updated_at) VALUES (:id, 'before-ack@example.com', 'x', 'Before', 'ACTIVE', :at, :at, :at)",
            {"id": member, "at": at})
        participant = uuid4()
        run(url, "INSERT INTO academy_participant (id, user_id, status, created_at, updated_at) "
                 "VALUES (:id, :user, 'ACTIVE', :at, :at)", {"id": participant, "user": member, "at": at})
        event_id = run(url, "SELECT id FROM academy_event WHERE slug = 'before-acknowledgement'")[0][0]
        run(url, "INSERT INTO academy_registration (id, event_id, participant_id, status, source, registered_at, "
                 "confirmed_at, created_at, updated_at) VALUES (:id, :event, :participant, 'CONFIRMED', "
                 "'SELF_SERVICE', :at, :at, :at, :at)",
            {"id": uuid4(), "event": event_id, "participant": participant, "at": at})
        before = run(url, "SELECT * FROM academy_registration")
        upgrade_head(url)
        assert run(url, "SELECT * FROM academy_registration") == before
        assert run(url, f"SELECT count(*) FROM {ACKNOWLEDGEMENT_TABLE}") == [(0,)]


# --- Password reset tokens (G-2A, Issue #136, revision c4e7a19b2d63) --------------------------

def test_password_reset_schema_is_intact(migrated_url):
    schema = catalog(migrated_url)
    columns = {column: (udt, nullable, default, length)
               for table, column, udt, nullable, default, length, *_ in schema["columns"] if table == RESET_TABLE}
    assert columns == {
        "id": ("uuid", "NO", "", 0),
        "user_id": ("uuid", "NO", "", 0),
        "intent_id": ("uuid", "NO", "", 0),
        "token_hash": ("varchar", "NO", "", 64),
        "created_at": ("timestamp", "NO", "", 0),
        "expires_at": ("timestamp", "NO", "", 0),
        "consumed_at": ("timestamp", "YES", "", 0),
    }  # a digest only: no token, URL, recipient or credential
    definitions = {name: definition for table, name, _, definition in schema["constraints"] if table == RESET_TABLE}
    assert set(definitions) == {"password_reset_token_pkey", "uq_password_reset_token_token_hash",
                                "fk_password_reset_token_user_id_useraccount",
                                "fk_password_reset_token_intent_id_security_email_intent",
                                "ck_password_reset_token_token_hash_sha256_hex", "ck_password_reset_token_expiry"}
    assert "ON DELETE CASCADE" in definitions["fk_password_reset_token_user_id_useraccount"]
    assert "ON DELETE CASCADE" in definitions["fk_password_reset_token_intent_id_security_email_intent"]
    indexes = {name for table, name, _ in schema["indexes"] if table == RESET_TABLE}
    assert indexes == {"password_reset_token_pkey", "uq_password_reset_token_token_hash",
                       "ix_password_reset_token_user_id", "ix_password_reset_token_intent_id"}
    purpose = {name: definition for _, name, _, definition in schema["constraints"]}["ck_security_email_intent_purpose"]
    assert "'EMAIL_VERIFICATION'" in purpose and "'PASSWORD_RESET'" in purpose
    assert not [row for row in schema["triggers"] if row[0] == RESET_TABLE]


def _reset_intent(session, user_id, now):
    intent = SecurityEmailIntent(user_id=user_id, purpose="PASSWORD_RESET", state="SENT", created_at=now,
                                 send_deadline=now + timedelta(minutes=15), attempt_count=1, finished_at=now)
    session.add(intent)
    session.commit()
    return intent.id


def test_postgres_enforces_the_password_reset_invariants(migrated_url):
    engine = create_engine(migrated_url)
    now = utc_now_naive()
    try:
        with Session(engine) as session:
            user = create_user(session, email="pg-reset@example.com", password="a-long-enough-passphrase",
                               full_name="Reset Person")
            session.commit()
            user_id = user.id
            intent_id = _reset_intent(session, user_id, now)  # the purpose CHECK allows PASSWORD_RESET

        def token(**fields):
            row = {"user_id": user_id, "intent_id": intent_id, "token_hash": uuid4().hex * 2, "created_at": now,
                   "expires_at": now + timedelta(hours=1)}
            row.update(fields)
            return PasswordResetToken(**row)

        def violates(constraint, **fields):
            with Session(engine) as session:
                session.add(token(**fields))
                with pytest.raises(IntegrityError, match=constraint):
                    session.commit()

        with Session(engine) as session:
            session.add(token(token_hash="0" * 64))
            session.commit()
        violates("uq_password_reset_token_token_hash", token_hash="0" * 64)
        violates("ck_password_reset_token_token_hash_sha256_hex", token_hash="A" * 64)
        violates("ck_password_reset_token_token_hash_sha256_hex", token_hash="x" * 43)  # a raw token
        violates("ck_password_reset_token_token_hash_sha256_hex", token_hash="0" * 63)
        violates("ck_password_reset_token_expiry", expires_at=now)
        violates("fk_password_reset_token_user_id_useraccount", user_id=uuid.uuid4())
        violates("fk_password_reset_token_intent_id_security_email_intent", intent_id=uuid.uuid4())
        # Tokens go with their intent, and intents and tokens with their identity.
        run(migrated_url, "DELETE FROM security_email_intent WHERE id = :id", {"id": intent_id})
        assert run(migrated_url, f"SELECT count(*) FROM {RESET_TABLE} WHERE user_id = :id", {"id": user_id}) == [(0,)]
        with Session(engine) as session:
            intent_id = _reset_intent(session, user_id, now)
            session.add(token())
            session.commit()
        _remove_identity(migrated_url, user_id)
        for table in (RESET_TABLE, "security_email_intent"):
            assert run(migrated_url, f"SELECT count(*) FROM {table} WHERE user_id = :id", {"id": user_id}) == [(0,)]
    finally:
        engine.dispose()


def test_downgrade_of_password_reset_removes_its_rows_table_and_purpose_first():
    with temporary_database() as url:
        assert alembic(url, "upgrade", REGISTRATION_ACKNOWLEDGEMENT).returncode == 0
        before = catalog(url)
        upgrade_head(url)
        built = catalog(url)
        assert built["version"] == PASSWORD_RESET
        at, user_id, intent_id = datetime(2026, 10, 13, 9, 0), uuid4(), uuid4()
        run(url, "INSERT INTO useraccount (id, email, hashed_password, full_name, status, email_verified_at, "
                 "created_at, updated_at) VALUES (:id, 'reset@example.com', 'x', 'Reset', 'ACTIVE', :at, :at, :at)",
            {"id": user_id, "at": at})
        for purpose, intent in (("PASSWORD_RESET", intent_id), ("EMAIL_VERIFICATION", uuid4())):
            run(url, "INSERT INTO security_email_intent (id, user_id, purpose, state, created_at, send_deadline, "
                     "attempt_count, finished_at) VALUES (:id, :user, :purpose, 'SENT', :at, :deadline, 1, :at)",
                {"id": intent, "user": user_id, "purpose": purpose, "at": at, "deadline": at + timedelta(minutes=15)})
        run(url, f"INSERT INTO {RESET_TABLE} (id, user_id, intent_id, token_hash, created_at, expires_at) "
                 "VALUES (:id, :user, :intent, :hash, :at, :expires)",
            {"id": uuid4(), "user": user_id, "intent": intent_id, "hash": "a" * 64, "at": at,
             "expires": at + timedelta(hours=1)})
        result = alembic(url, "downgrade", REGISTRATION_ACKNOWLEDGEMENT)
        assert result.returncode == 0, result.stderr[-4000:]
        assert catalog(url) == before
        assert run(url, "SELECT purpose FROM security_email_intent") == [("EMAIL_VERIFICATION",)]
        assert run(url, "SELECT count(*) FROM useraccount") == [(1,)]
        with pytest.raises(IntegrityError, match="ck_security_email_intent_purpose"):
            run(url, "INSERT INTO security_email_intent (id, user_id, purpose, state, created_at, send_deadline, "
                     "attempt_count, finished_at) VALUES (:id, :user, 'PASSWORD_RESET', 'SENT', :at, :deadline, 1, :at)",
                {"id": uuid4(), "user": user_id, "at": at, "deadline": at + timedelta(minutes=15)})
        upgrade_head(url)
        assert catalog(url) == built
