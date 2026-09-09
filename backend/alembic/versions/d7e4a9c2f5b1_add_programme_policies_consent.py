"""add programme policies consent type

Revision ID: d7e4a9c2f5b1
Revises: c3d8f1a2b4e6

Evaluation Terms remains a historical label. Downgrade deliberately refuses
when Programme Policies records exist because relabelling or deleting signed
evidence would be false and destructive.
"""

from alembic import op
import sqlalchemy as sa


revision = "d7e4a9c2f5b1"
down_revision = "c3d8f1a2b4e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TYPE consentdocumenttype ADD VALUE IF NOT EXISTS 'PROGRAMME_POLICIES'")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    template_count = bind.execute(sa.text("SELECT count(*) FROM consenttemplateversion WHERE document_type::text = 'PROGRAMME_POLICIES'")).scalar_one()
    consent_count = bind.execute(sa.text("SELECT count(*) FROM legalconsent WHERE document_type::text = 'PROGRAMME_POLICIES'")).scalar_one()
    if template_count or consent_count:
        raise RuntimeError(
            "Cannot downgrade while Programme Policies templates or consents exist; "
            "archive-preserving downgrade requires those records to remain truthfully labelled."
        )
    op.execute("ALTER TABLE consenttemplateversion ALTER COLUMN document_type TYPE text USING document_type::text")
    op.execute("ALTER TABLE legalconsent ALTER COLUMN document_type TYPE text USING document_type::text")
    op.execute("DROP TYPE consentdocumenttype")
    op.execute("CREATE TYPE consentdocumenttype AS ENUM ('ENROLLMENT_AGREEMENT', 'RISK_DISCLOSURE', 'EVALUATION_TERMS')")
    op.execute("ALTER TABLE consenttemplateversion ALTER COLUMN document_type TYPE consentdocumenttype USING document_type::consentdocumenttype")
    op.execute("ALTER TABLE legalconsent ALTER COLUMN document_type TYPE consentdocumenttype USING document_type::consentdocumenttype")
