"""Opt-in Batch 7C concurrency verifier for an isolated batch7c* PostgreSQL database."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from pypdf import PdfWriter
from sqlalchemy import create_engine
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.engine import make_url
from sqlmodel import Session, SQLModel, select

from app.core.config import get_settings
from app.models import ConsentArtifact, ConsentArtifactSecurityEvent, ConsentTemplateVersion, Enrollment, LegalConsent, Product, Student
from app.models.enums import BillingCycle, ConsentArtifactSecurityStatus, ConsentDocumentType, ConsentSecurityEventType, ProductType
from app.services.consent_storage import LocalConsentDocumentStorage
from app.services.document_security import ArtifactSecurityError, process_quarantined_document, record_quarantined, require_clean_document
from app.services.malware_scanner import get_malware_scanner


def _pdf() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(output)
    return output.getvalue()


def main() -> None:
    settings = get_settings()
    url = make_url(settings.DATABASE_URL)
    if url.get_backend_name() != "postgresql" or not (url.database or "").startswith("batch7c"):
        raise RuntimeError("Refusing verification: use an isolated PostgreSQL database named batch7c*.")
    if settings.CONSENT_MALWARE_SCANNER_MODE != "clamav":
        raise RuntimeError("This production-path verifier requires CONSENT_MALWARE_SCANNER_MODE=clamav.")
    engine = create_engine(url, pool_size=4, max_overflow=2, pool_pre_ping=True)
    with engine.connect() as connection:
        differences = compare_metadata(MigrationContext.configure(connection), SQLModel.metadata)
        if differences:
            raise AssertionError(f"Schema/model drift: {differences}")
    with TemporaryDirectory(prefix="wolvstreet-batch7c-") as directory:
        trusted = LocalConsentDocumentStorage(Path(directory) / "trusted")
        quarantine = LocalConsentDocumentStorage(Path(directory) / "quarantine")
        value = _pdf()
        quarantine_key = f"verify/{uuid4()}.pdf"
        destination_key = f"verify-clean/{uuid4()}.pdf"
        stored = quarantine.save_upload(quarantine_key, BytesIO(value), settings.MAX_CONSENT_UPLOAD_BYTES)
        with Session(engine) as session:
            row = ConsentTemplateVersion(
                document_type=ConsentDocumentType.EVALUATION_TERMS,
                title="Synthetic Batch 7C concurrency verifier", version=uuid4().hex,
                quarantine_key=quarantine_key, original_name="synthetic.pdf",
                content_type="application/pdf", size_bytes=stored.size_bytes, sha256=stored.sha256,
                security_status=ConsentArtifactSecurityStatus.QUARANTINED,
            )
            session.add(row)
            session.flush()
            record_quarantined(session, row)
            session.commit()
            target_id = row.id

        def clear_once(_index):
            with Session(engine) as session:
                return process_quarantined_document(
                    session, ConsentTemplateVersion, target_id,
                    scanner=get_malware_scanner(), quarantine=quarantine,
                    trusted=trusted, destination_key=destination_key,
                ).security_status

        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses = list(pool.map(clear_once, range(2)))
        assert statuses == [ConsentArtifactSecurityStatus.CLEAN] * 2
        with Session(engine) as session:
            row = session.get(ConsentTemplateVersion, target_id)
            assert row.security_status == ConsentArtifactSecurityStatus.CLEAN
            promoted = list(session.exec(select(ConsentArtifactSecurityEvent).where(
                ConsentArtifactSecurityEvent.template_version_id == target_id,
                ConsentArtifactSecurityEvent.event_type == ConsentSecurityEventType.PROMOTED,
            )))
            assert len(promoted) == 1
            assert trusted.exists(destination_key) and not quarantine.exists(quarantine_key)
            trusted._resolve(destination_key).write_bytes(value + b"integrity-change")
            try:
                require_clean_document(session, row, trusted)
            except ArtifactSecurityError as exc:
                assert exc.reason_code == "artifact_checksum_mismatch"
            else:
                raise AssertionError("Checksum mismatch was not blocked.")
            session.refresh(row)
            assert row.security_status == ConsentArtifactSecurityStatus.CHECKSUM_MISMATCH

        artifact_quarantine_key = f"verify-artifact/{uuid4()}.pdf"
        artifact_destination_key = f"verify-artifact-clean/{uuid4()}.pdf"
        artifact_stored = quarantine.save_upload(
            artifact_quarantine_key, BytesIO(value), settings.MAX_CONSENT_UPLOAD_BYTES,
        )
        with Session(engine) as session:
            student = Student(full_name="Synthetic security verifier", email=f"{uuid4()}@example.com", phone="synthetic")
            product = Product(
                name="Synthetic Academy security verifier", type=ProductType.ACADEMY,
                price=Decimal("1.00"), billing_cycle=BillingCycle.ONE_TIME, duration_months=3,
            )
            session.add(student); session.add(product); session.flush()
            enrollment = Enrollment(student_id=student.id, product_id=product.id, fee_amount=product.price)
            session.add(enrollment); session.flush()
            consent = LegalConsent(
                enrollment_id=enrollment.id, document_type=ConsentDocumentType.EVALUATION_TERMS,
                template_version_id=target_id, document_original_name="synthetic.pdf",
                document_content_type="application/pdf", document_size_bytes=artifact_stored.size_bytes,
            )
            session.add(consent); session.flush()
            artifact = ConsentArtifact(
                consent_id=consent.id, quarantine_key=artifact_quarantine_key,
                original_name="synthetic.pdf", size_bytes=artifact_stored.size_bytes,
                sha256=artifact_stored.sha256,
                security_status=ConsentArtifactSecurityStatus.QUARANTINED,
            )
            session.add(artifact); session.flush(); record_quarantined(session, artifact); session.commit()
            artifact_id = artifact.id
        with Session(engine) as session:
            artifact = process_quarantined_document(
                session, ConsentArtifact, artifact_id, scanner=get_malware_scanner(),
                quarantine=quarantine, trusted=trusted, destination_key=artifact_destination_key,
            )
            assert artifact.security_status == ConsentArtifactSecurityStatus.CLEAN
            assert trusted.exists(artifact_destination_key) and not quarantine.exists(artifact_quarantine_key)
            artifact.sha256 = "0" * 64
            session.add(artifact)
            try:
                session.commit()
            except ProgrammingError:
                session.rollback()
            else:
                raise AssertionError("PostgreSQL allowed immutable signed-artifact checksum mutation.")
    engine.dispose()
    print("Batch 7C PostgreSQL/ClamAV concurrency and integrity verification passed.")


if __name__ == "__main__":
    main()
