"""Establish the Layer 1 identity foundation

Revision ID: 38eeed05f0b0
Revises: 3ae223a8368d
Create Date: 2026-10-02

Phase 01 of the Layer 1 authentication implementation
(docs/WOLVSTREET_Layer1_Authentication_Identity_Architecture.md, D-11, D-13,
D-19, D-20; conflicts C-07, C-08, C-10). Schema and data only; no runtime
authentication behaviour.

* ``accountstatus`` becomes the four-state identity lifecycle
  PENDING_VERIFICATION, ACTIVE, SUSPENDED, DEACTIVATED. Existing rows are
  mapped, never dropped: DISABLED -> DEACTIVATED (D-19); ACTIVE with an
  unverified address -> PENDING_VERIFICATION (those identities could not sign
  in before and cannot now); ACTIVE and verified stays ACTIVE.
* ``ck_useraccount_status_email_verification``: a PENDING_VERIFICATION
  identity has no verified address and an ACTIVE one has. SUSPENDED and
  DEACTIVATED are not constrained, so a DISABLED identity that never verified
  its address migrates intact.
* ``identityrole`` loses the retired MEMBER role (D-19): MEMBER grants are
  deleted (the role conferred no authority; holders keep their identity and
  any other role) and the type keeps STAFF, MENTOR, ADMIN.
* ``legal_consent`` and the ``legaldocumenttype`` enum: the append-only record
  of accepted Terms of Service and Privacy Policy versions (D-20).

PostgreSQL cannot drop an enum label, so each changed enum is replaced
inside this revision's transaction: the old type is renamed aside, the new
type is created under the original name, the column is converted with an
explicit label mapping (an unmapped label yields NULL and the NOT NULL column
aborts the whole revision), and the old type is dropped. Applied revisions are
not edited.

Downgrade restores the previous types and maps PENDING_VERIFICATION back to
ACTIVE (still unverified, exactly the previous representation) and
DEACTIVATED back to DISABLED. It refuses while any identity is SUSPENDED,
because the previous schema cannot represent that state without changing what
the identity may do. Deleted MEMBER grants are not recreated: which identities
held the retired role is not recoverable. The downgrade drops
``legal_consent`` and its rows.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "38eeed05f0b0"
down_revision: Union[str, None] = "3ae223a8368d"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


ACCOUNT_STATUSES = ("PENDING_VERIFICATION", "ACTIVE", "SUSPENDED", "DEACTIVATED")
PREVIOUS_ACCOUNT_STATUSES = ("ACTIVE", "DISABLED")
IDENTITY_ROLES = ("STAFF", "MENTOR", "ADMIN")
PREVIOUS_IDENTITY_ROLES = ("MEMBER", "STAFF", "MENTOR", "ADMIN")
LEGAL_DOCUMENT_TYPE = sa.Enum("TERMS_OF_SERVICE", "PRIVACY_POLICY", name="legaldocumenttype")

STATUS_EMAIL_VERIFICATION = "ck_useraccount_status_email_verification"


def _replace_enum(table: str, column: str, type_name: str, labels: Sequence[str], using: str) -> None:
    """Replace enum ``type_name`` with one holding exactly ``labels``.

    ``using`` maps the old column value (available as text) to a new label.
    """
    previous = f"{type_name}_previous"
    op.execute(f"ALTER TYPE {type_name} RENAME TO {previous}")
    op.execute(f"CREATE TYPE {type_name} AS ENUM ({', '.join(repr(label) for label in labels)})")
    op.execute(f"ALTER TABLE {table} ALTER COLUMN {column} TYPE {type_name} USING ({using})::{type_name}")
    op.execute(f"DROP TYPE {previous}")


def _require_postgresql() -> None:
    if op.get_bind().dialect.name != "postgresql":
        raise RuntimeError("This revision supports PostgreSQL only.")


def upgrade() -> None:
    _require_postgresql()

    _replace_enum("useraccount", "status", "accountstatus", ACCOUNT_STATUSES, """
        CASE status::text
            WHEN 'DISABLED' THEN 'DEACTIVATED'
            WHEN 'ACTIVE' THEN CASE WHEN email_verified_at IS NULL THEN 'PENDING_VERIFICATION' ELSE 'ACTIVE' END
        END
    """)
    op.create_check_constraint(
        STATUS_EMAIL_VERIFICATION, "useraccount",
        "(status <> 'PENDING_VERIFICATION' OR email_verified_at IS NULL) "
        "AND (status <> 'ACTIVE' OR email_verified_at IS NOT NULL)",
    )

    op.execute("DELETE FROM userrole WHERE role = 'MEMBER'")
    _replace_enum("userrole", "role", "identityrole", IDENTITY_ROLES, "role::text")

    op.create_table(
        "legal_consent",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("document_type", LEGAL_DOCUMENT_TYPE, nullable=False),
        sa.Column("document_version", sa.String(length=64), nullable=False),
        sa.Column("accepted_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_legal_consent_user_id_useraccount"),
        sa.CheckConstraint("trim(document_version) <> ''", name="ck_legal_consent_document_version_not_blank"),
    )
    op.create_index("ix_legal_consent_user_id_document_type_accepted_at", "legal_consent",
                    ["user_id", "document_type", "accepted_at"])


def downgrade() -> None:
    _require_postgresql()
    suspended = op.get_bind().execute(sa.text("SELECT count(*) FROM useraccount WHERE status = 'SUSPENDED'")).scalar_one()
    if suspended:
        raise RuntimeError(
            f"Refusing downgrade: {suspended} identities are SUSPENDED, which the previous schema cannot represent. "
            "Restore or deactivate them first."
        )

    op.drop_index("ix_legal_consent_user_id_document_type_accepted_at", table_name="legal_consent")
    op.drop_table("legal_consent")
    LEGAL_DOCUMENT_TYPE.drop(op.get_bind(), checkfirst=True)

    _replace_enum("userrole", "role", "identityrole", PREVIOUS_IDENTITY_ROLES, "role::text")

    op.drop_constraint(STATUS_EMAIL_VERIFICATION, "useraccount", type_="check")
    _replace_enum("useraccount", "status", "accountstatus", PREVIOUS_ACCOUNT_STATUSES, """
        CASE status::text
            WHEN 'PENDING_VERIFICATION' THEN 'ACTIVE'
            WHEN 'ACTIVE' THEN 'ACTIVE'
            WHEN 'DEACTIVATED' THEN 'DISABLED'
        END
    """)
