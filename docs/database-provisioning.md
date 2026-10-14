# PostgreSQL database provisioning

Alembic is the schema authority. A genuinely empty PostgreSQL database is built
entirely by the migration lineage:

```text
empty database  →  alembic upgrade head  →  V2 foundation schema  →  application
```

## Active lineage

Since the Phase 2 Task 10 pre-production clean-slate reset the active lineage
starts at a single V2 baseline:

| Revision | Creates |
|---|---|
| `67d220efa493` — WOLVSTREET V2 foundation baseline (root) | `useraccount`, `userrole`, enum types `accountstatus` and `identityrole` |
| `36509b07b02c` — WOLVS Academy V2 domain foundation | `academy_participant`, `academy_event`, `academy_event_session`, `academy_registration`, `academy_session_attendance`, `academy_resource` and their `academy*` enum types |
| `15cfe65f434a` | Add the WOLVS Academy attendance correction audit |
| `3ae223a8368d` | Add identity email verification for public account acquisition |
| `38eeed05f0b0` | Establish the Layer 1 identity foundation |
| `643cc0a017ba` | Add server-side Layer 1 authentication sessions |
| `d27a193d68ca` | Add login abuse-control counters |
| `fbf22b5d1b4c` | Add the security-email intent outbox and bind verification tokens to it |
| `5c8e2a7d4f19` | Index the security-email worker's scan for due intents |
| `1a3c9ef407e6` | Add participation-policy coverage to Academy events |
| `91f916993193` | Add Academy registration acknowledgement evidence |
| `c4e7a19b2d63` (current head) | Add password reset tokens and the `PASSWORD_RESET` security-email purpose |

Rows after the first two give each revision's `alembic history` message;
`alembic history` in `backend/` is the authoritative list.

There are no triggers or functions in the schema. V2 domains (Academy, then
Lab) add their tables in new, additive, reviewed revisions on top of this
baseline; applied revisions are not edited.

The previous 20-revision legacy lineage (root `f38950098cb3` → head
`b8d3e6f1a2c5`) and its frozen snapshot `alembic/bootstrap_e12a4b6c8d90.sql`
are **not** part of the active lineage. They survive in Git history only
(Clean-Slate Decisions D3).

Do not use `SQLModel.metadata.create_all()` for PostgreSQL databases, and do not
`alembic stamp` a database to hide missing migrations. The baseline refuses to
run if application tables already exist.

## Databases built from the legacy lineage

WOLVSTREET is pre-production; existing rows are test data. A database whose
`alembic_version` is a legacy revision (for example `b8d3e6f1a2c5`) cannot be
upgraded — Alembic reports that it cannot locate the revision — and must be
**recreated from empty**. For the local Docker database:

```powershell
docker exec wolvstreet-postgres psql -U wolvstreet -d postgres -c "DROP DATABASE wolvstreet" -c "CREATE DATABASE wolvstreet TEMPLATE template0"
cd backend
python -m app.scripts.bootstrap_database
```

## Existing V2 database

This applies only to a database that was provisioned on the V2 lineage (its
`alembic current` reports a V2 revision such as `67d220efa493`). It is how later
additive V2 revisions are applied. It is **not** a path for a database holding
the retired pre-V2 schema — recreate that one as described above.

Keep its current `DATABASE_URL`. From `backend` with the virtualenv activated:

```powershell
alembic current
alembic upgrade head
alembic heads
```

A database that is already at head is left unchanged.

## New empty PostgreSQL database

Install backend requirements and activate `backend/.venv` first. Have an operator
create an empty database (example: `createdb -h localhost -U postgres wolvstreet_new`,
or use `infra/docker-compose.yml`). Set `DATABASE_URL` to that **new** database,
keeping credentials out of source control. Use PostgreSQL's default public
schema; do not pre-create application tables.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
# Set DATABASE_URL securely in this shell or backend/.env:
# postgresql+psycopg://USER:PASSWORD@HOST:5432/wolvstreet_new
alembic upgrade head
alembic current
alembic heads
python -m app.scripts.create_admin
```

`alembic current` and `alembic heads` should both report the single head
(currently `c4e7a19b2d63 (head)`). Admin creation assumes the schema already
exists and never creates tables; it creates a `useraccount` identity holding
the ADMIN role (see [identity-and-authentication.md](identity-and-authentication.md)).
Start the API normally after creating the admin.

`python -m app.scripts.bootstrap_database` is the guarded way to provision a
new, empty V2 database. It accepts PostgreSQL only, refuses any database whose
public schema already contains objects (including a retired pre-V2 database,
which must be recreated), and holds an advisory lock so two provisioning runs
cannot race.

## Automated PostgreSQL migration tests

`backend/tests/test_postgres_migrations.py` runs in CI (job *PostgreSQL
migrations* in the Backend Checks workflow, PostgreSQL 16 service), together with every other
`backend/tests/test_postgres_*.py` race suite, selected by that pattern. Locally it is skipped unless
`WOLVS_TEST_POSTGRES_URL` points to a PostgreSQL server with CREATEDB permission:

```powershell
cd backend
$env:WOLVS_TEST_POSTGRES_URL='postgresql+psycopg://postgres:postgres@localhost:5432/postgres'
pytest -q tests/test_postgres_migrations.py
```

Each test creates its own `wolvs_migration_test_<hex>` database from template0
and always drops it. The database named in the URL is used only as a
maintenance connection and is never modified. The tests check that:

- the active lineage has a single root revision, with no legacy revision
  and no snapshot file
- an empty database reaches the single head with `alembic upgrade head`
- the result has no differences from the SQLModel models (Alembic comparison),
  and its table set equals the models' table set
- every PostgreSQL enum type has exactly the Python enum's labels
- the database contains no triggers, functions, views or sequences beyond the
  models, and the identity constraints and indexes are present
- `alembic upgrade head` on a current database changes nothing
- `alembic downgrade base` leaves an empty schema and re-upgrading rebuilds an
  identical catalogue
- the guarded bootstrap command provisions through migrations and refuses
  populated databases
- the baseline refuses databases that already hold tables, and databases on the
  retired legacy lineage are not adopted
- health, readiness, authentication and role authorisation work against the
  migrated database, and PostgreSQL enforces the identity constraints

## Reproducible provisioning integration check

From `backend`, with `DATABASE_URL` pointing to the existing database already at
the current head, run:

```powershell
python -m app.scripts.verify_database_bootstrap
```

The account needs PostgreSQL CREATEDB permission. This checks existing
`current`, `upgrade head`, and `heads`, and asserts unchanged column inventory.
It creates a unique `wolvs_bootstrap_test_<uuid>` database from template0,
provisions it through the migrations, compares its schema against all models
using Alembic, compares its table/column inventory against development, verifies
upgrade/head, confirms bootstrap refuses populated databases, creates a
disposable admin using the real admin script, and verifies its password hash. A
`finally` block disconnects and drops only that generated database. Development
data is never deleted or seeded.

## UTC timestamp persistence

The PostgreSQL schema stores application timestamps as `TIMESTAMP WITHOUT TIME
ZONE`; SQLite tests use SQLAlchemy's equivalent naive `DATETIME`. These values
represent UTC despite carrying no timezone offset. New persisted timestamp
defaults must call `app.core.time.utc_now_naive` rather than
`datetime.utcnow()` or an inline local-time expression. The helper obtains an
aware UTC instant with the supported Python API and removes the UTC marker only
to preserve the existing database and API contract. Converting persistence to
timezone-aware columns requires a separately reviewed data migration.

(Moved here from the retired `docs/architecture/README.md`, where it was
recorded originally. The rule is current.)
