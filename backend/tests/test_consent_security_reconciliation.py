from io import BytesIO

from pypdf import PdfWriter
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine, select

from app.models import ConsentArtifactSecurityEvent, ConsentTemplateVersion
from app.models.enums import ConsentArtifactSecurityStatus, ConsentDocumentType
from app.services.consent_security_reconciliation import reconcile_consent_artifact_security
from app.services.consent_storage import LocalConsentDocumentStorage
from app.services.document_security import process_quarantined_document
from app.services.malware_scanner import DeterministicMalwareScanner


def clean_pdf() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(output)
    return output.getvalue()


def setup(tmp_path, content=None):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    trusted = LocalConsentDocumentStorage(tmp_path / "trusted")
    quarantine = LocalConsentDocumentStorage(tmp_path / "quarantine")
    content = content or clean_pdf()
    stored = trusted.save_upload("legacy/template.pdf", BytesIO(content), 10 * 1024 * 1024)
    with Session(engine) as session:
        row = ConsentTemplateVersion(
            document_type=ConsentDocumentType.RISK_DISCLOSURE, title="Legacy", version="1",
            storage_key="legacy/template.pdf", original_name="legacy.pdf", content_type="application/pdf",
            size_bytes=stored.size_bytes, sha256=stored.sha256,
            security_status=ConsentArtifactSecurityStatus.LEGACY_UNSCANNED,
        )
        session.add(row); session.commit(); row_id = row.id
    return engine, trusted, quarantine, row_id


def test_reconciliation_is_report_first_apply_and_idempotent(tmp_path):
    engine, trusted, quarantine, row_id = setup(tmp_path)
    with Session(engine) as session:
        dry = reconcile_consent_artifact_security(session, trusted, quarantine, DeterministicMalwareScanner(), apply=False)
        assert dry["mode"] == "dry_run" and dry["processed"] == 1
        assert session.get(ConsentTemplateVersion, row_id).security_status == ConsentArtifactSecurityStatus.LEGACY_UNSCANNED
    with Session(engine) as session:
        applied = reconcile_consent_artifact_security(session, trusted, quarantine, DeterministicMalwareScanner(), apply=True)
        assert applied["counts_by_reason"] == {"security_checks_passed": 1}
        assert session.get(ConsentTemplateVersion, row_id).security_status == ConsentArtifactSecurityStatus.CLEAN
        assert len(list(session.exec(select(ConsentArtifactSecurityEvent)))) == 1
        again = reconcile_consent_artifact_security(session, trusted, quarantine, DeterministicMalwareScanner(), apply=True)
        assert again["processed"] == 0


def test_rejected_legacy_bytes_move_to_private_quarantine(tmp_path):
    engine, trusted, quarantine, row_id = setup(tmp_path, b"not-a-pdf")
    with Session(engine) as session:
        report = reconcile_consent_artifact_security(session, trusted, quarantine, DeterministicMalwareScanner(), apply=True)
        row = session.get(ConsentTemplateVersion, row_id)
        assert report["counts_by_reason"] == {"pdf_malformed": 1}
        assert row.security_status == ConsentArtifactSecurityStatus.REJECTED
        assert row.storage_key is None and row.quarantine_key
        assert not trusted.exists("legacy/template.pdf")
        assert quarantine.exists(row.quarantine_key)


def test_checksum_mismatch_never_becomes_clean(tmp_path):
    engine, trusted, quarantine, row_id = setup(tmp_path)
    trusted._resolve("legacy/template.pdf").write_bytes(b"changed")
    with Session(engine) as session:
        report = reconcile_consent_artifact_security(session, trusted, quarantine, DeterministicMalwareScanner(), apply=True)
        row = session.get(ConsentTemplateVersion, row_id)
        assert report["counts_by_reason"] == {"artifact_checksum_mismatch": 1}
        assert row.security_status == ConsentArtifactSecurityStatus.CHECKSUM_MISMATCH
        assert row.security_status != ConsentArtifactSecurityStatus.CLEAN


def test_promotion_failure_leaves_document_quarantined_and_blocked(tmp_path):
    class FailingPromotionStorage(LocalConsentDocumentStorage):
        def promote_from(self, *args, **kwargs):
            raise OSError("synthetic promotion failure")

    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    quarantine = LocalConsentDocumentStorage(tmp_path / "quarantine")
    trusted = FailingPromotionStorage(tmp_path / "trusted")
    stored = quarantine.save_upload("pending/document.pdf", BytesIO(clean_pdf()), 10 * 1024 * 1024)
    with Session(engine) as session:
        row = ConsentTemplateVersion(
            document_type=ConsentDocumentType.PROGRAMME_POLICIES, title="Pending", version="1",
            quarantine_key="pending/document.pdf", original_name="document.pdf",
            content_type="application/pdf", size_bytes=stored.size_bytes, sha256=stored.sha256,
            security_status=ConsentArtifactSecurityStatus.QUARANTINED,
        )
        session.add(row); session.commit(); row_id = row.id
        result = process_quarantined_document(
            session, ConsentTemplateVersion, row_id,
            scanner=DeterministicMalwareScanner(), quarantine=quarantine,
            trusted=trusted, destination_key="trusted/document.pdf",
        )
        assert result.security_status == ConsentArtifactSecurityStatus.SCAN_ERROR
        assert result.security_reason_code == "artifact_promotion_failed"
        assert result.security_reason == "The cleared document could not be promoted to trusted storage."
        assert result.quarantine_key == "pending/document.pdf" and result.storage_key is None
        assert quarantine.exists("pending/document.pdf") and not trusted.exists("trusted/document.pdf")


def test_database_failure_after_scan_removes_promoted_copy(tmp_path, monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    SQLModel.metadata.create_all(engine)
    quarantine = LocalConsentDocumentStorage(tmp_path / "quarantine")
    trusted = LocalConsentDocumentStorage(tmp_path / "trusted")
    stored = quarantine.save_upload("pending/document.pdf", BytesIO(clean_pdf()), 10 * 1024 * 1024)
    with Session(engine) as session:
        row = ConsentTemplateVersion(
            document_type=ConsentDocumentType.PROGRAMME_POLICIES, title="Pending", version="1",
            quarantine_key="pending/document.pdf", original_name="document.pdf",
            content_type="application/pdf", size_bytes=stored.size_bytes, sha256=stored.sha256,
            security_status=ConsentArtifactSecurityStatus.QUARANTINED,
        )
        session.add(row); session.commit(); row_id = row.id

        def fail_commit():
            raise RuntimeError("synthetic database failure")

        monkeypatch.setattr(session, "commit", fail_commit)
        try:
            process_quarantined_document(
                session, ConsentTemplateVersion, row_id,
                scanner=DeterministicMalwareScanner(), quarantine=quarantine,
                trusted=trusted, destination_key="trusted/document.pdf",
            )
        except RuntimeError as exc:
            assert str(exc) == "synthetic database failure"
        else:
            raise AssertionError("Synthetic database failure was not propagated.")
        assert quarantine.exists("pending/document.pdf")
        assert not trusted.exists("trusted/document.pdf")
