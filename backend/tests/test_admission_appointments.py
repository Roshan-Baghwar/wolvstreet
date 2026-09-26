from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateIndex, CreateTable
from sqlmodel import Session, SQLModel, create_engine, select

from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AdmissionAppointment, Lead
from app.models.enums import AppointmentMode, AppointmentStatus, LeadStatus
from app.schemas.admission_appointment import AppointmentScheduleRequest
from app.services.admission_appointments import reschedule_appointment
from tests.identity_helpers import admin_account


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


def sessions():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    app.dependency_overrides[get_session] = sessions
    yield
    app.dependency_overrides.clear()
    SQLModel.metadata.drop_all(engine)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_headers():
    with Session(engine) as session:
        admin = admin_account(
            email="appointments@example.com",
            hashed_password=hash_password("password"),
            full_name="Appointment Admin",
        )
        session.add(admin)
        session.commit()
        session.refresh(admin)
        return admin, {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


@pytest.fixture
def lead(client):
    response = client.post(
        "/api/v1/leads",
        json={
            "full_name": "Appointment Lead",
            "email": "appointment-lead@example.com",
            "phone": "9999999999",
        },
    )
    assert response.status_code == 201
    return response.json()


def future(hours=24):
    return datetime.now(timezone.utc) + timedelta(hours=hours)


def payload(hours=24, **overrides):
    result = {
        "scheduled_at": future(hours).isoformat(),
        "timezone": "Asia/Kolkata",
        "duration_minutes": 30,
        "mode": "offline",
        "location": "WOLVSTREET centre",
        "internal_notes": "Call before arrival.",
    }
    result.update(overrides)
    return result


def schedule(client, headers, lead_id, **overrides):
    return client.post(
        f"/api/v1/admin/leads/{lead_id}/appointments",
        headers=headers,
        json=payload(**overrides),
    )


def test_model_enums_defaults_constraints_and_postgresql_compilation():
    assert [item.value for item in AppointmentMode] == ["offline", "phone", "video"]
    assert [item.value for item in AppointmentStatus] == [
        "scheduled", "completed", "cancelled", "no_show", "rescheduled"
    ]
    appointment = AdmissionAppointment(
        lead_id=uuid4(),
        scheduled_at=future().replace(tzinfo=None),
        mode=AppointmentMode.OFFLINE,
        created_by_admin_id=uuid4(),
    )
    assert appointment.timezone == "Asia/Kolkata"
    assert appointment.duration_minutes == 30
    assert appointment.status == AppointmentStatus.SCHEDULED
    assert appointment.created_at.tzinfo is None
    assert appointment.updated_at.tzinfo is None
    assert len(AdmissionAppointment.__table__.foreign_keys) == 3

    table_sql = str(CreateTable(AdmissionAppointment.__table__).compile(dialect=postgresql.dialect()))
    index_sql = "\n".join(
        str(CreateIndex(index).compile(dialect=postgresql.dialect()))
        for index in AdmissionAppointment.__table__.indexes
    )
    assert "TIMESTAMP WITHOUT TIME ZONE" in table_sql
    assert "ck_admissionappointment_duration_minutes" in table_sql
    assert "WHERE status = 'SCHEDULED'" in index_sql


def test_sqlite_constraints_protect_active_and_replacement_uniqueness(admin_headers, lead):
    admin, _headers = admin_headers
    with Session(engine) as session:
        first = AdmissionAppointment(
            lead_id=UUID(lead["id"]),
            scheduled_at=future().replace(tzinfo=None),
            mode=AppointmentMode.PHONE,
            created_by_admin_id=admin.id,
        )
        session.add(first)
        session.commit()
        duplicate = AdmissionAppointment(
            lead_id=first.lead_id,
            scheduled_at=future(48).replace(tzinfo=None),
            mode=AppointmentMode.VIDEO,
            created_by_admin_id=admin.id,
        )
        session.add(duplicate)
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()

        first.status = AppointmentStatus.RESCHEDULED
        session.add(first)
        session.commit()
        replacement = AdmissionAppointment(
            lead_id=first.lead_id,
            scheduled_at=future(48).replace(tzinfo=None),
            mode=AppointmentMode.VIDEO,
            created_by_admin_id=admin.id,
            rescheduled_from_id=first.id,
        )
        session.add(replacement)
        session.commit()
        replacement.status = AppointmentStatus.CANCELLED
        session.add(replacement)
        session.commit()
        second_replacement = AdmissionAppointment(
            lead_id=first.lead_id,
            scheduled_at=future(72).replace(tzinfo=None),
            mode=AppointmentMode.VIDEO,
            created_by_admin_id=admin.id,
            rescheduled_from_id=first.id,
        )
        session.add(second_replacement)
        with pytest.raises(IntegrityError):
            session.commit()


def test_sqlite_migration_upgrade_and_downgrade():
    backend = Path(__file__).resolve().parents[1]
    migration_engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(migration_engine, tables=[Lead.__table__])
    with migration_engine.begin() as connection:
        # The identity table was still named adminuser at this revision.
        connection.exec_driver_sql("CREATE TABLE adminuser (id CHAR(32) PRIMARY KEY)")
        connection.exec_driver_sql(
            "CREATE TABLE alembic_version (version_num VARCHAR(32) PRIMARY KEY)"
        )
        connection.exec_driver_sql(
            "INSERT INTO alembic_version (version_num) VALUES ('e12a4b6c8d90')"
        )
        config = Config()
        config.set_main_option("script_location", str(backend / "alembic"))
        config.attributes["connection"] = connection
        command.upgrade(config, "f2a7c9d4e681")
        assert "admissionappointment" in inspect(connection).get_table_names()
        command.downgrade(config, "e12a4b6c8d90")
        assert "admissionappointment" not in inspect(connection).get_table_names()


def test_appointment_apis_require_authentication(client, lead):
    created = client.post(
        f"/api/v1/admin/leads/{lead['id']}/appointments", json=payload()
    )
    assert created.status_code == 401
    invalid = client.get(
        "/api/v1/admin/appointments",
        headers={"Authorization": "Bearer invalid"},
    )
    assert invalid.status_code == 401


@pytest.mark.parametrize("mode", ["offline", "phone", "video"])
def test_schedule_modes_normalize_utc_and_use_authenticated_creator(
    client, admin_headers, lead, mode
):
    admin, headers = admin_headers
    original_status = lead["status"]
    response = schedule(
        client,
        headers,
        lead["id"],
        mode=mode,
        scheduled_at="2030-01-02T09:30:00+05:30",
        location=None if mode == "phone" else "Instructions",
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["scheduled_at"] == "2030-01-02T04:00:00Z"
    assert body["created_by_admin_id"] == str(admin.id)
    assert body["status"] == "scheduled"
    assert body["internal_notes"] == "Call before arrival."
    assert "internal_notes" not in lead
    public_lead = client.get("/api/v1/leads", headers=headers).json()[0]
    assert public_lead["status"] == original_status
    assert "internal_notes" not in public_lead


@pytest.mark.parametrize(
    "body,expected",
    [
        ({"scheduled_at": "2030-01-01T10:00:00"}, 422),
        ({"timezone": "Not/A_Zone"}, 422),
        ({"duration_minutes": 14}, 422),
        ({"duration_minutes": 241}, 422),
        ({"scheduled_at": "2020-01-01T10:00:00+00:00"}, 422),
    ],
)
def test_schedule_validation(client, admin_headers, lead, body, expected):
    _admin, headers = admin_headers
    response = schedule(client, headers, lead["id"], **body)
    assert response.status_code == expected


def test_missing_lead_and_duplicate_active_return_clear_errors(client, admin_headers, lead):
    _admin, headers = admin_headers
    missing = schedule(client, headers, uuid4())
    assert missing.status_code == 404
    assert schedule(client, headers, lead["id"]).status_code == 201
    duplicate = schedule(client, headers, lead["id"], hours=48)
    assert duplicate.status_code == 409


def test_listing_filters_pagination_order_detail_and_history(client, admin_headers, lead):
    admin, headers = admin_headers
    first = schedule(
        client, headers, lead["id"], scheduled_at="2030-01-02T09:30:00Z"
    ).json()
    completed = client.patch(
        f"/api/v1/admin/appointments/{first['id']}/status",
        headers=headers,
        json={"status": "completed"},
    )
    assert completed.status_code == 200
    second = schedule(
        client,
        headers,
        lead["id"],
        scheduled_at="2030-01-03T09:30:00Z",
        mode="video",
    ).json()

    page = client.get("/api/v1/admin/appointments?limit=1&offset=0", headers=headers).json()
    assert page["total"] == 2 and len(page["items"]) == 1
    assert page["items"][0]["id"] == first["id"]
    assert client.get(
        f"/api/v1/admin/appointments?lead_id={lead['id']}&status=scheduled&mode=video",
        headers=headers,
    ).json()["items"][0]["id"] == second["id"]
    assert len(client.get(
        "/api/v1/admin/appointments?upcoming=true", headers=headers
    ).json()["items"]) == 2
    date_filtered = client.get(
        "/api/v1/admin/appointments?scheduled_from=2030-01-03T00:00:00Z"
        "&scheduled_to=2030-01-03T23:59:59Z",
        headers=headers,
    )
    assert date_filtered.status_code == 200
    assert [item["id"] for item in date_filtered.json()["items"]] == [second["id"]]
    assert client.get(
        "/api/v1/admin/appointments?scheduled_from=2030-01-01T00:00:00",
        headers=headers,
    ).status_code == 422
    detail = client.get(
        f"/api/v1/admin/appointments/{second['id']}", headers=headers
    ).json()
    assert detail["lead_name"] == lead["full_name"]
    history = client.get(
        f"/api/v1/admin/leads/{lead['id']}/appointments", headers=headers
    ).json()
    assert history["total"] == 2
    assert {item["status"] for item in history["items"]} == {"completed", "scheduled"}
    assert client.get(f"/api/v1/admin/appointments/{uuid4()}", headers=headers).status_code == 404

    with Session(engine) as session:
        past_lead = Lead(
            full_name="Past Lead", email="past@example.com", phone="1"
        )
        session.add(past_lead)
        session.commit()
        past = AdmissionAppointment(
            lead_id=past_lead.id,
            scheduled_at=datetime(2020, 1, 1),
            mode=AppointmentMode.PHONE,
            status=AppointmentStatus.COMPLETED,
            created_by_admin_id=admin.id,
        )
        session.add(past)
        session.commit()
        past_id = str(past.id)
    past_page = client.get(
        "/api/v1/admin/appointments?upcoming=false", headers=headers
    ).json()
    assert [item["id"] for item in past_page["items"]] == [past_id]


@pytest.mark.parametrize("target", ["completed", "cancelled", "no_show"])
def test_terminal_transitions_preserve_records_and_cannot_repeat(
    client, admin_headers, lead, target
):
    _admin, headers = admin_headers
    appointment = schedule(client, headers, lead["id"]).json()
    endpoint = f"/api/v1/admin/appointments/{appointment['id']}/status"
    first = client.patch(endpoint, headers=headers, json={"status": target})
    assert first.status_code == 200
    assert first.json()["status"] == target
    assert client.patch(endpoint, headers=headers, json={"status": target}).status_code == 409
    assert client.patch(endpoint, headers=headers, json={"status": "scheduled"}).status_code == 409
    assert client.get(
        f"/api/v1/admin/appointments/{appointment['id']}", headers=headers
    ).status_code == 200


def test_append_only_multistep_reschedule_chain(client, admin_headers, lead):
    _admin, headers = admin_headers
    original = schedule(client, headers, lead["id"], hours=24).json()
    first = client.post(
        f"/api/v1/admin/appointments/{original['id']}/reschedule",
        headers=headers,
        json=payload(hours=48, mode="phone"),
    )
    assert first.status_code == 201, first.text
    replacement = first.json()
    assert replacement["rescheduled_from_id"] == original["id"]
    assert replacement["status"] == "scheduled"
    assert client.get(
        f"/api/v1/admin/appointments/{original['id']}", headers=headers
    ).json()["status"] == "rescheduled"
    second = client.post(
        f"/api/v1/admin/appointments/{replacement['id']}/reschedule",
        headers=headers,
        json=payload(hours=72, mode="video"),
    )
    assert second.status_code == 201
    assert second.json()["rescheduled_from_id"] == replacement["id"]
    assert client.post(
        f"/api/v1/admin/appointments/{original['id']}/reschedule",
        headers=headers,
        json=payload(hours=96),
    ).status_code == 409
    assert client.get(
        f"/api/v1/admin/leads/{lead['id']}/appointments", headers=headers
    ).json()["total"] == 3


def test_terminal_appointment_cannot_be_rescheduled(client, admin_headers, lead):
    _admin, headers = admin_headers
    appointment = schedule(client, headers, lead["id"]).json()
    client.patch(
        f"/api/v1/admin/appointments/{appointment['id']}/status",
        headers=headers,
        json={"status": "cancelled"},
    )
    response = client.post(
        f"/api/v1/admin/appointments/{appointment['id']}/reschedule",
        headers=headers,
        json=payload(hours=48),
    )
    assert response.status_code == 409


def test_reschedule_commit_failure_rolls_back_original(admin_headers, lead, monkeypatch):
    admin, _headers = admin_headers
    with Session(engine) as setup:
        original = AdmissionAppointment(
            lead_id=UUID(lead["id"]),
            scheduled_at=future().replace(tzinfo=None),
            mode=AppointmentMode.OFFLINE,
            created_by_admin_id=admin.id,
        )
        setup.add(original)
        setup.commit()
        original_id = original.id

    with Session(engine) as session:
        real_commit = session.commit

        def fail_commit():
            raise IntegrityError("simulated", {}, Exception("conflict"))

        monkeypatch.setattr(session, "commit", fail_commit)
        with pytest.raises(HTTPException) as error:
            reschedule_appointment(
                session,
                appointment_id=original_id,
                admin_id=admin.id,
                payload=AppointmentScheduleRequest.model_validate(payload(hours=48)),
            )
        assert error.value.status_code == 409
        monkeypatch.setattr(session, "commit", real_commit)

    with Session(engine) as verify:
        original = verify.get(AdmissionAppointment, original_id)
        assert original.status == AppointmentStatus.SCHEDULED
        assert verify.exec(
            select(AdmissionAppointment).where(
                AdmissionAppointment.rescheduled_from_id == original_id
            )
        ).first() is None


def test_openapi_documents_admin_contract_and_timestamp_expectations(client):
    schema = client.get("/openapi.json").json()
    path = schema["paths"]["/api/v1/admin/appointments/{appointment_id}/reschedule"]
    assert "security" in path["post"]
    request_schema = schema["components"]["schemas"]["AppointmentScheduleRequest"]
    assert request_schema["properties"]["scheduled_at"]["description"]
    assert request_schema["properties"]["timezone"]["description"]
