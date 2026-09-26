"""Provision a new, empty PostgreSQL database with the WOLVSTREET V2 schema.

Run from backend: python -m app.scripts.bootstrap_database
DATABASE_URL comes from the environment / .env. Never run this on populated data.

Alembic is the schema authority: this command applies the V2 migration lineage
(root: the V2 foundation baseline) with safety guards added. It refuses
non-PostgreSQL URLs and any database whose public schema already contains
objects, and holds an advisory lock so two provisioning runs cannot race.

The V2 baseline is a fresh pre-production schema, not a continuation of the
retired pre-V2 lineage, and there is no migration path from that lineage. A
database that still holds the retired schema is never upgraded through the
baseline: drop and recreate it empty, then run this bootstrap. Once a database
has been provisioned on the V2 lineage, later additive V2 revisions are applied
to it with ``alembic upgrade head`` as usual.
"""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from app.core.config import get_settings

BACKEND = Path(__file__).resolve().parents[2]
ADVISORY_LOCK_KEY = 781903112


def alembic_config() -> Config:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    return config


def migration_head() -> str:
    heads = ScriptDirectory.from_config(alembic_config()).get_heads()
    if len(heads) != 1:
        raise RuntimeError(f"Expected exactly one Alembic head, found {heads}.")
    return heads[0]


def bootstrap_database(url: str) -> None:
    config = alembic_config()
    head = migration_head()
    engine = create_engine(url)
    try:
        if engine.dialect.name != "postgresql":
            raise RuntimeError("This bootstrap supports PostgreSQL only.")
        with engine.connect() as connection:
            connection.execute(text("SELECT pg_advisory_lock(:key)"), {"key": ADVISORY_LOCK_KEY})
            try:
                occupied = connection.execute(text("""
                    SELECT EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                                   WHERE n.nspname='public')
                        OR EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
                                   WHERE n.nspname='public' AND t.typtype IN ('e', 'd'))
                """)).scalar_one()
                connection.commit()
                if occupied:
                    raise RuntimeError(
                        "Refusing bootstrap: public schema is not empty. A database holding the retired pre-V2 "
                        "schema must be recreated empty, not upgraded; a database already on the V2 lineage "
                        "takes later revisions with alembic upgrade head."
                    )
                # env.py runs the migrations on this connection inside its own
                # transaction; enum additions use Alembic autocommit blocks.
                config.attributes["connection"] = connection
                command.upgrade(config, head)
                connection.commit()
            finally:
                connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": ADVISORY_LOCK_KEY})
                connection.commit()
    finally:
        engine.dispose()


if __name__ == "__main__":
    bootstrap_database(get_settings().DATABASE_URL)
    print(f"Empty PostgreSQL database provisioned at {migration_head()}.")
