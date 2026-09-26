"""Provision an empty PostgreSQL database through the Alembic migration chain.

Run from backend: python -m app.scripts.bootstrap_database
DATABASE_URL comes from the environment / .env. Never run this on populated data.

Alembic is the schema authority: this command is equivalent to
``alembic upgrade head`` with safety guards added. It refuses non-PostgreSQL
URLs and any database whose public schema already contains objects, and holds
an advisory lock so two provisioning runs cannot race. Existing databases must
be upgraded with ``alembic upgrade head`` instead.

``alembic/bootstrap_e12a4b6c8d90.sql`` is no longer executed here. It is kept
as a frozen historical reference that the PostgreSQL migration tests compare
against.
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
                    raise RuntimeError("Refusing bootstrap: public schema is not empty. Use alembic upgrade head for existing databases.")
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
