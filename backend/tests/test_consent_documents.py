import os
import tempfile
from pathlib import Path
from uuid import UUID

os.environ["DATABASE_URL"] = "sqlite:///./test_consent_documents.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.api.routes.consents import get_consent_document_storage
from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import AdminUser, LegalConsent, Enrollment
from app.models.enums import ConsentDocumentType, EnrollmentStatus
from app.services.consent_storage import InvalidStorageKey, LocalConsentDocumentStorage


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp_directory:
        SQLModel.metadata.drop_all(engine); SQLModel.metadata.create_all(engine)
        storage = LocalConsentDocumentStorage(Path(temp_directory) / "private-consents")
        app.dependency_overrides[get_session] = override_get_session
        app.dependency_overrides[get_consent_document_storage] = lambda: storage
        yield storage
        app.dependency_overrides.clear()


@pytest.fixture
def client(): return TestClient(app)


@pytest.fixture
def headers():
    with Session(engine) as session:
        admin = AdminUser(email="documents@example.com", hashed_password=hash_password("password"), full_name="Document Admin")
        session.add(admin); session.commit(); session.refresh(admin)
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


@pytest.fixture
def enrollment(client, headers):
    student = client.post("/api/v1/students", headers=headers, json={"full_name": "Consent Student", "email": "consent@example.com", "phone": "9999999999"}).json()
    product = client.post("/api/v1/products", headers=headers, json={"name": "Academy", "type": "academy", "price": "1000", "billing_cycle": "one_time", "duration_months": 3}).json()
    response = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": product["id"]})
    assert response.status_code == 201
    return response.json()


PDF_BYTES = b"%PDF-1.7\nprivate signed consent\n%%EOF"


def upload(client, headers, enrollment_id, document_type="enrollment_agreement", content=PDF_BYTES, filename="signed.pdf", mime="application/pdf"):
    return client.post(
        f"/api/v1/enrollments/{enrollment_id}/consents/upload",
        headers=headers,
        data={"document_type": document_type},
        files={"document": (filename, content, mime)},
    )


def test_successful_upload_stores_metadata_and_exact_bytes(client, headers, enrollment, database):
    response = upload(client, headers, enrollment["id"], filename="../../signed agreement.pdf")
    assert response.status_code == 201
    body = response.json()
    assert body["enrollment_id"] == enrollment["id"]
    assert body["document_type"] == "enrollment_agreement"
    assert body["document_original_name"] == "signed agreement.pdf"
    assert body["document_content_type"] == "application/pdf"
    assert body["document_size_bytes"] == len(PDF_BYTES)
    assert body["has_stored_document"] is True
    assert "document_storage_key" not in body
    with Session(engine) as session:
        consent = session.get(LegalConsent, UUID(body["id"]))
        stored_path = database._resolve(consent.document_storage_key)
        assert stored_path.is_relative_to(database.root)
        assert stored_path.read_bytes() == PDF_BYTES


def test_authenticated_retrieval_has_safe_headers(client, headers, enrollment):
    consent = upload(client, headers, enrollment["id"], filename="signed.pdf").json()
    response = client.get(f"/api/v1/consents/{consent['id']}/document", headers=headers)
    assert response.status_code == 200 and response.content == PDF_BYTES
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"] == 'inline; filename="signed.pdf"'
    assert response.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/v1/consents/{consent['id']}/document").status_code == 401


@pytest.mark.parametrize('state', [EnrollmentStatus.COMPLETED, EnrollmentStatus.WITHDRAWN])
def test_historical_documents_remain_retrievable(client, headers, enrollment, state):
    consent = upload(client, headers, enrollment['id']).json()
    with Session(engine) as session:
        row = session.get(Enrollment, UUID(enrollment['id']))
        row.status = state
        session.add(row); session.commit()
    response = client.get(f"/api/v1/consents/{consent['id']}/document", headers=headers)
    assert response.status_code == 200 and response.content == PDF_BYTES
    assert upload(client, headers, enrollment['id'], 'risk_disclosure').status_code == 409


def test_missing_consent_and_missing_object(client, headers, enrollment, database):
    assert client.get("/api/v1/consents/00000000-0000-0000-0000-000000000000/document", headers=headers).status_code == 404
    consent = upload(client, headers, enrollment["id"]).json()
    with Session(engine) as session:
        row = session.get(LegalConsent, UUID(consent["id"])); database.delete(row.document_storage_key)
    assert client.get(f"/api/v1/consents/{consent['id']}/document", headers=headers).status_code == 404


def test_legacy_url_consent_remains_usable(client, headers, enrollment):
    response = client.post(f"/api/v1/enrollments/{enrollment['id']}/consents", headers=headers, json={"document_type": "risk_disclosure", "document_url": "https://example.com/signed.pdf"})
    assert response.status_code == 201
    assert response.json()["document_url"] == "https://example.com/signed.pdf"
    assert response.json()["has_stored_document"] is False
    assert client.get(f"/api/v1/consents/{response.json()['id']}/document", headers=headers).status_code == 404


def test_duplicate_upload_returns_conflict_without_orphan(client, headers, enrollment, database):
    assert upload(client, headers, enrollment["id"]).status_code == 201
    before = set(database.root.rglob("*.pdf"))
    duplicate = upload(client, headers, enrollment["id"], filename="duplicate.pdf")
    assert duplicate.status_code == 409
    assert set(database.root.rglob("*.pdf")) == before


def test_database_failure_removes_request_object(client, headers, enrollment, database, monkeypatch):
    original_commit = Session.commit
    def failing_commit(self):
        raise IntegrityError("insert", {}, Exception("duplicate"))
    monkeypatch.setattr(Session, "commit", failing_commit)
    response = upload(client, headers, enrollment["id"])
    monkeypatch.setattr(Session, "commit", original_commit)
    assert response.status_code == 409
    assert not list(database.root.rglob("*.pdf"))


@pytest.mark.parametrize("content,mime,expected", [
    (PDF_BYTES, "text/plain", 415), (b"not a pdf", "application/pdf", 415), (b"", "application/pdf", 415),
])
def test_rejects_invalid_files(client, headers, enrollment, content, mime, expected):
    assert upload(client, headers, enrollment["id"], content=content, mime=mime).status_code == expected


def test_rejects_oversized_file(client, headers, enrollment, monkeypatch):
    from app.api.routes import consents
    monkeypatch.setattr(consents.get_settings(), "MAX_CONSENT_UPLOAD_BYTES", 8)
    assert upload(client, headers, enrollment["id"], content=b"%PDF-1234").status_code == 413


def test_manipulated_storage_key_cannot_escape_root(client, headers, enrollment, database):
    consent = upload(client, headers, enrollment["id"]).json()
    outside = database.root.parent / "secret.pdf"; outside.write_bytes(PDF_BYTES)
    with Session(engine) as session:
        row = session.get(LegalConsent, UUID(consent["id"])); row.document_storage_key = "../../secret.pdf"; session.add(row); session.commit()
    assert client.get(f"/api/v1/consents/{consent['id']}/document", headers=headers).status_code == 404
    with pytest.raises(InvalidStorageKey): database.open("../../secret.pdf")


def test_uploaded_consents_preserve_manual_payment_gating(client, headers, enrollment):
    payment = client.post(f"/api/v1/enrollments/{enrollment['id']}/payments", headers=headers, json={"amount": enrollment["fee_amount"], "gateway_ref": None}).json()
    blocked = client.patch(f"/api/v1/payments/{payment['id']}/status", headers=headers, json={"status": "paid"})
    assert blocked.status_code == 400
    for document_type in ConsentDocumentType:
        assert upload(client, headers, enrollment["id"], document_type.value).status_code == 201
    paid = client.patch(f"/api/v1/payments/{payment['id']}/status", headers=headers, json={"status": "paid"})
    assert paid.status_code == 200
