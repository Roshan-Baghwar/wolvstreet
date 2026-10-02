from datetime import datetime, timezone
from pathlib import Path
import uuid

from sqlalchemy import DateTime
from sqlalchemy.dialects import postgresql, sqlite
from sqlmodel import Session, SQLModel, create_engine

from app.core.time import utc_now_naive
from app.models import IdentityRole, UserAccount, UserRole


def test_utc_clock_returns_naive_utc_compatible_with_persistence():
    before = datetime.now(timezone.utc).replace(tzinfo=None)
    value = utc_now_naive()
    after = datetime.now(timezone.utc).replace(tzinfo=None)

    assert value.tzinfo is None
    assert before <= value <= after


def test_model_defaults_call_clock_independently(monkeypatch):
    class ControlledDateTime:
        calls = 0

        @classmethod
        def now(cls, tz):
            assert tz is timezone.utc
            cls.calls += 1
            return datetime(2026, 9, 8, 12, 0, cls.calls, tzinfo=timezone.utc)

    monkeypatch.setattr("app.core.time.datetime", ControlledDateTime)

    first = UserRole(user_id=uuid.uuid4(), role=IdentityRole.MENTOR)
    second = UserRole(user_id=uuid.uuid4(), role=IdentityRole.STAFF)

    assert ControlledDateTime.calls == 2
    assert first.created_at == datetime(2026, 9, 8, 12, 0, 1)
    assert second.created_at == datetime(2026, 9, 8, 12, 0, 2)


def test_all_defaulted_model_timestamps_are_naive_utc():
    account = UserAccount(email="admin@example.com", hashed_password="hash", full_name="Admin")
    values = [
        account.created_at,
        account.updated_at,
        UserRole(user_id=uuid.uuid4(), role=IdentityRole.ADMIN).created_at,
    ]

    assert all(isinstance(value, datetime) and value.tzinfo is None for value in values)


def test_sqlalchemy_datetime_columns_preserve_naive_storage_contract():
    datetime_columns = [
        column
        for table in SQLModel.metadata.sorted_tables
        for column in table.columns
        if isinstance(column.type, DateTime)
    ]

    assert datetime_columns
    assert all(column.type.timezone is False for column in datetime_columns)
    assert {
        column.type.compile(dialect=postgresql.dialect())
        for column in datetime_columns
    } == {"TIMESTAMP WITHOUT TIME ZONE"}
    assert {
        column.type.compile(dialect=sqlite.dialect())
        for column in datetime_columns
    } == {"DATETIME"}


def test_sqlite_round_trip_preserves_created_at_and_advances_updated_at():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine, tables=[UserAccount.__table__, UserRole.__table__])

    with Session(engine) as session:
        account = UserAccount(email="person@example.com", hashed_password="hash", full_name="Person")
        session.add(account)
        session.commit()
        session.refresh(account)
        created_at, updated_at = account.created_at, account.updated_at

        account.full_name = "Updated Person"
        session.add(account)
        session.commit()
        session.refresh(account)

        assert account.created_at == created_at
        assert account.updated_at >= updated_at
        assert account.created_at.tzinfo is None and account.updated_at.tzinfo is None


def test_timestamp_serialization_remains_naive_iso_8601():
    account = UserAccount(
        email="person@example.com", hashed_password="hash", full_name="Person",
        created_at=datetime(2026, 9, 8, 12, 30, 45), updated_at=datetime(2026, 9, 8, 12, 30, 45),
    )

    assert account.model_dump(mode="json")["created_at"] == "2026-09-08T12:30:45"


def test_deprecated_utcnow_is_absent_from_backend_python_sources():
    backend_root = Path(__file__).resolve().parents[1]
    deprecated_call = "datetime." + "utcnow("
    offenders = []

    for scope in (backend_root / "app", backend_root / "tests", backend_root / "alembic"):
        for path in scope.rglob("*.py"):
            if deprecated_call in path.read_text(encoding="utf-8"):
                offenders.append(path.relative_to(backend_root).as_posix())

    assert offenders == []
