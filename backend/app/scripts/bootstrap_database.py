"""Provision an empty PostgreSQL public schema from the frozen V1 baseline.

Run from backend: python -m app.scripts.bootstrap_database
DATABASE_URL comes from the environment / .env. Never run this on populated data.
"""
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from app.core.config import get_settings

SNAPSHOT_REVISION = "e12a4b6c8d90"
BASELINE = "7b2d4f6a8c03"
PRE_ENUM_HEAD = "d7e4a9c2f5b1"
BACKEND = Path(__file__).resolve().parents[2]


def bootstrap_database(url: str) -> None:
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    if ScriptDirectory.from_config(config).get_heads() != [BASELINE]:
        raise RuntimeError("Bootstrap snapshot must be reviewed for the current migration head.")
    engine = create_engine(url)
    try:
        if engine.dialect.name != "postgresql":
            raise RuntimeError("This bootstrap supports PostgreSQL only.")
        with engine.begin() as connection:
            connection.execute(text("SELECT pg_advisory_xact_lock(781903112)"))
            occupied = connection.execute(text("""
                SELECT EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                               WHERE n.nspname='public')
                    OR EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid=t.typnamespace
                               WHERE n.nspname='public' AND t.typtype IN ('e', 'd'))
            """)).scalar_one()
            if occupied:
                raise RuntimeError("Refusing bootstrap: public schema is not empty. Use alembic upgrade head for existing databases.")
            connection.exec_driver_sql("SET LOCAL search_path TO public")
            connection.exec_driver_sql(
                (BACKEND / "alembic" / f"bootstrap_{SNAPSHOT_REVISION}.sql").read_text()
            )
            config.attributes["connection"] = connection
            command.upgrade(config, PRE_ENUM_HEAD)
        # Enum additions use an Alembic autocommit block. Apply them only after
        # the frozen snapshot and ordinary linear migrations have committed.
        with engine.connect() as connection:
            config.attributes["connection"] = connection
            command.upgrade(config, BASELINE)
    finally:
        engine.dispose()


if __name__ == "__main__":
    bootstrap_database(get_settings().DATABASE_URL)
    print(f"Empty PostgreSQL database provisioned at {BASELINE}.")
