"""Archive legacy evaluation and reward domains.

Revision ID: 5c7d9e2a4b61
Revises: 8b6e1d4f2a90
"""

from alembic import op

revision = "5c7d9e2a4b61"
down_revision = "8b6e1d4f2a90"
branch_labels = None
depends_on = None


def _install_guard(table: str) -> None:
    function = f"legacy_{table}_read_only_guard"
    trigger = f"trg_legacy_{table}_read_only"
    op.execute(
        f"""
        CREATE FUNCTION {function}() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
          RAISE EXCEPTION USING
            ERRCODE = '55000',
            MESSAGE = '{table} is a retired read-only historical table';
        END;
        $$
        """
    )
    op.execute(
        f"CREATE TRIGGER {trigger} BEFORE INSERT OR UPDATE OR DELETE ON {table} "
        f"FOR EACH ROW EXECUTE FUNCTION {function}()"
    )


def upgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        _install_guard("evaluationcycle")
        _install_guard("reward")


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in ("reward", "evaluationcycle"):
            op.execute(f"DROP TRIGGER IF EXISTS trg_legacy_{table}_read_only ON {table}")
            op.execute(f"DROP FUNCTION IF EXISTS legacy_{table}_read_only_guard()")
