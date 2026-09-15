"""add consent PDF quarantine and security lifecycle

Revision ID: 9c4e7a1b3d62
Revises: 7b2d4f6a8c03
Create Date: 2026-09-14
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "9c4e7a1b3d62"
down_revision = "7b2d4f6a8c03"
branch_labels = None
depends_on = None


SECURITY_STATUSES = (
    "QUARANTINED", "CLEAN", "REJECTED", "SCAN_ERROR",
    "LEGACY_UNSCANNED", "STRUCTURAL_ONLY", "CHECKSUM_MISMATCH",
)
ARTIFACT_KINDS = ("TEMPLATE", "SIGNED_CONSENT")
EVENT_TYPES = (
    "QUARANTINED", "CHECK_COMPLETED", "PROMOTED", "DOWNLOAD_ALLOWED",
    "DOWNLOAD_DENIED", "CHECKSUM_FAILED",
)


def _security_columns(batch, status_type) -> None:
    batch.add_column(sa.Column("quarantine_key", sa.String(), nullable=True))
    batch.add_column(sa.Column("security_status", status_type, server_default="LEGACY_UNSCANNED", nullable=False))
    batch.add_column(sa.Column("security_checked_at", sa.DateTime(), nullable=True))
    batch.add_column(sa.Column("validator_name", sa.String(length=80), nullable=True))
    batch.add_column(sa.Column("validator_version", sa.String(length=40), nullable=True))
    batch.add_column(sa.Column("scanner_name", sa.String(length=80), nullable=True))
    batch.add_column(sa.Column("scanner_version", sa.String(length=80), nullable=True))
    batch.add_column(sa.Column("scanner_signature_version", sa.String(length=80), nullable=True))
    batch.add_column(sa.Column("security_reason_code", sa.String(length=80), nullable=True))


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(*SECURITY_STATUSES, name="consentartifactsecuritystatus").create(bind, checkfirst=True)
        sa.Enum(*ARTIFACT_KINDS, name="consentartifactkind").create(bind, checkfirst=True)
        sa.Enum(*EVENT_TYPES, name="consentsecurityeventtype").create(bind, checkfirst=True)
        status_type = postgresql.ENUM(*SECURITY_STATUSES, name="consentartifactsecuritystatus", create_type=False)
        kind_type = postgresql.ENUM(*ARTIFACT_KINDS, name="consentartifactkind", create_type=False)
        event_type = postgresql.ENUM(*EVENT_TYPES, name="consentsecurityeventtype", create_type=False)
    else:
        status_type = sa.Enum(*SECURITY_STATUSES, name="consentartifactsecuritystatus")
        kind_type = sa.Enum(*ARTIFACT_KINDS, name="consentartifactkind")
        event_type = sa.Enum(*EVENT_TYPES, name="consentsecurityeventtype")

    with op.batch_alter_table("consenttemplateversion") as batch:
        _security_columns(batch, status_type)
        batch.create_unique_constraint("uq_consenttemplateversion_quarantine_key", ["quarantine_key"])
        batch.create_check_constraint(
            "ck_consenttemplateversion_clean_location",
            "security_status <> 'CLEAN' OR (storage_key IS NOT NULL AND quarantine_key IS NULL AND security_checked_at IS NOT NULL)",
        )
        batch.create_check_constraint(
            "ck_consenttemplateversion_blocked_quarantine",
            "security_status NOT IN ('QUARANTINED','REJECTED','SCAN_ERROR','STRUCTURAL_ONLY') OR quarantine_key IS NOT NULL",
        )
    op.create_index("ix_consenttemplateversion_security_status", "consenttemplateversion", ["security_status"])

    with op.batch_alter_table("consentartifact") as batch:
        batch.alter_column("storage_key", existing_type=sa.String(), nullable=True)
        _security_columns(batch, status_type)
        batch.create_unique_constraint("uq_consentartifact_quarantine_key", ["quarantine_key"])
        batch.create_check_constraint(
            "ck_consentartifact_clean_location",
            "security_status <> 'CLEAN' OR (storage_key IS NOT NULL AND quarantine_key IS NULL AND security_checked_at IS NOT NULL)",
        )
        batch.create_check_constraint(
            "ck_consentartifact_blocked_quarantine",
            "security_status NOT IN ('QUARANTINED','REJECTED','SCAN_ERROR','STRUCTURAL_ONLY') OR quarantine_key IS NOT NULL",
        )
    op.create_index("ix_consentartifact_security_status", "consentartifact", ["security_status"])

    op.create_table(
        "consentartifactsecurityevent",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("artifact_kind", kind_type, nullable=False),
        sa.Column("template_version_id", sa.Uuid(), nullable=True),
        sa.Column("consent_artifact_id", sa.Uuid(), nullable=True),
        sa.Column("event_type", event_type, nullable=False),
        sa.Column("previous_status", status_type, nullable=True),
        sa.Column("new_status", status_type, nullable=True),
        sa.Column("reason_code", sa.String(length=80), nullable=True),
        sa.Column("validator_name", sa.String(length=80), nullable=True),
        sa.Column("validator_version", sa.String(length=40), nullable=True),
        sa.Column("scanner_name", sa.String(length=80), nullable=True),
        sa.Column("scanner_version", sa.String(length=80), nullable=True),
        sa.Column("scanner_signature_version", sa.String(length=80), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("system_generated", sa.Boolean(), nullable=False),
        sa.CheckConstraint(
            "(template_version_id IS NOT NULL AND consent_artifact_id IS NULL) OR (template_version_id IS NULL AND consent_artifact_id IS NOT NULL)",
            name="ck_consentartifactsecurityevent_one_target",
        ),
        sa.ForeignKeyConstraint(["template_version_id"], ["consenttemplateversion.id"], name="fk_securityevent_template"),
        sa.ForeignKeyConstraint(["consent_artifact_id"], ["consentartifact.id"], name="fk_securityevent_artifact"),
        sa.PrimaryKeyConstraint("id", name="pk_consentartifactsecurityevent"),
    )
    op.create_index("ix_consentartifactsecurityevent_artifact_kind", "consentartifactsecurityevent", ["artifact_kind"])
    op.create_index("ix_consentartifactsecurityevent_event_type", "consentartifactsecurityevent", ["event_type"])
    op.create_index("ix_consentartifactsecurityevent_occurred_at", "consentartifactsecurityevent", ["occurred_at"])
    op.create_index("ix_consentartifactsecurityevent_template_time", "consentartifactsecurityevent", ["template_version_id", "occurred_at"])
    op.create_index("ix_consentartifactsecurityevent_artifact_time", "consentartifactsecurityevent", ["consent_artifact_id", "occurred_at"])

    if bind.dialect.name == "postgresql":
        # Preserve immutable legal/content identity while permitting only the
        # storage location and server-controlled security lifecycle introduced
        # by this revision to change after upload/publication.
        op.execute("""
        CREATE OR REPLACE FUNCTION protect_consent_template() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF TG_OP='DELETE' AND OLD.status IN ('PUBLISHED','RETIRED') THEN RAISE EXCEPTION 'published template history is immutable'; END IF;
          IF TG_OP='DELETE' THEN RETURN OLD; END IF;
          IF OLD.status IN ('PUBLISHED','RETIRED') AND
             (NEW.document_type,NEW.title,NEW.version,NEW.effective_date,NEW.original_name,NEW.content_type,NEW.size_bytes,NEW.sha256,NEW.created_by_admin_id,NEW.created_at,NEW.is_legacy_placeholder)
             IS DISTINCT FROM
             (OLD.document_type,OLD.title,OLD.version,OLD.effective_date,OLD.original_name,OLD.content_type,OLD.size_bytes,OLD.sha256,OLD.created_by_admin_id,OLD.created_at,OLD.is_legacy_placeholder)
          THEN RAISE EXCEPTION 'published template content and identity are immutable'; END IF;
          IF OLD.status='RETIRED' AND
             (NEW.status,NEW.published_by_admin_id,NEW.published_at,NEW.retired_by_admin_id,NEW.retired_at)
             IS DISTINCT FROM
             (OLD.status,OLD.published_by_admin_id,OLD.published_at,OLD.retired_by_admin_id,OLD.retired_at)
          THEN RAISE EXCEPTION 'retired template lifecycle is immutable'; END IF;
          RETURN NEW;
        END $$
        """)
        op.execute("""
        CREATE OR REPLACE FUNCTION protect_consent_artifact() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF TG_OP='DELETE' THEN RAISE EXCEPTION 'consent artifacts are immutable'; END IF;
          IF (NEW.id,NEW.consent_id,NEW.original_name,NEW.media_type,NEW.size_bytes,NEW.uploaded_by_admin_id,NEW.uploaded_at)
             IS DISTINCT FROM
             (OLD.id,OLD.consent_id,OLD.original_name,OLD.media_type,OLD.size_bytes,OLD.uploaded_by_admin_id,OLD.uploaded_at)
          THEN RAISE EXCEPTION 'consent artifact identity is immutable'; END IF;
          IF (NEW.sha256,NEW.integrity_status,NEW.reconciled_at) IS DISTINCT FROM (OLD.sha256,OLD.integrity_status,OLD.reconciled_at)
             AND NOT (OLD.integrity_status='UNRECONCILED' AND OLD.sha256 IS NULL AND NEW.sha256 IS NOT NULL AND NEW.integrity_status='VERIFIED' AND NEW.reconciled_at IS NOT NULL)
          THEN RAISE EXCEPTION 'consent artifact integrity metadata is immutable'; END IF;
          RETURN NEW;
        END $$
        """)
        op.execute("""
        CREATE FUNCTION consent_security_event_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION USING ERRCODE = '55000', MESSAGE = 'Consent security events are append-only';
        END; $$
        """)
        op.execute("CREATE TRIGGER trg_consent_security_event_append_only BEFORE UPDATE OR DELETE ON consentartifactsecurityevent FOR EACH ROW EXECUTE FUNCTION consent_security_event_append_only()")
    elif bind.dialect.name == "sqlite":
        op.execute("CREATE TRIGGER trg_consent_security_event_no_update BEFORE UPDATE ON consentartifactsecurityevent BEGIN SELECT RAISE(ABORT, 'Consent security events are append-only'); END")
        op.execute("CREATE TRIGGER trg_consent_security_event_no_delete BEFORE DELETE ON consentartifactsecurityevent BEGIN SELECT RAISE(ABORT, 'Consent security events are append-only'); END")


def downgrade() -> None:
    bind = op.get_bind()
    event_count = bind.execute(sa.text("SELECT count(*) FROM consentartifactsecurityevent")).scalar_one()
    changed_templates = bind.execute(sa.text(
        "SELECT count(*) FROM consenttemplateversion WHERE security_status <> 'LEGACY_UNSCANNED' OR quarantine_key IS NOT NULL OR security_checked_at IS NOT NULL OR security_reason_code IS NOT NULL"
    )).scalar_one()
    changed_artifacts = bind.execute(sa.text(
        "SELECT count(*) FROM consentartifact WHERE security_status <> 'LEGACY_UNSCANNED' OR quarantine_key IS NOT NULL OR security_checked_at IS NOT NULL OR security_reason_code IS NOT NULL OR storage_key IS NULL"
    )).scalar_one()
    if event_count or changed_templates or changed_artifacts:
        raise RuntimeError("Refusing downgrade: consent artifact security state or history cannot be represented at the prior revision.")
    if bind.dialect.name == "postgresql":
        op.execute("DROP TRIGGER IF EXISTS trg_consent_security_event_append_only ON consentartifactsecurityevent")
        op.execute("DROP FUNCTION IF EXISTS consent_security_event_append_only()")
    elif bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_consent_security_event_no_update")
        op.execute("DROP TRIGGER IF EXISTS trg_consent_security_event_no_delete")
    op.drop_table("consentartifactsecurityevent")
    op.drop_index("ix_consentartifact_security_status", table_name="consentartifact")
    with op.batch_alter_table("consentartifact") as batch:
        batch.drop_constraint("ck_consentartifact_blocked_quarantine", type_="check")
        batch.drop_constraint("ck_consentartifact_clean_location", type_="check")
        batch.drop_constraint("uq_consentartifact_quarantine_key", type_="unique")
        for column in ("security_reason_code", "scanner_signature_version", "scanner_version", "scanner_name", "validator_version", "validator_name", "security_checked_at", "security_status", "quarantine_key"):
            batch.drop_column(column)
        batch.alter_column("storage_key", existing_type=sa.String(), nullable=False)
    op.drop_index("ix_consenttemplateversion_security_status", table_name="consenttemplateversion")
    with op.batch_alter_table("consenttemplateversion") as batch:
        batch.drop_constraint("ck_consenttemplateversion_blocked_quarantine", type_="check")
        batch.drop_constraint("ck_consenttemplateversion_clean_location", type_="check")
        batch.drop_constraint("uq_consenttemplateversion_quarantine_key", type_="unique")
        for column in ("security_reason_code", "scanner_signature_version", "scanner_version", "scanner_name", "validator_version", "validator_name", "security_checked_at", "security_status", "quarantine_key"):
            batch.drop_column(column)
    if bind.dialect.name == "postgresql":
        op.execute("""
        CREATE OR REPLACE FUNCTION protect_consent_template() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF TG_OP='DELETE' AND OLD.status IN ('PUBLISHED','RETIRED') THEN RAISE EXCEPTION 'published template history is immutable'; END IF; IF TG_OP='DELETE' THEN RETURN OLD; END IF;
          IF OLD.status IN ('PUBLISHED','RETIRED') AND (NEW.document_type,NEW.title,NEW.version,NEW.effective_date,NEW.storage_key,NEW.original_name,NEW.content_type,NEW.size_bytes,NEW.sha256,NEW.created_by_admin_id,NEW.created_at,NEW.is_legacy_placeholder)
             IS DISTINCT FROM (OLD.document_type,OLD.title,OLD.version,OLD.effective_date,OLD.storage_key,OLD.original_name,OLD.content_type,OLD.size_bytes,OLD.sha256,OLD.created_by_admin_id,OLD.created_at,OLD.is_legacy_placeholder) THEN RAISE EXCEPTION 'published template content and identity are immutable'; END IF;
          IF OLD.status='RETIRED' AND NEW IS DISTINCT FROM OLD THEN RAISE EXCEPTION 'retired template is immutable'; END IF; RETURN NEW; END $$
        """)
        op.execute("""
        CREATE OR REPLACE FUNCTION protect_consent_artifact() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN
          IF TG_OP='DELETE' THEN RAISE EXCEPTION 'consent artifacts are immutable'; END IF;
          IF NOT (OLD.integrity_status='UNRECONCILED' AND OLD.sha256 IS NULL AND NEW.sha256 IS NOT NULL AND NEW.integrity_status='VERIFIED' AND NEW.reconciled_at IS NOT NULL AND (NEW.id,NEW.consent_id,NEW.storage_key,NEW.original_name,NEW.media_type,NEW.size_bytes,NEW.uploaded_by_admin_id,NEW.uploaded_at) IS NOT DISTINCT FROM (OLD.id,OLD.consent_id,OLD.storage_key,OLD.original_name,OLD.media_type,OLD.size_bytes,OLD.uploaded_by_admin_id,OLD.uploaded_at)) THEN RAISE EXCEPTION 'consent artifact metadata is immutable'; END IF; RETURN NEW; END $$
        """)
        sa.Enum(*EVENT_TYPES, name="consentsecurityeventtype").drop(bind, checkfirst=True)
        sa.Enum(*ARTIFACT_KINDS, name="consentartifactkind").drop(bind, checkfirst=True)
        sa.Enum(*SECURITY_STATUSES, name="consentartifactsecuritystatus").drop(bind, checkfirst=True)
