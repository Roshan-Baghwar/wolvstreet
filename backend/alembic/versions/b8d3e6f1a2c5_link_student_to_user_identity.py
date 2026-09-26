"""link the legacy Academy Student record to the canonical UserAccount identity

Revision ID: b8d3e6f1a2c5
Revises: a3f1c9e7b2d4
Create Date: 2026-09-26

``UserAccount`` is the WOLVSTREET identity; ``Student`` is the legacy Academy
participant record. This revision adds a nullable, unique
``student.user_id -> useraccount.id`` so an Academy participant can be tied to
exactly one identity without the identity implying Academy (or any other
product) participation. Every existing ``student.id`` and every foreign key
that references it are unchanged.

Backfill links a student only when the match is unambiguous:

* ``lower(trim(student.email))`` equals exactly one ``useraccount.email``
  (identity emails are unique and stored lower-case), and
* no other student has the same normalised email, and
* that identity is not already linked to another student.

Everything else stays ``NULL`` (unresolved) for explicit reconciliation. The
same rule is implemented by app/services/academy_participants.py.

Downgrade drops the column only when every existing link is one this rule
would re-derive; otherwise it refuses, because dropping an explicitly
reconciled link would silently lose it.
"""
import logging

from alembic import op
import sqlalchemy as sa


revision = "b8d3e6f1a2c5"
down_revision = "a3f1c9e7b2d4"
branch_labels = None
depends_on = None

log = logging.getLogger("alembic.runtime.migration")

# Correlated on the outer ``student`` row. Portable between PostgreSQL and SQLite.
_KEY = "lower(trim(student.email))"
_UNIQUE_STUDENT_EMAIL = f"(SELECT count(*) FROM student other WHERE lower(trim(other.email)) = {_KEY}) = 1"
_MATCHED_ACCOUNT = f"(SELECT account.id FROM useraccount account WHERE account.email = {_KEY})"

BACKFILL_SQL = (
    f"UPDATE student SET user_id = {_MATCHED_ACCOUNT} "
    f"WHERE user_id IS NULL AND {_UNIQUE_STUDENT_EMAIL} AND {_MATCHED_ACCOUNT} IS NOT NULL "
    f"AND NOT EXISTS (SELECT 1 FROM student linked WHERE linked.user_id = {_MATCHED_ACCOUNT})"
)

# Links that the backfill rule would not reproduce (explicit reconciliations).
NON_DERIVABLE_LINKS_SQL = (
    f"SELECT count(*) FROM student WHERE user_id IS NOT NULL "
    f"AND NOT ({_UNIQUE_STUDENT_EMAIL} AND user_id = {_MATCHED_ACCOUNT})"
)


def upgrade() -> None:
    with op.batch_alter_table("student") as batch:
        batch.add_column(sa.Column("user_id", sa.Uuid(), nullable=True))
        batch.create_foreign_key("fk_student_user_id_useraccount", "useraccount", ["user_id"], ["id"])
    op.create_index("uq_student_user_id", "student", ["user_id"], unique=True)

    bind = op.get_bind()
    bind.execute(sa.text(BACKFILL_SQL))
    linked, unresolved = bind.execute(sa.text(
        "SELECT count(user_id), count(*) - count(user_id) FROM student"
    )).one()
    log.info("Student identity backfill: %s linked, %s left unresolved.", linked, unresolved)


def downgrade() -> None:
    bind = op.get_bind()
    non_derivable = bind.execute(sa.text(NON_DERIVABLE_LINKS_SQL)).scalar_one()
    if non_derivable:
        raise RuntimeError(
            f"Refusing downgrade: {non_derivable} student identity link(s) were reconciled explicitly and "
            "cannot be re-derived from email at the prior revision. Record or clear them first."
        )

    op.drop_index("uq_student_user_id", table_name="student")
    with op.batch_alter_table("student") as batch:
        batch.drop_constraint("fk_student_user_id_useraccount", type_="foreignkey")
        batch.drop_column("user_id")
