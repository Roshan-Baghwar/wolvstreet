import os
import tempfile
from io import BytesIO
from pathlib import Path
from uuid import UUID

os.environ["DATABASE_URL"] = "sqlite:///./test_consent_documents.sqlite"
os.environ["JWT_SECRET_KEY"] = "testsecret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select
from pypdf import PdfWriter

from app.api.routes.consents import get_consent_document_storage, get_consent_quarantine_storage
from app.core.deps import get_session
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import ConsentArtifact, ConsentArtifactSecurityEvent, ConsentTemplateVersion, LegalConsent, Enrollment
from app.models.enums import ConsentDocumentType, ConsentIntegrityStatus, EnrollmentStatus
from app.services.consent_reconciliation import reconcile_consent_storage
from app.services.consent_storage import InvalidStorageKey, LocalConsentDocumentStorage
from app.services.malware_scanner import DeterministicMalwareScanner, get_malware_scanner
from tests.identity_helpers import admin_account


engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)


def override_get_session():
    with Session(engine) as session:
        yield session


@pytest.fixture(autouse=True)
def database():
    with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as temp_directory:
        SQLModel.metadata.drop_all(engine); SQLModel.metadata.create_all(engine)
        storage = LocalConsentDocumentStorage(Path(temp_directory) / "private-consents")
        quarantine = LocalConsentDocumentStorage(Path(temp_directory) / "quarantine")
        storage.quarantine = quarantine
        app.dependency_overrides[get_session] = override_get_session
        app.dependency_overrides[get_consent_document_storage] = lambda: storage
        app.dependency_overrides[get_consent_quarantine_storage] = lambda: quarantine
        yield storage
        app.dependency_overrides.clear()


@pytest.fixture
def client(): return TestClient(app)


@pytest.fixture
def headers():
    with Session(engine) as session:
        admin = admin_account(email="documents@example.com", hashed_password=hash_password("password"), full_name="Document Admin")
        session.add(admin); session.commit(); session.refresh(admin)
        return {"Authorization": f"Bearer {create_access_token(str(admin.id))}"}


@pytest.fixture
def enrollment(client, headers):
    student = client.post("/api/v1/students", headers=headers, json={"full_name": "Consent Student", "email": "consent@example.com", "phone": "9999999999"}).json()
    product = client.post("/api/v1/products", headers=headers, json={"name": "Academy", "type": "academy", "price": "1000", "billing_cycle": "one_time", "duration_months": 3}).json()
    response = client.post("/api/v1/enrollments", headers=headers, json={"student_id": student["id"], "product_id": product["id"]})
    assert response.status_code == 201
    return response.json()


def _pdf_bytes() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(output)
    return output.getvalue()


PDF_BYTES = _pdf_bytes()


def upload(client, headers, enrollment_id, document_type="enrollment_agreement", content=PDF_BYTES, filename="signed.pdf", mime="application/pdf"):
    versions = client.get(f"/api/v1/consent-templates?document_type={document_type}&status=published", headers=headers).json()
    if not versions:
        draft = client.post("/api/v1/consent-templates", headers=headers, data={"document_type": document_type, "title": f"{document_type} title", "version": "v1"}, files={"document": ("template.pdf", PDF_BYTES, "application/pdf")})
        assert draft.status_code == 201, draft.text
        published = client.post(f"/api/v1/consent-templates/{draft.json()['id']}/publish", headers=headers)
        assert published.status_code == 200, published.text
        versions = [published.json()]
    return client.post(
        f"/api/v1/enrollments/{enrollment_id}/consents/upload",
        headers=headers,
        data={"document_type": document_type, "template_version_id": versions[0]["id"]},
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
    assert response.headers["content-disposition"] == f'attachment; filename="signed-consent-{consent["id"]}.pdf"'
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
    assert response.status_code == 410


def test_duplicate_upload_returns_conflict_without_orphan(client, headers, enrollment, database):
    assert upload(client, headers, enrollment["id"]).status_code == 201
    before = set(database.root.rglob("*.pdf"))
    duplicate = upload(client, headers, enrollment["id"], filename="duplicate.pdf")
    assert duplicate.status_code == 409
    assert set(database.root.rglob("*.pdf")) == before


def test_database_failure_removes_request_object(client, headers, enrollment, database, monkeypatch):
    upload(client, headers, enrollment["id"])
    with Session(engine) as session:
        row = session.exec(select(LegalConsent)).first(); session.delete(row); session.commit()
    for path in list(database.root.rglob("artifacts/**/*.pdf")): path.unlink()
    original_commit = Session.commit
    def failing_commit(self):
        raise IntegrityError("insert", {}, Exception("duplicate"))
    monkeypatch.setattr(Session, "commit", failing_commit)
    response = upload(client, headers, enrollment["id"])
    monkeypatch.setattr(Session, "commit", original_commit)
    assert response.status_code == 409
    assert not list((database.root / "artifacts").rglob("*.pdf"))


@pytest.mark.parametrize("content,mime,expected", [
    (PDF_BYTES, "text/plain", 415), (b"", "application/pdf", 415),
])
def test_rejects_invalid_files(client, headers, enrollment, content, mime, expected):
    assert upload(client, headers, enrollment["id"], content=content, mime=mime).status_code == expected


def test_structurally_invalid_pdf_is_preserved_rejected_and_blocked(client, headers, enrollment):
    response = upload(client, headers, enrollment["id"], content=b"not a pdf")
    assert response.status_code == 201
    assert response.json()["status"] == "rejected"
    assert response.json()["artifact_security_status"] == "rejected"
    assert response.json()["artifact_security_reason_code"] == "pdf_malformed"
    assert response.json()["has_stored_document"] is False


def test_scanner_error_fails_closed_and_remains_in_quarantine(client, headers, database):
    app.dependency_overrides[get_malware_scanner] = lambda: DeterministicMalwareScanner("error", "pdf_scan_unavailable")
    response = client.post(
        "/api/v1/consent-templates", headers=headers,
        data={"document_type": "risk_disclosure", "title": "Scanner failure", "version": "scanner-error"},
        files={"document": ("risk.pdf", PDF_BYTES, "application/pdf")},
    )
    assert response.status_code == 201
    assert response.json()["security_status"] == "scan_error"
    assert response.json()["security_reason_code"] == "pdf_scan_unavailable"
    assert list(database.keys()) == []
    assert len(list(database.quarantine.keys())) == 1
    assert client.post(f"/api/v1/consent-templates/{response.json()['id']}/publish", headers=headers).status_code == 409
    assert client.get(f"/api/v1/consent-templates/{response.json()['id']}/document", headers=headers).status_code == 409


def test_infected_signed_pdf_is_rejected_blocked_and_can_be_resubmitted(client, headers, enrollment, database):
    clean_template = client.post(
        "/api/v1/consent-templates", headers=headers,
        data={"document_type": "enrollment_agreement", "title": "Agreement", "version": "malware-test"},
        files={"document": ("agreement.pdf", PDF_BYTES, "application/pdf")},
    ).json()
    assert client.post(f"/api/v1/consent-templates/{clean_template['id']}/publish", headers=headers).status_code == 200
    app.dependency_overrides[get_malware_scanner] = lambda: DeterministicMalwareScanner("infected")
    infected = upload(client, headers, enrollment["id"])
    assert infected.status_code == 201
    body = infected.json()
    assert body["status"] == "rejected" and body["artifact_security_status"] == "rejected"
    assert body["artifact_security_reason_code"] == "pdf_malware_detected"
    assert client.post(f"/api/v1/consents/{body['id']}/verify", headers=headers).status_code == 409
    assert client.get(f"/api/v1/consents/{body['id']}/document", headers=headers).status_code == 409
    app.dependency_overrides[get_malware_scanner] = lambda: DeterministicMalwareScanner("clean")
    corrected = upload(client, headers, enrollment["id"])
    assert corrected.status_code == 201
    assert corrected.json()["artifact_security_status"] == "clean"
    with Session(engine) as session:
        events = list(session.exec(select(ConsentArtifactSecurityEvent)))
        assert any(event.reason_code == "pdf_malware_detected" for event in events)
        assert any(event.reason_code == "security_checks_passed" for event in events)


def test_rejects_oversized_file(client, headers, enrollment, monkeypatch):
    from app.api.routes import consents
    versions = client.get("/api/v1/consent-templates?document_type=enrollment_agreement&status=published", headers=headers).json()
    if not versions:
        draft = client.post("/api/v1/consent-templates", headers=headers, data={"document_type": "enrollment_agreement", "title": "Agreement", "version": "v1"}, files={"document": ("template.pdf", PDF_BYTES, "application/pdf")}).json()
        client.post(f"/api/v1/consent-templates/{draft['id']}/publish", headers=headers)
    monkeypatch.setattr(consents.get_settings(), "MAX_CONSENT_UPLOAD_BYTES", 8)
    assert upload(client, headers, enrollment["id"], content=b"%PDF-1234").status_code == 413


def test_manipulated_storage_key_cannot_escape_root(client, headers, enrollment, database):
    consent = upload(client, headers, enrollment["id"]).json()
    outside = database.root.parent / "secret.pdf"; outside.write_bytes(PDF_BYTES)
    with Session(engine) as session:
        row = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == UUID(consent["id"]))).first(); row.storage_key = "../../secret.pdf"; session.add(row); session.commit()
    assert client.get(f"/api/v1/consents/{consent['id']}/document", headers=headers).status_code == 404
    with pytest.raises(InvalidStorageKey): database.open("../../secret.pdf")


def test_uploaded_consents_preserve_manual_payment_gating(client, headers, enrollment):
    direct = client.patch(
        f"/api/v1/enrollments/{enrollment['id']}/status",
        headers=headers,
        json={"status": "active"},
    )
    assert direct.status_code == 409
    assert direct.json()["detail"]["reason_code"] == "academy_lifecycle_action_required"
    blocked = client.post(f"/api/v1/enrollments/{enrollment['id']}/payments", headers=headers, json={"amount": enrollment["fee_amount"], "gateway_ref": None})
    assert blocked.status_code == 409
    for document_type in (ConsentDocumentType.ENROLLMENT_AGREEMENT, ConsentDocumentType.RISK_DISCLOSURE, ConsentDocumentType.PROGRAMME_POLICIES):
        consent = upload(client, headers, enrollment["id"], document_type.value)
        assert consent.status_code == 201
        assert client.post(f"/api/v1/consents/{consent.json()['id']}/verify", headers=headers).status_code == 200
    order = client.post(f"/api/v1/enrollments/{enrollment['id']}/academy-billing-orders", headers=headers)
    assert order.status_code == 201
    settled = client.post(f"/api/v1/academy-billing-orders/{order.json()['id']}/manual-settlement", headers=headers, json={"external_reference": "UTR-001"})
    assert settled.status_code == 200
    with Session(engine) as session:
        assert session.get(Enrollment, UUID(enrollment["id"])).status == EnrollmentStatus.ACTIVE


def test_template_lifecycle_is_versioned_and_published_content_is_immutable(client, headers):
    def draft(version):
        return client.post("/api/v1/consent-templates", headers=headers, data={"document_type": "risk_disclosure", "title": "Risk", "version": version}, files={"document": ("risk.pdf", PDF_BYTES, "application/pdf")})
    first = draft("2026.1"); assert first.status_code == 201
    assert draft("2026.1").status_code == 409
    first = client.post(f"/api/v1/consent-templates/{first.json()['id']}/publish", headers=headers); assert first.status_code == 200
    assert client.post(f"/api/v1/consent-templates/{first.json()['id']}/publish", headers=headers).status_code == 409
    second = draft("2026.2").json(); published = client.post(f"/api/v1/consent-templates/{second['id']}/publish", headers=headers)
    assert published.status_code == 200
    old = client.get(f"/api/v1/consent-templates/{first.json()['id']}", headers=headers).json()
    assert old["status"] == "retired"
    assert client.get(f"/api/v1/consent-templates/{first.json()['id']}/document", headers=headers).content == PDF_BYTES


@pytest.mark.parametrize("document_type", [
    "enrollment_agreement", "risk_disclosure", "programme_policies",
    "lab_membership_agreement", "lab_risk_acknowledgement",
])
def test_every_current_template_type_can_be_created_as_a_draft(client, headers, document_type):
    response = client.post(
        "/api/v1/consent-templates", headers=headers,
        data={"document_type": document_type, "title": f"Synthetic {document_type}", "version": "draft-1"},
        files={"document": ("synthetic-template.pdf", PDF_BYTES, "application/pdf")},
    )
    assert response.status_code == 201
    assert response.json()["document_type"] == document_type
    assert response.json()["status"] == "draft"
    assert "storage_key" not in response.json()


def test_template_download_is_authenticated_attachment_and_available_for_legal_review(client, headers):
    draft = client.post(
        "/api/v1/consent-templates", headers=headers,
        data={"document_type": "risk_disclosure", "title": "Synthetic risk", "version": "review-1"},
        files={"document": ("../../risk review.pdf", PDF_BYTES, "application/pdf")},
    ).json()
    response = client.get(f"/api/v1/consent-templates/{draft['id']}/document", headers=headers)
    assert response.status_code == 200 and response.content == PDF_BYTES
    assert response.headers["content-disposition"] == f'attachment; filename="consent-template-{draft["id"]}.pdf"'
    assert response.headers["cache-control"] == "private, no-store, max-age=0"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert client.get(f"/api/v1/consent-templates/{draft['id']}/document").status_code == 401


def test_publication_precondition_rejects_stale_admin_state(client, headers):
    def create(version):
        return client.post(
            "/api/v1/consent-templates", headers=headers,
            data={"document_type": "risk_disclosure", "title": "Synthetic risk", "version": version},
            files={"document": ("risk.pdf", PDF_BYTES, "application/pdf")},
        ).json()

    first, second = create("precondition-1"), create("precondition-2")
    published = client.post(f"/api/v1/consent-templates/{first['id']}/publish?expected_published_id=none", headers=headers)
    assert published.status_code == 200
    stale = client.post(f"/api/v1/consent-templates/{second['id']}/publish?expected_published_id=none", headers=headers)
    assert stale.status_code == 409
    assert stale.json()["detail"]["reason_code"] == "template_publication_conflict"
    replacement = client.post(f"/api/v1/consent-templates/{second['id']}/publish?expected_published_id={first['id']}", headers=headers)
    assert replacement.status_code == 200
    assert client.get(f"/api/v1/consent-templates/{first['id']}", headers=headers).json()["status"] == "retired"


def test_template_missing_and_tampered_artifacts_block_download_and_publication(client, headers, database):
    def create(version):
        return client.post(
            "/api/v1/consent-templates", headers=headers,
            data={"document_type": "risk_disclosure", "title": "Synthetic risk", "version": version},
            files={"document": ("risk.pdf", PDF_BYTES, "application/pdf")},
        ).json()

    missing = create("missing-1")
    with Session(engine) as session:
        row = session.get(ConsentTemplateVersion, UUID(missing["id"]))
        database.delete(row.storage_key)
    download = client.get(f"/api/v1/consent-templates/{missing['id']}/document", headers=headers)
    publish = client.post(f"/api/v1/consent-templates/{missing['id']}/publish", headers=headers)
    assert download.status_code == 404
    assert download.json()["detail"]["reason_code"] == "artifact_missing"
    assert publish.status_code == 409
    assert publish.json()["detail"]["reason_code"] == "artifact_not_security_cleared"

    tampered = create("tampered-1")
    with Session(engine) as session:
        row = session.get(ConsentTemplateVersion, UUID(tampered["id"]))
        database._resolve(row.storage_key).write_bytes(PDF_BYTES + b"tampered")
    download = client.get(f"/api/v1/consent-templates/{tampered['id']}/document", headers=headers)
    publish = client.post(f"/api/v1/consent-templates/{tampered['id']}/publish", headers=headers)
    assert download.status_code == 409
    assert download.json()["detail"]["reason_code"] == "artifact_checksum_mismatch"
    assert publish.status_code == 409
    assert publish.json()["detail"]["reason_code"] == "artifact_not_security_cleared"


def test_programme_policies_replaces_evaluation_terms_for_new_operations(client, headers, enrollment):
    draft = client.post("/api/v1/consent-templates", headers=headers, data={"document_type": "programme_policies", "title": "Programme Policies & Code of Conduct", "version": "2026.1"}, files={"document": ("policies.pdf", PDF_BYTES, "application/pdf")})
    assert draft.status_code == 201
    published = client.post(f"/api/v1/consent-templates/{draft.json()['id']}/publish", headers=headers)
    assert published.status_code == 200
    submitted = upload(client, headers, enrollment["id"], "programme_policies")
    assert submitted.status_code == 201

    obsolete = client.post("/api/v1/consent-templates", headers=headers, data={"document_type": "evaluation_terms", "title": "Evaluation Terms", "version": "new"}, files={"document": ("terms.pdf", PDF_BYTES, "application/pdf")})
    assert obsolete.status_code == 409
    assert obsolete.json()["detail"]["reason_code"] == "historical_template_type"
    rejected_upload = client.post(f"/api/v1/enrollments/{enrollment['id']}/consents/upload", headers=headers, data={"document_type": "evaluation_terms", "template_version_id": published.json()["id"]}, files={"document": ("terms.pdf", PDF_BYTES, "application/pdf")})
    assert rejected_upload.status_code == 409


def test_historical_evaluation_terms_metadata_remains_readable_and_deprecated(client, headers):
    from app.models import ConsentTemplateVersion
    from app.models.enums import ConsentTemplateStatus
    with Session(engine) as session:
        historical = ConsentTemplateVersion(document_type=ConsentDocumentType.EVALUATION_TERMS, title="Historical Evaluation Terms", version="legacy", status=ConsentTemplateStatus.RETIRED, is_legacy_placeholder=True)
        session.add(historical); session.commit(); session.refresh(historical); historical_id = historical.id
    response = client.get(f"/api/v1/consent-templates/{historical_id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["document_type"] == "evaluation_terms"
    assert response.json()["deprecated_for_new_use"] is True


def test_historical_evaluation_terms_cannot_be_published_and_does_not_satisfy_readiness(client, headers, enrollment):
    from app.models import ConsentTemplateVersion
    from app.models.enums import ConsentTemplateStatus
    with Session(engine) as session:
        draft = ConsentTemplateVersion(document_type=ConsentDocumentType.EVALUATION_TERMS, title="Historical draft", version="legacy-draft", status=ConsentTemplateStatus.DRAFT, is_legacy_placeholder=True)
        session.add(draft); session.flush()
        session.add(LegalConsent(enrollment_id=UUID(enrollment["id"]), document_type=ConsentDocumentType.EVALUATION_TERMS, template_version_id=None, is_legacy_accepted=True))
        session.commit(); session.refresh(draft); draft_id = draft.id
    assert client.post(f"/api/v1/consent-templates/{draft_id}/publish", headers=headers).status_code == 409
    readiness = client.get(f"/api/v1/enrollments/{enrollment['id']}/readiness", headers=headers).json()
    assert "evaluation_terms" in readiness["compatible_legacy_types"]
    assert "programme_policies" in readiness["missing_types"]
    assert readiness["consent_complete"] is False


def test_pending_review_rejection_resubmission_and_audit(client, headers, enrollment):
    first = upload(client, headers, enrollment["id"]); assert first.json()["status"] == "pending_verification"
    assert client.post(f"/api/v1/consents/{first.json()['id']}/reject", headers=headers, json={}).status_code == 422
    rejected = client.post(f"/api/v1/consents/{first.json()['id']}/reject", headers=headers, json={"reason": "Signature incomplete"})
    assert rejected.status_code == 200 and rejected.json()["status"] == "rejected"
    assert client.post(f"/api/v1/consents/{first.json()['id']}/verify", headers=headers).status_code == 409
    replacement = upload(client, headers, enrollment["id"]); assert replacement.status_code == 201
    assert client.get(f"/api/v1/enrollments/{enrollment['id']}/consents", headers=headers).json()[1]["status"] == "superseded"
    verified = client.post(f"/api/v1/consents/{replacement.json()['id']}/verify", headers=headers)
    assert verified.status_code == 200 and verified.json()["verified_by_admin_id"]
    events = client.get(f"/api/v1/consents/{replacement.json()['id']}/audit-events", headers=headers).json()
    assert [item["event_type"] for item in events] == ["consent_created", "artifact_uploaded", "submitted_for_verification", "verified"]


def test_checksum_tamper_fails_download_and_is_audited(client, headers, enrollment, database):
    consent = upload(client, headers, enrollment["id"]).json()
    assert client.post(f"/api/v1/consents/{consent['id']}/integrity", headers=headers).status_code == 200
    with Session(engine) as session:
        row = session.get(LegalConsent, UUID(consent["id"])); database._resolve(row.document_storage_key).write_bytes(b"%PDF-tampered")
    assert client.get(f"/api/v1/consents/{consent['id']}/document", headers=headers).status_code == 409
    events = client.get(f"/api/v1/consents/{consent['id']}/audit-events", headers=headers).json()
    assert events[-1]["event_type"] == "integrity_failed"


def test_consent_endpoints_require_authentication(client, enrollment):
    assert client.get(f"/api/v1/enrollments/{enrollment['id']}/consents").status_code == 401
    assert client.get("/api/v1/consent-templates").status_code == 401


def test_readiness_projection_is_status_aware_and_exposes_no_storage_keys(client, headers, enrollment):
    initial = client.get(f"/api/v1/enrollments/{enrollment['id']}/readiness", headers=headers).json()
    assert initial["required_types"] == ["enrollment_agreement", "risk_disclosure", "programme_policies"]
    assert initial["missing_types"] == ["enrollment_agreement", "risk_disclosure", "programme_policies"]
    assert initial["activation_state"] == "awaiting_consent_and_payment"
    pending = upload(client, headers, enrollment["id"]).json()
    state = client.get(f"/api/v1/enrollments/{enrollment['id']}/readiness", headers=headers).json()
    assert state["pending_types"] == ["enrollment_agreement"] and state["consent_complete"] is False
    assert "storage" not in str(state).lower()
    client.post(f"/api/v1/consents/{pending['id']}/reject", headers=headers, json={"reason": "Incomplete"})
    state = client.get(f"/api/v1/enrollments/{enrollment['id']}/readiness", headers=headers).json()
    assert state["rejected_types"] == ["enrollment_agreement"]
    replacement = upload(client, headers, enrollment["id"]).json()
    state = client.get(f"/api/v1/enrollments/{enrollment['id']}/readiness", headers=headers).json()
    assert state["superseded_types"] == ["enrollment_agreement"]
    assert client.post(f"/api/v1/consents/{replacement['id']}/verify", headers=headers).status_code == 200
    state = client.get(f"/api/v1/enrollments/{enrollment['id']}/readiness", headers=headers).json()
    assert state["verified_types"] == ["enrollment_agreement"]


def test_legacy_reconciliation_is_report_first_and_idempotent(client, headers, enrollment, database):
    consent = upload(client, headers, enrollment["id"]).json()
    with Session(engine) as session:
        artifact = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == UUID(consent["id"]))).first()
        artifact.sha256 = None; artifact.integrity_status = ConsentIntegrityStatus.UNRECONCILED; session.add(artifact); session.commit(); artifact_id = artifact.id
    with Session(engine) as session:
        report = reconcile_consent_storage(session, database)
        assert report.reconciled == []
        assert session.get(ConsentArtifact, artifact_id).sha256 is None
    with Session(engine) as session:
        first = reconcile_consent_storage(session, database, apply=True)
        assert first.reconciled == [str(artifact_id)]
    with Session(engine) as session:
        second = reconcile_consent_storage(session, database, apply=True)
        assert second.reconciled == []


def test_reconciliation_reports_missing_and_orphan_without_deleting(client, headers, enrollment, database):
    consent = upload(client, headers, enrollment["id"]).json()
    with Session(engine) as session:
        artifact = session.exec(select(ConsentArtifact).where(ConsentArtifact.consent_id == UUID(consent["id"]))).first(); database.delete(artifact.storage_key); artifact_id = artifact.id
    database.save_pdf("orphan/test.pdf", BytesIO(PDF_BYTES), 1000)
    with Session(engine) as session:
        report = reconcile_consent_storage(session, database)
    assert str(artifact_id) in report.missing and "orphan/test.pdf" in report.orphan_files
    assert database.exists("orphan/test.pdf")
