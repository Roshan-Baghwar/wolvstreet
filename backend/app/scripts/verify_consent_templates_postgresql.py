"""Verify Batch 7B against a disposable, already-migrated PostgreSQL database.

Run only with a database created for this verification. The script creates
synthetic metadata and PDFs and intentionally leaves cleanup to disposal of the
database and CONSENT_STORAGE_ROOT supplied by the operator.
"""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from io import BytesIO
from threading import Barrier

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.deps import engine
from app.core.security import create_access_token, hash_password
from app.main import app
from app.models import (
    UserAccount, BillingOrder, ConsentTemplateVersion, Enrollment, EvaluationCycle,
    EvaluationRetryPayment, LegalConsent, Payment, Product, Reward, Student,
    Subscription,
)
from app.models.enums import (
    BillingCycle, ConsentDocumentType, ConsentStatus, ConsentTemplateStatus,
    EnrollmentStatus, ProductType,
)
from app.services.enrollment_activation import enrollment_readiness
from app.services.consent_storage import get_consent_document_storage


PDF = b"%PDF-1.7\nSynthetic Batch 7B verification template\n%%EOF"
CURRENT_TYPES = (
    ConsentDocumentType.ENROLLMENT_AGREEMENT,
    ConsentDocumentType.RISK_DISCLOSURE,
    ConsentDocumentType.PROGRAMME_POLICIES,
    ConsentDocumentType.LAB_MEMBERSHIP_AGREEMENT,
    ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT,
)


def _draft(client, headers, document_type, version):
    response = client.post(
        "/api/v1/consent-templates", headers=headers,
        data={"document_type": document_type.value, "title": f"Synthetic {document_type.value}", "version": version},
        files={"document": (f"synthetic-{document_type.value}.pdf", PDF, "application/pdf")},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _count(session, model):
    return len(session.exec(select(model)).all())


def main():
    with Session(engine) as session:
        admin = UserAccount(email="synthetic-consent-admin@example.com", hashed_password=hash_password("synthetic-only"), full_name="Synthetic Consent Admin")
        student = Student(full_name="Synthetic Consent Student", email="synthetic-consent-student@example.com", phone="0000000000")
        academy = Product(name="Synthetic Academy", type=ProductType.ACADEMY, price=Decimal("1"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3)
        lab = Product(name="Synthetic Lab", type=ProductType.LAB, price=Decimal("4999"), billing_cycle=BillingCycle.MONTHLY)
        session.add_all([admin, student, academy, lab]); session.commit()
        academy_enrollment = Enrollment(student_id=student.id, product_id=academy.id, fee_amount=academy.price, status=EnrollmentStatus.PENDING)
        lab_enrollment = Enrollment(student_id=student.id, product_id=lab.id, fee_amount=lab.price, status=EnrollmentStatus.PENDING)
        session.add_all([academy_enrollment, lab_enrollment]); session.commit()
        admin_id, academy_id, lab_id = admin.id, academy_enrollment.id, lab_enrollment.id
        storage = get_consent_document_storage()
        historical_key = "templates/evaluation_terms/synthetic-history/template.pdf"
        stored = storage.save_pdf(historical_key, BytesIO(PDF), 10 * 1024 * 1024)
        historical_template = ConsentTemplateVersion(
            document_type=ConsentDocumentType.EVALUATION_TERMS,
            title="Synthetic Historical Evaluation Terms", version="historical-verification",
            status=ConsentTemplateStatus.RETIRED, storage_key=historical_key,
            original_name="synthetic-historical-evaluation-terms.pdf", content_type="application/pdf",
            size_bytes=stored.size_bytes, sha256=stored.sha256, is_legacy_placeholder=True,
            created_by_admin_id=admin.id,
        )
        session.add(historical_template); session.commit(); historical_template_id = historical_template.id

    headers = {"Authorization": f"Bearer {create_access_token(str(admin_id))}"}
    with TestClient(app) as client:
        drafts = {kind: _draft(client, headers, kind, "verification-1") for kind in CURRENT_TYPES}
        draft_download = client.get(f"/api/v1/consent-templates/{drafts[ConsentDocumentType.ENROLLMENT_AGREEMENT]['id']}/document", headers=headers)
        assert draft_download.status_code == 200 and draft_download.content == PDF
        assert draft_download.headers["content-disposition"].startswith("attachment;")
        assert client.get(f"/api/v1/consent-templates/{drafts[ConsentDocumentType.ENROLLMENT_AGREEMENT]['id']}/document").status_code == 401
        historical_download = client.get(f"/api/v1/consent-templates/{historical_template_id}/document", headers=headers)
        assert historical_download.status_code == 200 and historical_download.content == PDF

        historical = client.post(
            "/api/v1/consent-templates", headers=headers,
            data={"document_type": "evaluation_terms", "title": "Forbidden synthetic history", "version": "never"},
            files={"document": ("forbidden.pdf", PDF, "application/pdf")},
        )
        assert historical.status_code == 409
        assert historical.json()["detail"]["reason_code"] == "historical_template_type"

        for kind in CURRENT_TYPES[:-1]:
            published = client.post(f"/api/v1/consent-templates/{drafts[kind]['id']}/publish", headers=headers)
            assert published.status_code == 200, published.text

        second_lab_risk = _draft(client, headers, ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT, "verification-2")
        barrier = Barrier(2)

        def publish(template_id):
            barrier.wait(timeout=10)
            with TestClient(app) as concurrent_client:
                response = concurrent_client.post(f"/api/v1/consent-templates/{template_id}/publish?expected_published_id=none", headers=headers)
                return response.status_code, response.json()

        with ThreadPoolExecutor(max_workers=2) as executor:
            concurrent_results = list(executor.map(publish, [drafts[ConsentDocumentType.LAB_RISK_ACKNOWLEDGEMENT]["id"], second_lab_risk["id"]]))
        assert sorted(status for status, _ in concurrent_results) == [200, 409], concurrent_results
        conflict = next(body for status, body in concurrent_results if status == 409)
        assert conflict["detail"]["reason_code"] == "template_publication_conflict"

        all_templates = client.get("/api/v1/consent-templates?limit=200", headers=headers).json()
        for kind in CURRENT_TYPES:
            assert len([row for row in all_templates if row["document_type"] == kind.value and row["status"] == "published"]) == 1

        with Session(engine) as session:
            published_by_type = {
                kind: session.exec(select(ConsentTemplateVersion).where(ConsentTemplateVersion.document_type == kind, ConsentTemplateVersion.status == ConsentTemplateStatus.PUBLISHED)).one()
                for kind in CURRENT_TYPES
            }
            for kind in CURRENT_TYPES[:3]:
                session.add(LegalConsent(enrollment_id=academy_id, document_type=kind, template_version_id=published_by_type[kind].id, status=ConsentStatus.VERIFIED))
            for kind in CURRENT_TYPES[3:]:
                session.add(LegalConsent(enrollment_id=lab_id, document_type=kind, template_version_id=published_by_type[kind].id, status=ConsentStatus.VERIFIED))
            session.commit()
            assert enrollment_readiness(session, academy_id).consent_complete is True
            assert enrollment_readiness(session, lab_id).consent_complete is True
            original_risk = published_by_type[ConsentDocumentType.RISK_DISCLOSURE]
            original_risk_id = original_risk.id

        replacement = _draft(client, headers, ConsentDocumentType.RISK_DISCLOSURE, "verification-2")
        assert client.post(f"/api/v1/consent-templates/{replacement['id']}/publish", headers=headers).status_code == 200
        with Session(engine) as session:
            assert session.get(ConsentTemplateVersion, original_risk_id).status == ConsentTemplateStatus.RETIRED
            historical_consent = session.exec(select(LegalConsent).where(LegalConsent.enrollment_id == academy_id, LegalConsent.document_type == ConsentDocumentType.RISK_DISCLOSURE)).one()
            assert historical_consent.template_version_id == original_risk_id
            assert historical_consent.status == ConsentStatus.VERIFIED
            assert enrollment_readiness(session, academy_id).consent_complete is True

        programme = next(row for row in all_templates if row["document_type"] == "programme_policies" and row["status"] == "published")
        assert client.post(f"/api/v1/consent-templates/{programme['id']}/retire", headers=headers).status_code == 200
        repeated = client.post(f"/api/v1/consent-templates/{programme['id']}/retire", headers=headers)
        assert repeated.status_code == 409 and repeated.json()["detail"]["reason_code"] == "template_not_published"

        tampered = _draft(client, headers, ConsentDocumentType.PROGRAMME_POLICIES, "tampered")
        with Session(engine) as session:
            row = session.get(ConsentTemplateVersion, tampered["id"])
            get_consent_document_storage()._resolve(row.storage_key).write_bytes(PDF + b"tampered")
        integrity = client.get(f"/api/v1/consent-templates/{tampered['id']}/document", headers=headers)
        assert integrity.status_code == 409 and integrity.json()["detail"]["reason_code"] == "template_integrity_failed"

    with Session(engine) as session:
        assert all(_count(session, model) == 0 for model in (BillingOrder, Payment, Subscription, EvaluationCycle, EvaluationRetryPayment, Reward))
        assert _count(session, ConsentTemplateVersion) >= 8
        assert _count(session, LegalConsent) == 5
    print("PostgreSQL consent-template administration verified: current catalogue, draft/download, publication concurrency, replacement, retirement, integrity, Academy/Lab readiness, historical linkage, and zero finance or retired-domain mutation.")


if __name__ == "__main__":
    main()
