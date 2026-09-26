"""unify identity: adminuser becomes useraccount with explicit roles

Revision ID: a3f1c9e7b2d4
Revises: 9c4e7a1b3d62
Create Date: 2026-09-26

``adminuser`` is renamed in place to ``useraccount`` so every row keeps its
id, and every existing audit foreign key (``*_admin_id`` columns) keeps
pointing at the same people. Being an administrator stops being implied by
the table and becomes an explicit ``userrole`` grant:

* every pre-existing row receives the ADMIN role (disabled rows included —
  they remain disabled and cannot authenticate);
* ``is_active`` becomes ``status`` (true -> ACTIVE, false -> DISABLED);
* ``updated_at`` is backfilled from ``created_at``;
* emails are normalised to lower case, and the upgrade refuses to run if two
  accounts differ only by email case.

Historical foreign-key constraint names that mention ``adminuser`` are kept.
"""
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "a3f1c9e7b2d4"
down_revision = "9c4e7a1b3d62"
branch_labels = None
depends_on = None


ACCOUNT_STATUSES = ("ACTIVE", "DISABLED")
IDENTITY_ROLES = ("MEMBER", "STAFF", "MENTOR", "ADMIN")


def _enum_types(bind):
    if bind.dialect.name == "postgresql":
        sa.Enum(*ACCOUNT_STATUSES, name="accountstatus").create(bind, checkfirst=True)
        sa.Enum(*IDENTITY_ROLES, name="identityrole").create(bind, checkfirst=True)
        return (
            postgresql.ENUM(*ACCOUNT_STATUSES, name="accountstatus", create_type=False),
            postgresql.ENUM(*IDENTITY_ROLES, name="identityrole", create_type=False),
        )
    return sa.Enum(*ACCOUNT_STATUSES, name="accountstatus"), sa.Enum(*IDENTITY_ROLES, name="identityrole")


def upgrade() -> None:
    bind = op.get_bind()
    collisions = bind.execute(sa.text(
        "SELECT lower(email) FROM adminuser GROUP BY lower(email) HAVING count(*) > 1"
    )).scalars().all()
    if collisions:
        raise RuntimeError(
            f"Refusing identity migration: {len(collisions)} email address(es) belong to more than one "
            "account when compared case-insensitively. Resolve the duplicates manually, then re-run."
        )

    status_type, role_type = _enum_types(bind)

    op.rename_table("adminuser", "useraccount")
    if bind.dialect.name == "postgresql":
        op.execute("ALTER INDEX ix_adminuser_email RENAME TO ix_useraccount_email")
        op.execute("ALTER TABLE useraccount RENAME CONSTRAINT adminuser_pkey TO useraccount_pkey")
    else:
        op.drop_index("ix_adminuser_email", table_name="useraccount")
        op.create_index("ix_useraccount_email", "useraccount", ["email"], unique=True)

    with op.batch_alter_table("useraccount") as batch:
        batch.add_column(sa.Column("status", status_type, server_default="ACTIVE", nullable=False))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=True))
    op.execute("UPDATE useraccount SET status = 'DISABLED' WHERE is_active = false")
    op.execute("UPDATE useraccount SET updated_at = created_at")
    op.execute("UPDATE useraccount SET email = lower(email) WHERE email <> lower(email)")
    with op.batch_alter_table("useraccount") as batch:
        batch.alter_column("status", existing_type=status_type, server_default=None, existing_nullable=False)
        batch.alter_column("updated_at", existing_type=sa.DateTime(), nullable=False)
        batch.drop_column("is_active")
        batch.create_check_constraint("ck_useraccount_email_lowercase", "email = lower(email)")

    op.create_table(
        "userrole",
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role", role_type, nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["useraccount.id"], name="fk_userrole_user_id_useraccount"),
        sa.PrimaryKeyConstraint("user_id", "role", name="pk_userrole"),
    )
    op.create_index("ix_userrole_role", "userrole", ["role"])

    # Every account that existed before this revision was an administrator.
    bind.execute(
        sa.text("INSERT INTO userrole (user_id, role, created_at) SELECT id, 'ADMIN', :now FROM useraccount"),
        {"now": datetime.now(timezone.utc).replace(tzinfo=None)},
    )


def downgrade() -> None:
    bind = op.get_bind()
    unrepresentable = bind.execute(sa.text(
        "SELECT count(*) FROM useraccount u WHERE NOT EXISTS "
        "(SELECT 1 FROM userrole r WHERE r.user_id = u.id AND r.role = 'ADMIN')"
    )).scalar_one() + bind.execute(sa.text("SELECT count(*) FROM userrole WHERE role <> 'ADMIN'")).scalar_one()
    if unrepresentable:
        # The prior schema treats every row as an administrator; downgrading
        # would silently promote non-admin identities.
        raise RuntimeError("Refusing downgrade: non-administrator identities or non-ADMIN roles cannot be represented at the prior revision.")

    op.drop_index("ix_userrole_role", table_name="userrole")
    op.drop_table("userrole")

    with op.batch_alter_table("useraccount") as batch:
        batch.drop_constraint("ck_useraccount_email_lowercase", type_="check")
        batch.add_column(sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False))
    op.execute("UPDATE useraccount SET is_active = false WHERE status = 'DISABLED'")
    with op.batch_alter_table("useraccount") as batch:
        batch.alter_column("is_active", existing_type=sa.Boolean(), server_default=None, existing_nullable=False)
        batch.drop_column("updated_at")
        batch.drop_column("status")

    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE useraccount RENAME CONSTRAINT useraccount_pkey TO adminuser_pkey")
        op.execute("ALTER INDEX ix_useraccount_email RENAME TO ix_adminuser_email")
    else:
        op.drop_index("ix_useraccount_email", table_name="useraccount")
        op.create_index("ix_adminuser_email", "useraccount", ["email"], unique=True)
    op.rename_table("useraccount", "adminuser")

    if bind.dialect.name == "postgresql":
        sa.Enum(*IDENTITY_ROLES, name="identityrole").drop(bind, checkfirst=True)
        sa.Enum(*ACCOUNT_STATUSES, name="accountstatus").drop(bind, checkfirst=True)
