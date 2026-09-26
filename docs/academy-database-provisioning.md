# PostgreSQL database provisioning

Alembic is the schema authority. A genuinely empty PostgreSQL database is built
entirely by the migration chain:

```text
empty database  →  alembic upgrade head  →  current schema  →  application
```

The root revision `f38950098cb3` creates the original tables and enum types
that the later revisions expect. It was generated empty originally, because
the first tables had been created outside Alembic. Every later revision is
unchanged. Databases that are already migrated have the root recorded as
applied, so Alembic never re-runs it for them.

Do not use `SQLModel.metadata.create_all()` for PostgreSQL databases, and do not
`alembic stamp` a database to hide missing migrations. The root revision refuses
to run if application tables already exist without Alembic history.

## Existing development or deployed database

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
(currently `a3f1c9e7b2d4 (head)`). Admin creation assumes the schema already
exists and never creates tables; it creates a `useraccount` identity holding
the ADMIN role (see [identity-and-authentication.md](identity-and-authentication.md)).
Start the API normally after creating the admin.

Upgrading an existing database to `a3f1c9e7b2d4` converts every `adminuser`
row into a `useraccount` with the ADMIN role, keeping ids, password hashes and
active/disabled state. It refuses to run if two accounts' emails differ only by
letter case; resolve those manually first.

`python -m app.scripts.bootstrap_database` is an optional guarded equivalent of
`alembic upgrade head` for new databases. It accepts PostgreSQL only, refuses
any database whose public schema already contains objects, and holds an
advisory lock so two provisioning runs cannot race. It no longer applies a
separate SQL snapshot.

`backend/alembic/bootstrap_e12a4b6c8d90.sql` is kept only as a frozen historical
reference. It is not a provisioning path; the PostgreSQL migration tests compare
the migration-built schema against it.

## Automated PostgreSQL migration tests

`backend/tests/test_postgres_migrations.py` runs in CI (job *Backend PostgreSQL
migrations*, PostgreSQL 16 service). Locally it is skipped unless
`WOLVS_TEST_POSTGRES_URL` points to a PostgreSQL server with CREATEDB permission:

```powershell
cd backend
$env:WOLVS_TEST_POSTGRES_URL='postgresql+psycopg://postgres:postgres@localhost:5432/postgres'
pytest -q tests/test_postgres_migrations.py
```

Each test creates its own `wolvs_migration_test_<hex>` database from template0
and always drops it. The database named in the URL is used only as a
maintenance connection and is never modified. The tests check that:

- an empty database reaches the single head with `alembic upgrade head`
- the result has no differences from the SQLModel models (Alembic comparison)
- every PostgreSQL enum type has exactly the Python enum's labels
- the full catalogue (columns, defaults, CHECK constraints, foreign keys,
  unique constraints, partial indexes, enum label order) matches a database
  provisioned the previous way (frozen snapshot plus upgrade), apart from two
  generated constraint names documented in the test
- `alembic upgrade head` on a current database changes nothing
- the guarded bootstrap command provisions through migrations and refuses
  populated databases
- the root revision refuses legacy tables without Alembic history
- the API serves authenticated and public requests against the migrated database
- the existing concurrent-billing and product-lockdown checks pass on it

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
data is never deleted or seeded. It also checks concurrent PostgreSQL Academy
BillingOrder creation and manual settlement: creation reuses one purpose-aware
course-fee order, settlement creates exactly one linked Paid Payment, and an
already-active Academy row still rejects the legacy generic payment route.
