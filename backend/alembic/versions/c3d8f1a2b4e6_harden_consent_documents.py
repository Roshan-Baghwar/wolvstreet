"""harden consent document workflow

Revision ID: c3d8f1a2b4e6
Revises: f2a7c9d4e681
Create Date: 2026-09-09
"""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c3d8f1a2b4e6"
down_revision: Union[str, None] = "f2a7c9d4e681"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ENUMS = {
    "consenttemplatestatus": ("DRAFT", "PUBLISHED", "RETIRED"),
    "consentstatus": ("PENDING_VERIFICATION", "VERIFIED", "REJECTED", "SUPERSEDED"),
    "consentcapturemethod": ("SIGNED_PDF_UPLOAD", "LEGACY"),
    "consentintegritystatus": ("VERIFIED", "UNRECONCILED", "MISSING", "MISMATCH"),
    "consentauditeventtype": ("CONSENT_CREATED", "ARTIFACT_UPLOADED", "SUBMITTED_FOR_VERIFICATION", "VERIFIED", "REJECTED", "SUPERSEDED", "DOWNLOADED", "INTEGRITY_VERIFIED", "INTEGRITY_FAILED", "LEGACY_BACKFILLED", "LEGACY_RECONCILED"),
}
LEGACY_TEMPLATE_IDS = {
    "ENROLLMENT_AGREEMENT": uuid.UUID("acb4ab1b-baba-5ee3-bcaf-a711f0b311d0"),
    "RISK_DISCLOSURE": uuid.UUID("085f61fc-b05f-54be-bb7c-995a8baa39d2"),
    "EVALUATION_TERMS": uuid.UUID("a37c773f-acf1-553d-9261-21e631722e44"),
}


def _enum(name, bind):
    values = ENUMS[name]
    if bind.dialect.name == "postgresql":
        postgresql.ENUM(*values, name=name).create(bind, checkfirst=True)
        return postgresql.ENUM(*values, name=name, create_type=False)
    return sa.Enum(*values, name=name, native_enum=False)


def upgrade() -> None:
    bind = op.get_bind()
    types = {name: _enum(name, bind) for name in ENUMS}
    document_type = (postgresql.ENUM("ENROLLMENT_AGREEMENT", "RISK_DISCLOSURE", "EVALUATION_TERMS", name="consentdocumenttype", create_type=False) if bind.dialect.name == "postgresql" else sa.Enum("ENROLLMENT_AGREEMENT", "RISK_DISCLOSURE", "EVALUATION_TERMS", name="consentdocumenttype", native_enum=False))
    op.create_table("consenttemplateversion",
        sa.Column("id", sa.Uuid(), nullable=False), sa.Column("document_type", document_type, nullable=False),
        sa.Column("title", sa.String(), nullable=False), sa.Column("version", sa.String(), nullable=False), sa.Column("status", types["consenttemplatestatus"], nullable=False), sa.Column("effective_date", sa.DateTime(), nullable=True),
        sa.Column("storage_key", sa.String(), nullable=True), sa.Column("original_name", sa.String(), nullable=True), sa.Column("content_type", sa.String(), nullable=True), sa.Column("size_bytes", sa.Integer(), nullable=True), sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("created_by_admin_id", sa.Uuid(), nullable=True), sa.Column("created_at", sa.DateTime(), nullable=False), sa.Column("published_by_admin_id", sa.Uuid(), nullable=True), sa.Column("published_at", sa.DateTime(), nullable=True), sa.Column("retired_by_admin_id", sa.Uuid(), nullable=True), sa.Column("retired_at", sa.DateTime(), nullable=True), sa.Column("is_legacy_placeholder", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["adminuser.id"], name="fk_consenttemplateversion_created_by_admin"), sa.ForeignKeyConstraint(["published_by_admin_id"], ["adminuser.id"], name="fk_consenttemplateversion_published_by_admin"), sa.ForeignKeyConstraint(["retired_by_admin_id"], ["adminuser.id"], name="fk_consenttemplateversion_retired_by_admin"), sa.PrimaryKeyConstraint("id", name="pk_consenttemplateversion"), sa.UniqueConstraint("document_type", "version", name="uq_consenttemplateversion_type_version"), sa.UniqueConstraint("storage_key", name="uq_consenttemplateversion_storage_key"))
    op.create_index("ix_consenttemplateversion_document_type", "consenttemplateversion", ["document_type"])
    op.create_index("ix_consenttemplateversion_status", "consenttemplateversion", ["status"])
    op.create_index("uq_consenttemplateversion_current_published", "consenttemplateversion", ["document_type"], unique=True, postgresql_where=sa.text("status = 'PUBLISHED'"), sqlite_where=sa.text("status = 'PUBLISHED'"))

    op.add_column("legalconsent", sa.Column("template_version_id", sa.Uuid(), nullable=True)); op.add_column("legalconsent", sa.Column("status", types["consentstatus"], nullable=True)); op.add_column("legalconsent", sa.Column("capture_method", types["consentcapturemethod"], nullable=True)); op.add_column("legalconsent", sa.Column("submitted_by_admin_id", sa.Uuid(), nullable=True)); op.add_column("legalconsent", sa.Column("verified_by_admin_id", sa.Uuid(), nullable=True)); op.add_column("legalconsent", sa.Column("verified_at", sa.DateTime(), nullable=True)); op.add_column("legalconsent", sa.Column("rejection_reason", sa.String(), nullable=True)); op.add_column("legalconsent", sa.Column("updated_at", sa.DateTime(), nullable=True)); op.add_column("legalconsent", sa.Column("is_legacy_accepted", sa.Boolean(), nullable=True))
    op.create_foreign_key("fk_legalconsent_template_version", "legalconsent", "consenttemplateversion", ["template_version_id"], ["id"]); op.create_foreign_key("fk_legalconsent_submitted_by_admin", "legalconsent", "adminuser", ["submitted_by_admin_id"], ["id"]); op.create_foreign_key("fk_legalconsent_verified_by_admin", "legalconsent", "adminuser", ["verified_by_admin_id"], ["id"])
    op.drop_constraint("uq_legalconsent_enrollment_document_type", "legalconsent", type_="unique")

    now = sa.func.now()
    table = sa.table("consenttemplateversion", sa.column("id", sa.Uuid()), sa.column("document_type"), sa.column("title"), sa.column("version"), sa.column("status"), sa.column("created_at"), sa.column("is_legacy_placeholder"))
    for document_type, template_id in LEGACY_TEMPLATE_IDS.items():
        bind.execute(sa.insert(table).values(id=template_id, document_type=document_type, title=f"Legacy {document_type.replace('_', ' ').title()}", version="legacy-pre-versioning", status="RETIRED", created_at=now, is_legacy_placeholder=True))
        bind.execute(sa.text("UPDATE legalconsent SET template_version_id=:template_id, status='VERIFIED', capture_method='LEGACY', updated_at=signed_at, is_legacy_accepted=true WHERE document_type=:document_type"), {"template_id": template_id, "document_type": document_type})
    op.alter_column("legalconsent", "status", nullable=False); op.alter_column("legalconsent", "capture_method", nullable=False); op.alter_column("legalconsent", "updated_at", nullable=False); op.alter_column("legalconsent", "is_legacy_accepted", nullable=False)
    op.create_index("ix_legalconsent_template_version_id", "legalconsent", ["template_version_id"]); op.create_index("ix_legalconsent_status", "legalconsent", ["status"]); op.create_index("ix_legalconsent_enrollment_status", "legalconsent", ["enrollment_id", "status"]); op.create_index("uq_legalconsent_current_enrollment_type", "legalconsent", ["enrollment_id", "document_type"], unique=True, postgresql_where=sa.text("status <> 'SUPERSEDED'"), sqlite_where=sa.text("status <> 'SUPERSEDED'"))

    op.create_table("consentartifact", sa.Column("id", sa.Uuid(), nullable=False), sa.Column("consent_id", sa.Uuid(), nullable=False), sa.Column("storage_key", sa.String(), nullable=False), sa.Column("original_name", sa.String(), nullable=False), sa.Column("media_type", sa.String(), nullable=False), sa.Column("size_bytes", sa.Integer(), nullable=False), sa.Column("sha256", sa.String(length=64), nullable=True), sa.Column("integrity_status", types["consentintegritystatus"], nullable=False), sa.Column("uploaded_by_admin_id", sa.Uuid(), nullable=True), sa.Column("uploaded_at", sa.DateTime(), nullable=False), sa.Column("reconciled_at", sa.DateTime(), nullable=True), sa.CheckConstraint("size_bytes > 0", name="ck_consentartifact_size_positive"), sa.ForeignKeyConstraint(["consent_id"], ["legalconsent.id"], name="fk_consentartifact_consent"), sa.ForeignKeyConstraint(["uploaded_by_admin_id"], ["adminuser.id"], name="fk_consentartifact_uploaded_by_admin"), sa.PrimaryKeyConstraint("id", name="pk_consentartifact"), sa.UniqueConstraint("consent_id", name="uq_consentartifact_consent_id"), sa.UniqueConstraint("storage_key", name="uq_consentartifact_storage_key"))
    op.create_index("ix_consentartifact_consent_id", "consentartifact", ["consent_id"]); op.create_index("ix_consentartifact_integrity_status", "consentartifact", ["integrity_status"])
    op.create_table("consentauditevent", sa.Column("id", sa.Uuid(), nullable=False), sa.Column("consent_id", sa.Uuid(), nullable=False), sa.Column("event_type", types["consentauditeventtype"], nullable=False), sa.Column("actor_admin_id", sa.Uuid(), nullable=True), sa.Column("occurred_at", sa.DateTime(), nullable=False), sa.Column("previous_status", types["consentstatus"], nullable=True), sa.Column("new_status", types["consentstatus"], nullable=True), sa.Column("metadata_json", sa.String(), nullable=True), sa.Column("system_generated", sa.Boolean(), nullable=False), sa.ForeignKeyConstraint(["consent_id"], ["legalconsent.id"], name="fk_consentauditevent_consent"), sa.ForeignKeyConstraint(["actor_admin_id"], ["adminuser.id"], name="fk_consentauditevent_actor_admin"), sa.PrimaryKeyConstraint("id", name="pk_consentauditevent"))
    op.create_index("ix_consentauditevent_consent_id", "consentauditevent", ["consent_id"]); op.create_index("ix_consentauditevent_event_type", "consentauditevent", ["event_type"]); op.create_index("ix_consentauditevent_occurred_at", "consentauditevent", ["occurred_at"])
    # Legacy metadata is copied without reading files or claiming a checksum.
    rows = bind.execute(sa.text("SELECT id, document_storage_key, document_original_name, document_content_type, document_size_bytes, signed_at FROM legalconsent WHERE document_storage_key IS NOT NULL")).mappings()
    artifact_table = sa.table("consentartifact", sa.column("id", sa.Uuid()), sa.column("consent_id", sa.Uuid()), sa.column("storage_key"), sa.column("original_name"), sa.column("media_type"), sa.column("size_bytes"), sa.column("sha256"), sa.column("integrity_status"), sa.column("uploaded_at"))
    event_table = sa.table("consentauditevent", sa.column("id", sa.Uuid()), sa.column("consent_id", sa.Uuid()), sa.column("event_type"), sa.column("occurred_at"), sa.column("metadata_json"), sa.column("system_generated"))
    for row in rows:
        cid = uuid.UUID(str(row["id"])); aid = uuid.uuid5(uuid.NAMESPACE_URL, f"wolvstreet:legacy-consent-artifact:{cid}"); eid = uuid.uuid5(uuid.NAMESPACE_URL, f"wolvstreet:legacy-consent-event:{cid}")
        bind.execute(sa.insert(artifact_table).values(id=aid, consent_id=cid, storage_key=row["document_storage_key"], original_name=row["document_original_name"] or "signed-consent.pdf", media_type=row["document_content_type"] or "application/pdf", size_bytes=max(row["document_size_bytes"] or 1, 1), sha256=None, integrity_status="UNRECONCILED", uploaded_at=row["signed_at"]))
        bind.execute(sa.insert(event_table).values(id=eid, consent_id=cid, event_type="LEGACY_BACKFILLED", occurred_at=row["signed_at"], metadata_json='{"integrity":"unreconciled"}', system_generated=True))
    if bind.dialect.name == "postgresql":
        op.execute("""CREATE FUNCTION protect_consent_template() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF TG_OP='DELETE' AND OLD.status IN ('PUBLISHED','RETIRED') THEN RAISE EXCEPTION 'published template history is immutable'; END IF; IF TG_OP='DELETE' THEN RETURN OLD; END IF;
          IF OLD.status IN ('PUBLISHED','RETIRED') AND (NEW.document_type,NEW.title,NEW.version,NEW.effective_date,NEW.storage_key,NEW.original_name,NEW.content_type,NEW.size_bytes,NEW.sha256,NEW.created_by_admin_id,NEW.created_at,NEW.is_legacy_placeholder)
             IS DISTINCT FROM (OLD.document_type,OLD.title,OLD.version,OLD.effective_date,OLD.storage_key,OLD.original_name,OLD.content_type,OLD.size_bytes,OLD.sha256,OLD.created_by_admin_id,OLD.created_at,OLD.is_legacy_placeholder) THEN RAISE EXCEPTION 'published template content and identity are immutable'; END IF;
          IF OLD.status='RETIRED' AND NEW IS DISTINCT FROM OLD THEN RAISE EXCEPTION 'retired template is immutable'; END IF; RETURN NEW; END $$""")
        op.execute("CREATE TRIGGER trg_protect_consent_template BEFORE UPDATE OR DELETE ON consenttemplateversion FOR EACH ROW EXECUTE FUNCTION protect_consent_template()")
        op.execute("""CREATE FUNCTION protect_consent_artifact() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF TG_OP='DELETE' THEN RAISE EXCEPTION 'consent artifacts are immutable'; END IF;
          IF NOT (OLD.integrity_status='UNRECONCILED' AND OLD.sha256 IS NULL AND NEW.sha256 IS NOT NULL AND NEW.integrity_status='VERIFIED' AND NEW.reconciled_at IS NOT NULL AND (NEW.id,NEW.consent_id,NEW.storage_key,NEW.original_name,NEW.media_type,NEW.size_bytes,NEW.uploaded_by_admin_id,NEW.uploaded_at) IS NOT DISTINCT FROM (OLD.id,OLD.consent_id,OLD.storage_key,OLD.original_name,OLD.media_type,OLD.size_bytes,OLD.uploaded_by_admin_id,OLD.uploaded_at)) THEN RAISE EXCEPTION 'consent artifact metadata is immutable'; END IF; RETURN NEW; END $$""")
        op.execute("CREATE TRIGGER trg_protect_consent_artifact BEFORE UPDATE OR DELETE ON consentartifact FOR EACH ROW EXECUTE FUNCTION protect_consent_artifact()")
        op.execute("CREATE FUNCTION protect_consent_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'consent audit events are append-only'; END $$")
        op.execute("CREATE TRIGGER trg_protect_consent_audit BEFORE UPDATE OR DELETE ON consentauditevent FOR EACH ROW EXECUTE FUNCTION protect_consent_audit()")


def downgrade() -> None:
    bind = op.get_bind()
    duplicate = bind.execute(sa.text("SELECT 1 FROM legalconsent GROUP BY enrollment_id, document_type HAVING count(*) > 1 LIMIT 1")).first()
    if duplicate: raise RuntimeError("Cannot safely downgrade while consent history contains multiple submissions per enrollment/type.")
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_protect_consent_audit ON consentauditevent"); op.execute("DROP FUNCTION IF EXISTS protect_consent_audit()")
        op.execute("DROP TRIGGER IF EXISTS trg_protect_consent_artifact ON consentartifact"); op.execute("DROP FUNCTION IF EXISTS protect_consent_artifact()")
        op.execute("DROP TRIGGER IF EXISTS trg_protect_consent_template ON consenttemplateversion"); op.execute("DROP FUNCTION IF EXISTS protect_consent_template()")
    op.drop_table("consentauditevent"); op.drop_table("consentartifact")
    op.drop_index("uq_legalconsent_current_enrollment_type", table_name="legalconsent"); op.drop_index("ix_legalconsent_enrollment_status", table_name="legalconsent"); op.drop_index("ix_legalconsent_status", table_name="legalconsent"); op.drop_index("ix_legalconsent_template_version_id", table_name="legalconsent")
    op.create_unique_constraint("uq_legalconsent_enrollment_document_type", "legalconsent", ["enrollment_id", "document_type"])
    for name in ("fk_legalconsent_verified_by_admin", "fk_legalconsent_submitted_by_admin", "fk_legalconsent_template_version"): op.drop_constraint(name, "legalconsent", type_="foreignkey")
    for column in ("is_legacy_accepted", "updated_at", "rejection_reason", "verified_at", "verified_by_admin_id", "submitted_by_admin_id", "capture_method", "status", "template_version_id"): op.drop_column("legalconsent", column)
    op.drop_table("consenttemplateversion")
    if bind.dialect.name == "postgresql":
        for name in reversed(tuple(ENUMS)): postgresql.ENUM(name=name).drop(bind, checkfirst=True)
