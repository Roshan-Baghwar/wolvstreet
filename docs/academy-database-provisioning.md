# Academy V1 PostgreSQL provisioning

The historical Alembic root is empty; later revisions assume the original
tables already exist. Do not run that chain against an empty database, rewrite
its deployed revisions, or use `SQLModel.metadata.create_all()` in production.

The frozen `backend/alembic/bootstrap_e12a4b6c8d90.sql` defines the PostgreSQL
schema at that released snapshot. The bootstrap command applies it, then applies
later linear Alembic migrations to the current head. It refuses any existing
public-schema objects, uses an advisory lock against concurrent bootstrap, and
checks the expected single Alembic head before fresh provisioning.

## Existing development or deployed database

Keep its current `DATABASE_URL`. From `backend` with the virtualenv activated:

```powershell
alembic current
alembic upgrade head
alembic heads
```

Never bootstrap or stamp an existing database to hide missing migrations.
The release pass leaves every historical migration unchanged.

## New empty PostgreSQL database

Install backend requirements and activate `backend/.venv` first. Have an operator
create an empty database (example: `createdb -h localhost -U postgres wolvstreet_new`).
Set `DATABASE_URL` to that **new** database, keeping credentials out of source control.
Use PostgreSQL's default public schema; do not pre-create application tables.

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
# Set DATABASE_URL securely in this shell or backend/.env:
# postgresql+psycopg://USER:PASSWORD@HOST:5432/wolvstreet_new
python -m app.scripts.bootstrap_database
alembic upgrade head
alembic current
alembic heads
python -m app.scripts.create_admin
```

Expected revision: `7b2d4f6a8c03 (head)`, one head. Admin creation assumes schema
has already been provisioned and never creates tables. Start the API normally
after creating the admin. A failed bootstrap rolls back completely.

## Reproducible provisioning integration check

From `backend`, with `DATABASE_URL` pointing to the existing database already at
the current head, run:

```powershell
python -m app.scripts.verify_database_bootstrap
```

The account needs PostgreSQL CREATEDB permission. This checks existing
`current`, `upgrade head`, and `heads`, and asserts unchanged column inventory.
It creates a unique `wolvs_bootstrap_test_<uuid>` database from template0,
bootstraps it, compares its schema against all models using Alembic, compares
its table/column inventory against development, verifies upgrade/head, confirms
bootstrap refuses populated databases, creates a disposable admin using the real
admin script, and verifies its password hash. A `finally` block disconnects and
drops only that generated database. Development data is never deleted or seeded.
It also checks concurrent PostgreSQL Academy BillingOrder creation and manual
settlement: creation reuses one purpose-aware course-fee order, settlement
creates exactly one linked Paid Payment, and an already-active Academy row still
rejects the legacy generic payment route.

Verified in the post-reconciliation release audit: 24 tables including `alembic_version`, no model
schema differences, no existing/fresh column inventory differences, one head,
successful admin creation, and successful temporary database removal.
