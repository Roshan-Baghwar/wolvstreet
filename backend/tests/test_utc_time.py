from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
import uuid

from sqlalchemy import DateTime
from sqlalchemy.dialects import postgresql, sqlite
from sqlmodel import Session, SQLModel, create_engine

from app.core.time import utc_now_naive
from app.models import (
    AcademySession,
    UserAccount,
    Attendance,
    Enrollment,
    EvaluationCycle,
    Lead,
    LegalConsent,
    Student,
    Subscription,
)
from app.models.enums import AttendanceStatus, ConsentDocumentType
from app.schemas.lead import LeadResponse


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

    first = Lead(full_name="First", email="first@example.com", phone="1")
    second = Lead(full_name="Second", email="second@example.com", phone="2")

    assert ControlledDateTime.calls == 2
    assert first.created_at == datetime(2026, 9, 8, 12, 0, 1)
    assert second.created_at == datetime(2026, 9, 8, 12, 0, 2)


def test_all_defaulted_model_timestamps_are_naive_utc():
    student_id = uuid.uuid4()
    product_id = uuid.uuid4()
    cohort_id = uuid.uuid4()
    enrollment_id = uuid.uuid4()
    session_id = uuid.uuid4()

    values = [
        UserAccount(email="admin@example.com", hashed_password="hash", full_name="Admin").created_at,
        Student(full_name="Student", email="student@example.com", phone="1").created_at,
        Enrollment(student_id=student_id, product_id=product_id, fee_amount=Decimal("1")).enrolled_at,
        Lead(full_name="Lead", email="lead@example.com", phone="2").created_at,
        LegalConsent(
            enrollment_id=enrollment_id,
            document_type=ConsentDocumentType.ENROLLMENT_AGREEMENT,
        ).signed_at,
        EvaluationCycle(enrollment_id=enrollment_id, cycle_number=1).created_at,
        AcademySession(
            cohort_id=cohort_id,
            title="Session",
            session_date=date(2026, 9, 8),
            start_time=time(9),
            end_time=time(10),
        ).created_at,
        Attendance(
            academy_session_id=session_id,
            enrollment_id=enrollment_id,
            status=AttendanceStatus.PRESENT,
        ).recorded_at,
        Subscription(enrollment_id=enrollment_id, next_billing_date=date(2026, 10, 8)).started_at,
    ]

    assert len(values) == 9
    assert all(value.tzinfo is None for value in values)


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


def test_sqlite_round_trip_preserves_timestamp_on_update():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine, tables=[Lead.__table__])

    with Session(engine) as session:
        lead = Lead(full_name="Lead", email="lead@example.com", phone="1")
        session.add(lead)
        session.commit()
        session.refresh(lead)
        created_at = lead.created_at

        lead.full_name = "Updated Lead"
        session.add(lead)
        session.commit()
        session.refresh(lead)

        assert lead.created_at == created_at
        assert lead.created_at.tzinfo is None


def test_timestamp_schema_serialization_remains_naive_iso_8601():
    payload = LeadResponse(
        id=uuid.uuid4(),
        full_name="Lead",
        email="lead@example.com",
        phone="1",
        status="new",
        created_at=datetime(2026, 9, 8, 12, 30, 45),
    ).model_dump(mode="json")

    assert payload["created_at"] == "2026-09-08T12:30:45"


def test_deprecated_utcnow_is_absent_from_backend_python_sources():
    backend_root = Path(__file__).resolve().parents[1]
    deprecated_call = "datetime." + "utcnow("
    offenders = []

    for scope in (backend_root / "app", backend_root / "tests"):
        for path in scope.rglob("*.py"):
            if deprecated_call in path.read_text(encoding="utf-8"):
                offenders.append(path.relative_to(backend_root).as_posix())

    assert offenders == []
