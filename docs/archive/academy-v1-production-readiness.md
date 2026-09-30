> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Academy Admin V1 production readiness

Review date: 2026-09-04. Branch: `feature/admin-system-audit`. All changes are local;
no commit, push, merge, deployment, or live payment was performed.

## Verdict and severity

The branch is suitable for the final Academy business acceptance simulation with
the verification results below. Production deployment remains
conditional on the **MUST CONFIGURE** items. This review verifies code and local
PostgreSQL; it does not certify an unprovisioned production environment.

| Classification | Finding / disposition |
| --- | --- |
| RELEASE BLOCKER, repaired | Unsafe production settings could previously pass as development defaults; staging/production now validate PostgreSQL, explicit HTTPS CORS, JWT, absolute storage, and coherent gateway credentials. |
| RELEASE BLOCKER, repaired | Known vulnerable JWT/form dependencies replaced with patched pins; compatibility verified against the application suite. |
| SHOULD FIX BEFORE RELEASE, repaired | Removed unused API engine; enabled pre-ping; required JWT expiry/subject; hardened signed webhook shape, amount, currency and identifiers; removed external exception text from gateway responses; added safe server-error logging. |
| SHOULD FIX BEFORE RELEASE, repaired | Explicit production frontend API build guard, frontend CI, readiness endpoint, private no-store consent responses, admin CLI validation, isolated legacy test engines, whole-paise input checks. |
| MUST CONFIGURE | Production secrets, PostgreSQL and restricted DB access, HTTPS origins/API domain, persistent private consent directory and permissions, paired backups/restore drill, HTTPS proxy/SPA fallback, login rate limits, monitoring, and gateway setup if enabled. |
| ACCEPTED V1 LIMITATION | One application instance with local persistent consent storage; manual gateway reconciliation; localStorage JWT; basic logs; derived in-memory evaluation registry filtering. |
| FUTURE | Shared/object storage before horizontal scaling, richer audit trail, automated reconciliation, token revocation/session redesign, formal deletion/retention policy. |

No known unrepaired code release blocker was identified in this bounded review.
Deployment configuration is mandatory; green tests alone are not release acceptance.

## Exact environment inventory

Backend reads OS environment over `backend/.env` through Pydantic Settings. Run
backend commands from `backend`; `.env` is relative to the working directory.
There is no separate `APP_ENV`. Unknown variables are ignored. No actual secret
values are reproduced here. Vite loads its mode-specific env files at build time.

| Variable | Purpose | Local required? | Production required? | Default / safety | Secret? |
| --- | --- | --- | --- | --- | --- |
| `ENVIRONMENT` | Deployment safeguards | Optional | Set `production` explicitly (`staging` for staging) | `development`; not a production deployment choice | No |
| `APP_NAME` | API title/root label | No | No | `WOLVSTREET API`, safe | No |
| `API_V1_PREFIX` | Route prefix | No | No | `/api/v1`, safe; frontend and webhook must match | No |
| `DATABASE_URL` | SQLAlchemy connection | Yes | Yes, `postgresql+psycopg://...` | None; SQLite allowed only outside staging/production | Yes, contains credentials |
| `JWT_SECRET_KEY` | HS256 signing | Yes | Yes, independently generated random secret, at least 32 bytes | None; rejects empty and common production placeholders | Yes |
| `JWT_ALGORITHM` | JWT allowlist | No | No | `HS256` only | No |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime | No | No; choose policy | 720; allowed 1–1440 minutes | No |
| `CORS_ORIGINS` | Browser frontend origins, comma separated | No | Explicit nonempty HTTPS origins | Localhost 5173/5174 for development; production rejects wildcard, localhost and URL paths | No |
| `TRUSTED_HOSTS` | Optional app Host validation, comma separated hostnames | No | Optional if proxy rejects other hosts | Empty delegates to proxy; unrestricted `*` rejected in staging/production | No |
| `LOG_LEVEL` | Standard application logging | No | No | `INFO`; also `WARNING`, `ERROR` | No |
| `RAZORPAY_KEY_ID` | Gateway API key ID | Only for gateway | Required if gateway enabled | Empty disables configuration; production configured IDs require `rzp_live_` | Identifier; keep backend-only |
| `RAZORPAY_KEY_SECRET` | Gateway API authentication | Only for gateway | Required if gateway enabled | Empty; all three gateway variables or none in staging/production | Yes |
| `RAZORPAY_WEBHOOK_SECRET` | Raw-body HMAC verification | Only for webhook testing | Required if gateway enabled | Empty means no webhook signature can pass | Yes |
| `CONSENT_STORAGE_ROOT` | Private PDF filesystem root | No | Explicit absolute persistent path | `storage/consents`, relative to backend; development only | No |
| `MAX_CONSENT_UPLOAD_BYTES` | Per-PDF application limit | No | No | 10485760 (10 MiB), valid >0 and <=50 MiB | No |
| `VITE_API_BASE_URL` | Public frontend API prefix | No | Yes at production build | Dev fallback `http://localhost:8000/api/v1`; production build rejects missing/non-HTTPS/localhost | No; never put credentials here |

Deployment/runtime inputs outside application Settings:

| Variable / option | Purpose and requirement | Default / secret |
| --- | --- | --- |
| `PORT` | Optional platform convention, explicitly expanded into Uvicorn `--port`; app does not read it | Platform-supplied, non-secret; examples use 8000 when unset |
| `--forwarded-allow-ips` | Explicit trusted proxy addresses for Uvicorn | Use actual proxy IP(s); never trust arbitrary public clients |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Compose database-container setup only | Hard-coded development values in `infra/docker-compose.yml`; password is public development configuration, never production credentials |
| `PGSERVICE`, `PGPASSFILE` | Optional libpq tools configuration for operator backup/restore commands | Not app settings; protect password file; no credentials on command line |

The actual ignored local backend env contained only `ENVIRONMENT`, `CORS_ORIGINS`,
`DATABASE_URL`, `JWT_ALGORITHM`, `JWT_SECRET_KEY`. No frontend `.env` was present.
CI uses test SQLite/JWT/webhook placeholders, not deployment secrets. The frontend
CI API URL uses reserved `example.invalid` and is a build fixture, not a deployment.

## Secret-safety inspection

Inspected tracked paths, current configuration source, and 464 unique reachable
history blobs via `git rev-list --objects --all` / `git cat-file`. No historical
or currently tracked secret `.env` path was found. Pattern checks found no
high-confidence private keys, GitHub tokens, AWS access keys or live Razorpay IDs.
Credential-assignment candidates were source prompts/settings, test placeholders,
provisioning examples and the development Compose configuration. The ignored local
database password matches that Compose development credential; it is not suitable
for production. Local JWT material was not found in reachable history. No actual
secret values were emitted by the scan.

`.gitignore` now covers `.env.*` while allowing `.env.example`, plus `.pem` and
`.key`; storage, virtualenv, build output and local databases were already ignored.
This is an obvious-pattern/source review, not exhaustive secret-detection assurance;
unreachable Git objects, external logs and external copies are outside this scan.
Use separate production credentials and rotate any credential ever exposed elsewhere.

## Deployment order and commands

Use a dedicated production checkout/service account. Do not copy the developer
`.env`, test databases, seed data or Compose credentials. Never run pytest in that
checkout. Below are Linux production command examples; Python module commands
also work after activating `.venv\Scripts\Activate.ps1` on Windows.

1. Provision supported PostgreSQL (local verification uses PostgreSQL and the
   existing frozen PostgreSQL baseline). Restrict network access. Separate the
   migration/bootstrap owner from the runtime account where practical; runtime
   does not need CREATEDB or superuser. Set DB/session timezone to UTC.
2. Inject the inventory's production configuration through the platform or a
   restricted env file. Generate JWT material securely, for example using
   `python -c "import secrets; print(secrets.token_urlsafe(48))"` in an operator
   shell, and store the result securely; do not paste it into logs or source.
3. Install tested dependencies and take a pre-migration backup for existing DBs.
   Stop rollout on any command failure. Choose exactly one DB path below.
4. Create the first Admin interactively after migrations. No default account or
   password exists. The CLI hashes passwords with bcrypt, rejects duplicate email,
   invalid/blank identity, mismatched passwords, >72 UTF-8 bytes, and production
   passwords shorter than 12 characters. Other CLI DB/config failures are nonzero.
5. Mount persistent consent storage before starting the API. For example, provision
   `/srv/wolvstreet/consents` owned by the runtime account with directory mode 0700
   and use `umask 077`. Do not assume `os.access` can prove persistence or backup.
6. Start the backend through a process supervisor; configure restart and log capture.
7. Build frontend with the real HTTPS API prefix and serve `dist/` as static files.
8. Configure HTTPS, trusted proxy/host handling, SPA fallback, request limits and
   login rate limiting. Restrict direct access to the backend listener.
9. If enabled, configure Razorpay live credentials and the HTTPS webhook below.
10. Verify liveness, readiness, login, authenticated private PDF retrieval, direct
    detail-page refresh, failed login, and a test-mode gateway exercise in staging.

From `backend`, after secure environment injection:

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

# NEW, completely empty PostgreSQL public schema only:
python -m app.scripts.bootstrap_database
python -m alembic upgrade head

# EXISTING database instead: do not run bootstrap or fake a stamp.
# python -m alembic upgrade head

python -m alembic current
python -m alembic heads
python -m app.scripts.create_admin

# Example: proxy on the same host. Adapt binding/trusted IPs to the platform.
uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips 127.0.0.1 --log-level info
```

Do not use `--reload` or the Vite development/preview server for production.
One API instance is the V1 storage assumption; tune workers/pools only with evidence.
Behind a container proxy, use its required bind address and actual trusted proxy
IPs with network restrictions. Uvicorn log level is separate from `LOG_LEVEL`.

From `frontend`:

```sh
npm ci
npm run lint
VITE_API_BASE_URL=https://api.YOUR-DOMAIN/api/v1 npm run build
```

Replace `YOUR-DOMAIN` before running. In PowerShell set
`$env:VITE_API_BASE_URL='https://api.YOUR-DOMAIN/api/v1'` then `npm run build`.
Rebuild when the API address changes. `npm run build -- --mode development` is
available solely for local verification, not release artifacts.

### Migration and database result

Single head: `e12a4b6c8d90`. Existing `current`, `upgrade head`, `heads` passed with
unchanged inventory. Fresh disposable PostgreSQL matched 16 tables including
Alembic; columns, types, indexes, foreign keys and uniqueness matched models.
Admin creation/hash verification and populated-bootstrap refusal passed. Generated
test DB was removed. Historical migrations and frozen snapshot were not modified.

The historical root migration is not an empty-database installer. Follow
[the provisioning procedure](../database-provisioning.md), including its
snapshot/head review rule on future schema changes. Startup neither migrates nor
calls `metadata.create_all`, resets, or seeds. Seed script is development-gated.

One runtime engine lives in `core/deps.py`, with per-request sessions, default
conservative pooling and `pool_pre_ping=True`. CLI/migrations use independent,
short-lived engines. Pre-ping recovers stale pooled connections; it does not retry
transactions that fail during execution or guarantee database availability.

PostgreSQL row locks serialize course-payment and evaluation mutations. Integration
verification showed concurrent creation reuses one pending payment and competing
Paid updates yield 200/409 with exactly one Paid row. SQLite tests do not establish
PostgreSQL locking correctness on their own.

DB uniqueness covers attendance(session,enrollment), consent(enrollment,type),
consent storage keys, reward per cycle, and evaluation cycle/payment per opportunity.
One paid course obligation and evaluation stage sequencing also depend on application
guards plus enrollment locking; direct DB writes must preserve those guards. No new
schema constraints or migration were introduced in this pass.

## Consent persistence, privacy and recovery

Local filesystem storage is **acceptable for single-instance V1 with a persistent
volume**. It is **not suitable for horizontally scaled/multi-instance production
without shared/object storage**. Do not put the directory in an ephemeral image,
frontend public directory, web-server alias, or static mount.

The API uses authenticated retrieval, UUID storage keys, bounded PDF reads,
temporary-file/fsync/atomic replacement, and rejects traversal or resolved symlink
escape. New writes use unique server-generated keys; duplicate consent submissions
are rejected and failed new writes clean up only their orphan file. Files are
created via restrictive temporary-file permissions; parent directory/volume access
is an operator responsibility. Downloads send `nosniff`, sanitized disposition,
and `Cache-Control: private, no-store`. No backend StaticFiles/public storage mount
or destructive Admin DELETE endpoint was found. Existing legacy document URLs need
their own access controls; the API cannot make externally hosted legacy PDFs private.

**PostgreSQL backup alone does not include consent PDFs.** Back up BOTH the database
and files. Database rows retain `document_storage_key` identities; restore files at
the same relative keys, never rename/re-key them independently.

Minimum operational policy: nightly encrypted off-host backups, at least 30 daily
copies (adjust to business policy), a backup before migrations, restricted backup
account/access, failure alerts, and a restore drill before launch and at least
quarterly. Define and approve RPO/RTO; nightly backups imply up to a day of loss.
For a consistent V1 pair, pause writes briefly while taking DB and volume snapshots
or use a coordinated snapshot procedure. Backups are not provided by FastAPI.

Example libpq commands with credentials held in a protected service/password file:

```sh
pg_dump --dbname=service=academy_backup --format=custom --file=academy.dump
# Snapshot/archive CONSENT_STORAGE_ROOT to restricted off-host storage in the same backup set.
pg_restore --dbname=service=academy_restore --no-owner --exit-on-error academy.dump
```

Restore into a newly provisioned empty recovery DB, not over live data. Stop writes,
restore the DB dump (which already contains schema), restore the matching consent
files to the configured root, set permissions, verify Alembic head and schema,
start API, check readiness and sample authenticated PDFs, then reopen traffic.
Do not run fresh bootstrap over a restored DB. Keep original backups until validation.
Use the same PostgreSQL major/tool compatibility and validate this on deployment.

## Auth, HTTPS and frontend operation

JWT verification allows HS256 only and requires `sub` plus finite `exp`; malformed
or expired tokens return 401. Every protected request checks the current admin row
and active status. Login uses generic rejection messages and bcrypt hashes.
Logout clears local storage; central expiry handling redirects appropriately.
localStorage bearer tokens remain exposed to same-origin XSS; keep third-party
scripts controlled, deploy a tested CSP/security headers and do not serve untrusted
content on the Admin origin. Logout does not revoke a stolen token server-side;
deactivate an admin or rotate the signing secret for emergency invalidation.

HTTPS termination, valid certificates, explicit CORS and a public webhook route are
mandatory. CORS is not authentication and does not block non-browser clients.
`TRUSTED_HOSTS` is optional when a proxy validates Host; otherwise configure exact
API hostnames (without scheme/path) including legitimate health-probe hostnames.
No HTTPS redirects are inferred from untrusted forwarded headers.

Proxy/platform **must configure login rate limiting** for both `/api/v1/auth/login`
and `/api/v1/auth/token`, e.g. a small per-IP burst and escalating delay, with a
policy accommodating shared office IPs. Add connection/body/time limits as well.
Do not apply the login quota to Razorpay webhook retries. There is no distributed
application limiter in V1. Restrict admin access by network where operationally useful.

Set upload request limits to the PDF maximum plus multipart overhead. Apply much
smaller appropriate limits to login/JSON routes and bound webhook bodies. Do not
cache authenticated APIs. Ensure proxy buffering/timeouts suit PDF uploads.

Serve hashed `dist/assets` with long immutable caching and `index.html` with
revalidation. The app assumes root hosting. SPA routes must fall back to `index.html`
(for Nginx static frontend: `try_files $uri $uri/ /index.html;`); missing API routes
must remain API errors and never fall back to HTML. Refresh a real Admin detail URL
after deployment. The configured build passed locally; no production host exists
in this review, so actual proxy fallback/direct refresh is a deployment smoke gate.

API client catches network rejection with an understandable Academy connection
message and supports FastAPI validation arrays. Existing UX error/loading recovery
was preserved. A network connection that never settles still relies on browser and
proxy timeouts; no offline/reconciliation system was added. Validation behavior was
not globally rewritten; do not log request bodies or validation payloads.

## Razorpay and webhook operation

Manual-only production may leave all three gateway variables empty; calls then fail
clearly and signatures cannot pass. If gateway is enabled, configure all three.
Staging uses its own test account/secrets. Production rejects configured test key IDs.
A live prefix is a sanity check, not evidence credentials are valid or an account
is approved. Confirm mode/account in the Razorpay dashboard.

Configure `https://API-HOST/api/v1/webhooks/razorpay` (adapt API prefix) with
`payment_link.paid` enabled, using a separate webhook secret. Preserve raw body and
`X-Razorpay-Signature` through the proxy; the route intentionally has no Admin bearer
requirement. HMAC-SHA256 comparison happens before JSON parsing and mutations.
Signed malformed structures are rejected. Accepted payment transitions require a
gateway-source row, integer paise matching the stored Decimal amount, INR, a valid
payment ID and matching known link/payment identifiers. Existing enrollment/payment
locks and course duplicate guards remain in force. Same-receipt replay is idempotent.

`payment.captured` with a stored payment-link ID is acknowledged as ignored: its
order ID belongs to a different namespace and cannot replace link verification.
Use `payment_link.paid` as the canonical event. Captured legacy/order references can
still process when compatible with the stored identifier. Unknown events are ignored.
An unknown link outcome with no saved gateway ID can be recovered from the signed
event's internal `notes.payment_id`. Existing other-paid-course conflicts remain 409
for operator reconciliation, rather than recording a second paid course obligation.

No live money moved. Unit tests use signed synthetic payloads and mocked SDK calls.
Before activating production collections, verify dashboard configuration, staging
test delivery/replay/rejection, receipt/account matching, and public endpoint routing.

For ambiguous link creation or delayed webhook: **Refresh Payments**, allow delivery,
inspect webhook logs/dashboard, and use **Retrieve Existing Link** when an ID is
known. Refresh reads local state, not settlement directly. Do not collect a second
payment or casually mark a pending gateway record failed. Follow the controlled
recovery procedure in [payment operations](academy-v1-payment-operations.md).
There is no automatic settlement polling/reconciliation or real-time notification.

## Startup, health, logging and dependencies

Staging/production fail on invalid Settings; startup also requires existing readable/
writable consent storage. Startup does not prove mount persistence, migration head,
or gateway connectivity; the deployment sequence must establish those separately.
`/api/v1/health` is process liveness. `/api/v1/ready` runs `SELECT 1`, returns ready
on DB connectivity or safe 503 on failure, with no connection details or mutation.
Monitor both; readiness alone is not a schema or external-provider check.

Standard logs identify startup/shutdown, rejected login (without email/password),
webhook HTTP rejection status, gateway failure type/payment UUID, and unexpected
errors by exception class and stack locations. Server-error responses are generic
JSON and retain CORS headers. Exception messages, SQL parameter values, request
bodies, bearer tokens and PDFs are intentionally excluded from application logs.
FastAPI debug remains false. Capture operator migration output securely and stop on
nonzero exit; restrict Uvicorn/proxy logs and never configure Authorization/body
logging. Operational log rotation/retention/alerting is a deployment responsibility.

Dependency baseline:

- `npm audit`: zero vulnerabilities (71 dependency entries in audit metadata).
- Backend `pip check`: no broken requirements. `pip-audit` is not installed; no
  new audit tool was introduced. This is a targeted advisory review, not an exhaustive
  transitive security scan.
- FastAPI 0.115.0 -> 0.141.1 allows the patched Starlette 1.3.1; the Starlette major
  change is deliberate security remediation tested with the application, not a
  blind framework rewrite. [Starlette form-limit advisory](https://github.com/Kludex/starlette/security/advisories/GHSA-82w8-qh3p-5jfq).
- python-multipart manifest 0.0.20 -> 0.0.32 (local installation already had 0.0.32),
  above the quadratic parser fix at 0.0.30. [Multipart advisory](https://github.com/Kludex/python-multipart/security/advisories/GHSA-5rvq-cxj2-64vf).
- python-jose 3.3.0 -> 3.5.0, incorporating 3.4.0 security fixes; HS256-only usage
  narrows the application's exposure, but retaining the vulnerable pin was unnecessary.
  [Maintainer releases](https://github.com/mpdavis/python-jose/releases).
- httpx, SQLModel, SQLAlchemy and setuptools now have tested exact pins; pytest CI
  uses 9.1.1. Transitives are not a complete hash-locked environment. Preserve the
  resolved deployment artifact and review security updates regularly.
- Accepted warnings: legacy UTC-naive model defaults, deprecated Starlette httpx
  TestClient adapter and Razorpay's pkg_resources usage. setuptools remains pinned
  below removal for SDK compatibility. These are maintenance follow-ups, not proof
  of a security vulnerability; unrelated broad upgrades were deferred.

CI covers PRs/pushes to dev/main: backend pytest, frontend npm ci/lint/Node checks/
production build. No CD was added and hosted Actions were not dispatched. Test
conftest refuses production/staging OS or `.env` modes, replaces gateway/DB/storage
credentials with test values, and legacy modules now own isolated SQLite engines.
Consent upload tests use temporary roots. Run the separate PostgreSQL verifier only
in development with CREATEDB; it creates and drops only its generated test database.

`infra/docker-compose.yml` is **local development only**, not a production stack:
known dev password, published 5432, one persistent PG volume, no app/private-consent
deployment service. Do not deploy it unchanged. No production Dockerfile/CD platform
was introduced.

## Time, money and history

Model defaults use naive UTC convention; operational dates/evaluation milestones use
Asia/Kolkata and event/payment timestamps use UTC. Finance intentionally has UTC
period boundaries where defined and business-local daily views. No global timezone
migration was attempted. The one server-local `date.today()` in subscription creation
now derives Asia/Kolkata date, so server timezone does not change that billing day.
Configure PostgreSQL/runtime timezone UTC consistently because legacy timestamps lack
timezone metadata; browser presentation may use the admin's local timezone.

Product, enrollment, payment, evaluation fee, reward and finance calculations use
Decimal/SQL numeric. Enrollment fee snapshots product price; evaluation fee is a
server constant. New product/payment/reward inputs allow at most two decimal places,
and gateway requests reject fractional paise instead of truncating them. Existing
database amounts are not rewritten; inspect/resolve any legacy fractional amount
before collection. Frontend Number is presentation, never the authoritative payment
amount. No currency-generalization or accounting redesign was added.

No destructive Admin deletion action for students/payments/consents/evaluations/
rewards/attendance was found. Status/history are preserved. File cleanup only removes
a new failed upload's orphan. Formal retention/deletion policy is future work.
Floor workflow, recurring Academy billing, advanced audit logs and real-time updates
are outside Academy V1; existing generic subscription code was not expanded.

## Verification and final acceptance gate

Final command results are recorded below. Acceptance simulation
must cover the complete business flow with disposable staging/local records; do not
use live money. Reconfirm patched dependency artifacts and the intended API URL.

Before production release (separate from local simulation), supply the real domain,
secrets, storage, backup/restore evidence, HTTPS/proxy/rate limits, gateway delivery
evidence if enabled, and hosted smoke checks. No provider/account/volume was provisioned
by this task. Owner approval of the final business simulation remains required.

### Requested 45-point report

1. **Executive verdict:** ready for final simulation; production conditional on deployment prerequisites.
2. **Release blockers:** identified code blockers repaired; no known remaining code blocker in this review.
3. **Must configure:** production env/secrets, PostgreSQL, persistent private storage, paired backup/restore, HTTPS/CORS/SPA/proxy, login limits, monitoring, gateway if enabled.
4. **Should fix:** targeted items above repaired locally; maintenance deprecations deferred.
5. **Accepted limitations:** one instance, localStorage, manual reconciliation, basic logs, derived filtering; no Floor/recurring Academy/new features.
6. **Environment inventory:** exact table above, including runtime/container inputs.
7. **Secrets:** tracked/current/history checks above; no real values reported; dev Compose password never suitable for production.
8. **CORS:** explicit comma-separated production HTTPS origins enforced; allow/reject regression tests.
9. **Auth/JWT:** HS256, required exp/sub, bounded expiry, inactive-admin checks, malformed tokens 401; no auth redesign.
10. **Admin bootstrap:** migration-dependent interactive CLI, no schema creation, hashed credentials, duplicate/invalid input failures.
11. **Existing DB:** current/upgrade/head passed, unchanged schema.
12. **Fresh DB:** 16 matching tables, admin verified, populated-bootstrap rejected, disposable DB removed.
13. **Engine/session:** single runtime engine, request sessions, pre-ping; normal pool defaults.
14. **Backups/recovery:** paired encrypted off-host backups, retention, pre-migration backup and restore drill required.
15. **Consent storage:** single-instance persistent private volume acceptable; not ephemeral/multi-instance local disks.
16. **Consent backup:** database alone insufficient; preserve keys in matching file backup.
17. **Private files:** authenticated retrieval, traversal protection, no public mount, private no-store response; legacy URLs require external access review.
18. **Razorpay config:** coherent triplet or manual-only; live prefix in production; actual account validity remains deployment verification.
19. **Webhook security:** raw signature, strict payload/payment checks, locking, idempotency and canonical payment-link event.
20. **Reconciliation:** local Refresh Payments plus webhook/dashboard/operator recovery; no automatic settlement polling.
21. **HTTPS/proxy:** required HTTPS, trusted forwarded sources, host filtering, restricted backend listener and request limits.
22. **Frontend:** production HTTPS API build passes; serve dist; no release Vite server.
23. **SPA fallback:** documented index fallback, preserving API errors; deployed direct-detail refresh remains smoke gate.
24. **Startup:** validates settings/storage, no migrations/seeding/reset, no debug/reload.
25. **Health:** liveness vs DB readiness separated; safe 503 tested.
26. **Logging:** safe events/type/locations; capture/rotate securely at deployment.
27. **Exceptions:** generic JSON500, safe gateway failures, no raw exception message exposure.
28. **Login limits:** proxy/platform must limit both auth endpoints; webhook retries separate.
29. **Dependencies:** npm audit zero; pip check clean; targeted patched backend advisories; no installed full backend audit tool.
30. **CI:** backend and frontend PR gates configured; hosted run not executed here.
31. **Test safety:** production/staging refusal, cleared external credentials, isolated DB engines/temp consent uploads.
32. **Docker:** development-only Compose, not production deployment infrastructure.
33. **Start commands:** backend supervisor/Uvicorn without reload; static frontend build commands above.
34. **Timezone:** UTC convention and Asia/Kolkata operations; removed server-local subscription date.
35. **Decimal:** authoritative Decimal, whole-paise input/gateway validation; historical amounts untouched.
36. **DB constraints:** attendance/consent/reward/opportunity uniqueness; application locks still required for course/stage rules.
37. **Documentation:** this production runbook; existing provisioning/payment recovery docs remain applicable.
38. **Backend tests:** 268 passed in the final full `pytest -q --tb=short` run; known deprecation warnings described above.
39. **Frontend lint:** passed.
40. **Frontend build:** passed with explicit HTTPS fixture; localhost production build rejected as intended; built JS contains the HTTPS prefix and no localhost API fallback; Node checks 4 passed.
41. **Migrations:** one head e12a4b6c8d90; existing and fresh PostgreSQL passed.
42. **Diff check:** passed (no whitespace errors).
43. **Git status:** 24 modified tracked files and 3 new files (test safety conftest, production regression tests, this report), on feature/admin-system-audit; no commit/push/merge. Root pytest cache is now ignored; no files were deleted to clean artifacts.
44. **Before simulation:** use dedicated development/staging data, configure real test gateway only if simulating its external delivery; no production rollout required for local business simulation.
45. **Ready for simulation:** yes, ready for the final business simulation; deployment gates remain separate.

The production-mode test collection check also refused to run before application
tests were imported. Windows sandbox restrictions initially blocked Node subprocesses;
the authorized rerun passed. Earlier backend runs exposed a legacy shared-engine
test-order issue and an assertion expecting the old gateway message; both were fixed
before final verification. No failing check is concealed by the final result.
