> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Backend domain reconciliation audit

**Audit date:** 2026-09-07; Batch 4B implementation update: 2026-09-10

**Implementation branch:** `feat/backend-lab-foundation`

**Batch 4A starting revision:** `origin/dev` at `381b7686ed130bae2ecbc6374e947b2018ce24f9`

**Scope:** this document began as an evidence-and-design audit. Batch 4A implemented the Lab eligibility foundation. Batch 4B adds Lab-only verified consent, trusted purpose-aware billing orders, manual/Razorpay settlement, immutable paid periods, renewal, expiry reconciliation, and cancellation at period end while keeping evaluation, reward, provider-account and Desk workflows disconnected. The 2026-09-07 correction removing all Academy/Lab payout-milestone and student-reward concepts remains the latest business source of truth and supersedes the original brief wherever they conflict.

> **Phase 2 update (2026-09-26):** statements below that there is no identity
> model or roles are historical. `UserAccount` is now the canonical identity
> ([identity-and-authentication.md](../identity-and-authentication.md)) and the
> legacy `Student` is an Academy-domain participant record optionally linked to
> it through `student.user_id`
> ([identity-product-participant-boundary.md](../identity-product-participant-boundary.md)).

## 1. Executive summary

The released backend is a single FastAPI/SQLModel application backed by PostgreSQL in staging/production and isolated SQLite in its regular test suite. Its admissions foundation is already close to the approved model: a public enquiry creates only a `Lead`; staff creates or converts a `Student`; `Product.price` and `Enrollment.fee_amount` respectively hold the current price and the agreed price snapshot; and monthly products can use `Enrollment` plus `Subscription` plus `Payment`.

The evaluation/reward model is not isolated. It crosses models, enums, services, payment logic, product/cohort editing guards, completion rules, dashboard and finance queries, API schemas/routes, tests, architecture documents, and a complete admin evaluation workspace. The active model sells one INR 15,000 evaluation opportunity per Academy month, advances a WOLVS-controlled PRE/FINAL cycle, permits Academy completion after a passed cycle plus reward disbursement, and represents a reward as provider money received by WOLVSTREET, split between a default INR 50,000 student amount and a retained amount. Those semantics directly contradict the approved target.

The safest path is additive and staged. First implement `AdmissionAppointment`, then add versioned consent/document records and introduce `ProductType.LAB` with explicit eligibility and purpose-aware monthly billing. After those foundations exist, disable and retire the old evaluation and Academy reward runtimes, reconcile core Academy completion/shared finance, and clarify unified Admin module boundaries. Existing migrations and historical rows must remain intact until deployed data has been inventoried.

Key conclusions:

- Existing `Product`/`Enrollment`/`Subscription` are reusable for Lab, but they need a `LAB` product type, Academy eligibility enforcement, cycle-specific payment purpose, safer subscription state transitions, and idempotent billing-period records. A bare payment tied only to an enrollment is too ambiguous for recurring billing.
- Use `AdmissionAppointment` as a dedicated append-oriented scheduling record. A reschedule closes the old row as `RESCHEDULED` and creates a replacement linked by `rescheduled_from_id`; this preserves operational history.
- Replace the overloaded `LegalConsent` concept over time with `LegalDocumentTemplate`, `ConsentRecord`, immutable `ConsentArtifact`, and `ConsentAuditEvent`. Keep the current local/private PDF route as a compatibility adapter during migration.
- Third-party funded-account activity is outside the WOLVS backend. Do not add provider/account identifiers, payout claims, payout evidence, payout amounts/statuses, profit sharing, student reward eligibility, approvals, or disbursements.
- Do not evolve or repurpose the Academy `Reward` model. Preserve it as explicitly deprecated historical data until archival and accounting review permit removal. Future Desk compensation needs a separate employment/performance-incentive domain.
- The merged public and admin frontend still contains obsolete evaluation/student-reward contracts. This RFC inventories them for a separate frontend correction; their wording is not backend source of truth.

## 2. Verified current architecture

### Runtime and structure

- Python 3.12.10.
- FastAPI 0.141.1, Starlette 1.3.1, SQLModel 0.0.33, SQLAlchemy 2.0.52, Pydantic 2.9.2, psycopg 3.3.4, Alembic 1.13.3, Razorpay 2.0.1, pytest 9.1.1.
- `backend/app/main.py` constructs one FastAPI application and mounts all routers under `/api/v1`.
- `backend/app/core/deps.py` creates one SQLAlchemy engine from `DATABASE_URL` and supplies request sessions. There is no repository layer; route handlers and services query SQLModel directly. `backend/app/repositories/README.md` is only a placeholder.
- Admin authentication is password plus JWT bearer. `AdminUser` has only `is_active`; there are no roles or granular permissions. There is deliberately no public signup and no student identity model.
- Staging/production configuration requires a psycopg PostgreSQL URL, strong JWT secret, explicit HTTPS CORS origins, absolute persistent consent storage, and coherent Razorpay credentials. URLs and secrets were not read or recorded for this audit.
- Consent files are stored outside the database beneath a configured private filesystem root. Metadata is stored in `legalconsent`; authenticated retrieval streams the file with `nosniff`, private/no-store caching, and a sanitized filename.
- Razorpay uses payment links, not automatic subscriptions. Signed webhooks transition internal `Payment` rows.

### Test database strategy

`backend/tests/conftest.py` refuses to run if either the process or backend `.env` says staging/production, then forces `ENVIRONMENT=test`, `DATABASE_URL=sqlite://`, placeholder JWT/webhook secrets, empty gateway credentials, and a test consent root. Most modules create isolated SQLite engines and override `get_session`. SQLite proves application behavior and uniqueness but not PostgreSQL row-lock semantics. The documented PostgreSQL verifier creates a generated disposable database and requires `CREATEDB`; it was not run because the regular suite established the safe baseline and no migration was applied.

The first sandboxed run reached the whole suite but Windows denied temporary consent directories: 243 passed, 12 failed, and 27 errors. The unchanged documented rerun with normal workspace filesystem access passed. This is the same sandbox limitation recorded in existing release documentation, not a backend regression.

### Baseline result

```text
268 passed, 1056 warnings in 58.37s
0 failed, 0 errors, 0 skipped
```

Warnings:

- Starlette deprecates using `httpx` through `starlette.testclient` in favor of `httpx2`.
- Razorpay imports deprecated `pkg_resources`; the warning notes its planned removal.
- Most warnings are `datetime.utcnow()` deprecations emitted by SQLModel/Pydantic defaults and two dashboard call sites.
- One test reaches Starlette's deprecated `HTTP_413_REQUEST_ENTITY_TOO_LARGE` alias.

#### Exact warning inventory and risk ranking

The passing baseline's warnings summary was reconciled to all **1,056** emitted warnings. Counts below are occurrences, not distinct source lines. “Application-rooted” means the warning is emitted through a dependency frame but is caused by a callable or constant selected in this repository.

| Count | Warning category and message family | Reported origin | Ownership | Rank | Upgrade/failure risk |
|---:|---|---|---|---|---|
| 1,039 | `DeprecationWarning`: `datetime.datetime.utcnow()` is deprecated; use timezone-aware UTC | `.venv/Lib/site-packages/pydantic/fields.py:568` while invoking model `default_factory` | Application-rooted: nine model timestamp factories | **Immediate** | Python has scheduled `utcnow()` for removal; a future Python runtime can turn construction of core rows into failure. Moving to aware UTC also affects PostgreSQL/SQLite serialization and comparisons, so it needs deliberate compatibility tests rather than suppression. |
| 13 | Same `datetime.utcnow()` deprecation | `backend/app/api/routes/admin.py:212` | Application code | **Immediate** | Direct runtime call in dashboard month-bound calculation; future Python removal becomes a request failure. The 13 occurrences are 12 dashboard-summary cases plus one evaluation-opportunity case. |
| 1 | Same `datetime.utcnow()` deprecation | `backend/tests/test_dashboard_summary.py:151` | Test code | **Near-term** | Future Python removal breaks the test; update alongside production timestamp work. |
| 1 | `StarletteDeprecationWarning`: `HTTP_413_REQUEST_ENTITY_TOO_LARGE` is deprecated in favor of `HTTP_413_CONTENT_TOO_LARGE` | `.venv/Lib/site-packages/anyio/_backends/_asyncio.py:1033` | Application-rooted: `app/api/routes/consents.py` selects the old Starlette/FastAPI constant | **Near-term** | A later Starlette/FastAPI release may remove the alias and break import or oversized-upload handling. |
| 1 | `StarletteDeprecationWarning`: using `httpx` with `starlette.testclient` is deprecated; install/use `httpx2` | `.venv/Lib/site-packages/fastapi/testclient.py:1` | Third-party test-stack compatibility | **Near-term** | Future FastAPI/Starlette/httpx combinations may remove this compatibility path and prevent test collection/client construction. Resolve through a separately tested dependency upgrade, not a warning filter. |
| 1 | `UserWarning`: Razorpay imports deprecated `pkg_resources`; removal was announced as early as 2025-11-30 | `.venv/Lib/site-packages/razorpay/client.py:4` | Third-party dependency noise | **Near-term** | A setuptools upgrade/removal of `pkg_resources` could make Razorpay import fail. Prefer an upstream Razorpay release that removes the import; do not patch vendored code or hide the warning. |
| **1,056** | **Total** |  |  |  | **No SQLAlchemy-, SQLModel-, or pytest-originated deprecation warning appeared independently in this baseline.** |

The 1,039 Pydantic-emitted occurrences are distributed by test module as follows, which confirms they are repeated calls to application model defaults rather than 1,039 separate defects: Academy operations 67; auth 5; consent documents 54; dashboard operations 35; dashboard summary 41; enrollment management 140; evaluation opportunities 78; evaluations 61; finance 48; leads 30; operations 63; production readiness 78; products 25; release repairs 185; subscriptions 129.

The timestamp warning originates from these application model factories: `AdminUser.created_at`, `Student.created_at`, `Enrollment.enrolled_at`, `Lead.created_at`, `LegalConsent.signed_at`, `EvaluationCycle.created_at`, `AcademySession.created_at`, `Attendance.recorded_at`, and `Subscription.started_at`. The direct dashboard call and one test call are separate groups above. SQLModel/Pydantic currently invoke the factories successfully, but Python—not Pydantic—is deprecating the callable. A Pydantic/SQLModel/SQLAlchemy upgrade may expose timezone-naive versus timezone-aware incompatibilities even before Python removes it.

No warning is ranked “ignorable dependency noise” without follow-up. The two third-party warnings occur only once and do not invalidate this baseline, but both describe compatibility paths with a credible removal risk and therefore remain near-term tracked work.

**Recommended separate warning-cleanup task:** do not mix it with domain reconciliation. In one focused PR, (1) document the timestamp storage contract and inspect PostgreSQL column timezone behavior; (2) replace application/test `utcnow` callables with a shared aware-UTC factory and test SQLite/PostgreSQL serialization, month bounds and comparisons; (3) replace the 413 alias; (4) test a compatible FastAPI/Starlette HTTP client migration; and (5) evaluate an upstream Razorpay/setuptools-compatible release. Run the entire suite with warnings visible and add targeted regressions. Do **not** add global warning suppression or loosen warning filters. Dependency-only warnings may remain temporarily only with a tracked version/owner and upgrade test.

Frontend tests were not run: this task changes no frontend behavior, and frontend source was inspected only to verify API consumers and lead/career contracts.

### Alembic status

`alembic heads --verbose` reports exactly one head: `e12a4b6c8d90`. Offline history is linear:

```text
f38950098cb3 (base; empty historical root)
  -> ace43ae7ce2c evaluation cycles and retry flow
  -> ee3f6002202e evaluation retry payments
  -> aa8f13f9f3d7 retry-payment currency
  -> b7c4d2e91a6f lead CRM statuses
  -> d4e8a2c71b90 one consent type per enrollment
  -> c6a9d0f47e21 Academy sessions and attendance
  -> 9f2c4b7a1d30 private consent storage metadata
  -> e12a4b6c8d90 evaluation opportunities (frozen bootstrap snapshot)
  -> f2a7c9d4e681 admission appointments (current head)
```

The root migration deliberately contains no DDL. `backend/alembic/bootstrap_e12a4b6c8d90.sql` is the frozen PostgreSQL bootstrap snapshot used for an empty database; the provisioning script applies it and then runs later linear migrations to the current head before checking model drift. Existing databases use the revision chain. Released files must not be edited. One docstring in `ace43ae7ce2c` says an obsolete parent, but executable `down_revision` correctly points to `f38950098cb3`; do not “repair” released history.

Upgrade/downgrade observations:

- Most upgrades are additive, but `ace43ae7ce2c` rewired reward/attempt foreign keys and its downgrade assumes values that cannot be reconstructed safely.
- PostgreSQL enum additions for lead statuses are performed with `ALTER TYPE ... ADD VALUE IF NOT EXISTS`; downgrade intentionally leaves labels in place.
- `e12a4b6c8d90` preserves unmapped history as nullable opportunity numbers and refuses a lossy downgrade if new-style payments have no legacy retry source.
- No migration command was run against the configured database.

## 3. Current business model versus target

| Area | Current verified behavior | Approved target | Classification |
|---|---|---|---|
| Public enquiry | `POST /leads` creates a lead only | Same; staff schedules offline appointment | Still valid; add appointments |
| Student creation | Admin create or lead conversion; conversion does not enroll | Staff creates after counselling/outcome | Mostly valid; conversion should be appointment/outcome aware |
| Academy price | `Product.price`; `Enrollment.fee_amount` snapshots it | Configurable full three-month fee | Still valid |
| Academy payment | One course obligation; manual or Razorpay link; payment can activate enrollment | Centre-led payment, no public checkout required | Reusable; gateway optional and consent ordering needs policy |
| Evaluation | Each Academy month opens a separately paid INR 15,000 WOLVS evaluation, PRE then FINAL | Student independently buys any third-party evaluation | Obsolete, cross-cutting |
| Completion | Normal by cohort end or early after passed cycle and disbursed reward | Academy is a three-month course; no evaluation-driven early completion | Must modify |
| Lab | Generic monthly `WOLVS_FLOOR` model only | Separate INR 4,999/month product for active/graduated Academy students | Reuse generic core with `LAB` and eligibility |
| Provider account | Attempt stores provider and account size; WOLVS controls phase progression | All student third-party provider/account/payout activity remains outside WOLVS backend | Retire; do not replace with evidence records |
| Reward | PRE+FINAL pass; default INR 50,000; received, retained, paid-to-student | No Academy/Lab student reward domain | Preserve legacy history, then retire; never repurpose for Desk |
| Consent | One row/type/enrollment; URL or uploaded PDF immediately counts as signed | Versioned requirement, immutable artifact, staff verification and audit | Legacy retained; phased replacement |
| Careers | Generic lead with message prefix | Same for now | Still valid; later bounded domain |
| Desk | No backend model | Future internal proprietary operation | Correctly outside scope |
| Student auth | None | Future invite-only identity separate from `Student` | Correctly outside scope |

## 4. Current data model

SQLModel derives table names by lower-casing class names unless explicitly set. No foreign key declares `ON DELETE`, no ORM relationship/cascade is configured, and no model has an `updated_at` column. Therefore deletes are restrictive/default database behavior and application code uses explicit queries.

| Model / table | Keys, constraints, indexes | Fields, nullability, defaults, timestamps | API/services/tests/migrations |
|---|---|---|---|
| `AdminUser` / `adminuser` | UUID PK; unique indexed `email` | required email/hash/full_name; `is_active=true`; `created_at=datetime.utcnow` | auth dependency and login/me; auth/readiness tests; frozen bootstrap |
| `Lead` / `lead` | UUID PK; indexed non-unique email | required identity/contact; nullable `interested_in ProductType`, message; `status=NEW`; created_at | public create, admin list/status/convert; leads tests; initial snapshot + `b7...` enum expansion |
| `Student` / `student` | UUID PK; unique indexed email | required full_name/email/phone; created_at | admin CRUD-lite, lead conversion, most domains/tests; snapshot |
| `Cohort` / `cohort` | UUID PK | name/city/start/end required; capacity nullable | cohort, enrollment, lifecycle and Academy operations APIs; snapshot |
| `Product` / `product` | UUID PK | name; `ProductType`; Decimal price; `BillingCycle`; nullable duration; active=true | catalog, enrollment fee snapshot, lifecycle and subscription decisions; snapshot |
| `Enrollment` / `enrollment` | UUID PK; indexed FKs to student/product/cohort (cohort nullable) | status=PENDING; required fee_amount; enrolled_at | central aggregate for consent/payment/subscription/evaluation/attendance; snapshot |
| `LegalConsent` / `legalconsent` | UUID PK; enrollment FK/index; unique `(enrollment_id, document_type)`; storage key unique | type; legacy URL nullable; storage metadata nullable; signed_at defaults immediately; IP nullable | consent completeness gate, upload/download; `d4...`, `9f...`; consent/payment tests |
| `Payment` / `payment` | UUID PK; enrollment FK/index; no unique purpose/period/reference constraint | amount; currency INR; status PENDING; source MANUAL; gateway refs nullable; consent_warning=false; paid_at nullable | course and monthly payments, Finance/Dashboard, webhook; snapshot and many tests |
| `Subscription` / `subscription` | UUID PK; unique indexed enrollment FK | status ACTIVE; started_at; required next_billing_date | generic monthly enrollment; subscription service/API/Finance; snapshot |
| `EvaluationCycle` / `evaluationcycle` | UUID PK; enrollment FK/index; self retry FK/index; unique index `(enrollment_id, opportunity_number)` for non-null values | nullable opportunity, required cycle_number, created_at | lifecycle/routes/product/cohort guards/completion; `ace...`, `e12...` |
| `EvaluationAttempt` / `evaluationattempt` | UUID PK; cycle and enrollment FKs/indexes; no DB unique phase/cycle constraint | required phase; status NOT_STARTED; nullable provider/account size/times/notes | PRE/FINAL state machine and reward qualification; snapshot + `ace...` |
| `EvaluationRetryPayment` / `evaluationretrypayment` | UUID PK; enrollment and nullable retry-cycle FKs/indexes; unique `(enrollment_id, opportunity_number)` | amount defaults imported INR 15,000; currency INR; own status enum; source/gateway fields; paid_at | separate evaluation charge and lifecycle; `ee...`, `aa...`, `e12...` |
| `Reward` / `reward` | UUID PK; unique indexed cycle FK | student amount defaults INR 50,000; retained amount required; received/paid timestamps nullable | reward routes, lifecycle, Finance/Dashboard, early completion; snapshot + `ace...` |
| `AcademySession` / `academysession` | UUID PK; cohort FK/index; session_date index | title/date/times/status/notes; created_at | Academy operations and dashboard; `c6...` |
| `Attendance` / `attendance` | UUID PK; session and enrollment FKs/indexes; unique pair | status, optional checked-in/notes, recorded_at | Academy operations; `c6...` |

There is no invoice/order, billable-purpose, webhook-event, audit-event, appointment, centre, or student-auth table. Razorpay IDs live directly on `Payment`; webhook replay is inferred from payment state rather than recorded as an event ledger. The absence of payout-claim/evidence entities is correct under the revised model.

### Current ER diagram

```mermaid
erDiagram
  ADMINUSER
  LEAD
  STUDENT ||--o{ ENROLLMENT : has
  PRODUCT ||--o{ ENROLLMENT : selected_for
  COHORT o|--o{ ENROLLMENT : groups
  COHORT ||--o{ ACADEMYSESSION : schedules
  ACADEMYSESSION ||--o{ ATTENDANCE : records
  ENROLLMENT ||--o{ ATTENDANCE : receives
  ENROLLMENT ||--o{ LEGALCONSENT : requires
  ENROLLMENT ||--o{ PAYMENT : pays
  ENROLLMENT ||--o| SUBSCRIPTION : may_have
  ENROLLMENT ||--o{ EVALUATIONCYCLE : legacy_runs
  EVALUATIONCYCLE o|--o{ EVALUATIONCYCLE : retry_of
  ENROLLMENT ||--o{ EVALUATIONRETRYPAYMENT : legacy_fees
  EVALUATIONCYCLE o|--o{ EVALUATIONRETRYPAYMENT : retry_source
  EVALUATIONCYCLE ||--o{ EVALUATIONATTEMPT : contains
  ENROLLMENT ||--o{ EVALUATIONATTEMPT : duplicates_scope
  EVALUATIONCYCLE ||--o| REWARD : qualifies
```

## 5. Legacy reference inventory

| Reference | Verified locations/dependencies | Classification / action |
|---|---|---|
| `EvaluationCycle`, `EvaluationAttempt`, phases/status | `models/academy_flow.py`, `models/enums.py`, evaluation schemas/routes/service, reward routes, workspace completion/registry, product/cohort update guards, Finance/Dashboard, model exports, migrations, seeds, extensive tests, admin evaluation frontend | Legacy but temporarily retained; stop new writes only after target workflow exists; remove later |
| PRE/FINAL sequencing | evaluation route validates first PRE, FINAL only after PRE passed, immutable terminal attempts | Safe to remove from active behavior later; preserve history |
| INR 15,000 fee | `core/evaluation_policy.py`, retry-payment model default, lifecycle response, evaluation creation, tests/docs/frontend display | Needs modification; no target equivalent. Historical amounts remain |
| Month opportunities | `evaluation_lifecycle.py` derives cohort start + product duration, `e12...` fields/indexes, APIs/UI/tests | Obsolete; requires retirement, not translation |
| Retry payment | separate model/table, deprecated and current routes, Finance/Dashboard revenue, lifecycle | Legacy retained; payment history may be real and requires deployed-data decision |
| Early completion | lifecycle eligibility = passed PRE+FINAL plus disbursed reward; completion endpoint; registry/dashboard/frontend/tests | Must be removed from active Academy completion; historical display may remain |
| `Reward` default 50,000 | model, schema optional input, tests/seeds/UI | Obsolete; preserve legacy rows, stop writes, retire later |
| received/retained/disbursed | reward model/routes/schemas, Finance rows/summary, lifecycle reward states, Dashboard, frontend | Historical-only; preserve exact facts without translating them into any current domain |
| Consent requirements | current set is Enrollment Agreement, Risk Disclosure, and Programme Policies & Code of Conduct; payment gates, enrollment activation, uploads, tests/UI | `EVALUATION_TERMS` is historical-only and does not satisfy current readiness; all historical evidence remains preserved |
| `Subscription` | monthly product APIs/service, Payments/webhook, Finance, tests | Still valid foundation; tighten billing purpose and membership rules |
| `ProductType.ACADEMY` | admission/course/lifecycle guards, seeds, UI | Still valid |
| `ProductType.WOLVS_FLOOR` | model/schema, generic monthly tests, frontend lead interest | Legacy/planned product marker; retain for future Floor, do not reuse as Lab |
| Lead source/category | only nullable `interested_in ProductType`; career/lab classification encoded by message prefixes in frontend `publicLeadContext` | Valid short-term, but reporting is brittle; classification enum is a later tiny additive option |
| Appointment | only `LeadStatus.VISIT_SCHEDULED`; no date, assignee, outcome, location or history | Missing; first implementation batch |
| Payment source/status | generic source enum but only enrollment FK; ordinary and subscription cycles share table | Reusable but ambiguous; add purpose/order or invoice before Lab billing |
| Razorpay links/webhook | gateway route, subscription route, core client, webhook; no event table | Still usable; improve event audit/idempotency before production recurring scale |
| Enrollment activation/completion | paid manual/webhook activates pending; generic status patch; evaluation workspace completion | Activation must be reconciled with verified consent/enrollment workflow; remove evaluation completion dependency |

The legacy behavior is **cross-cutting**. A simple route removal would leave financial totals, completion eligibility, product/cohort mutation rules, response contracts, and UI assumptions inconsistent.

### Frontend correction inventory

The approved model has **no WOLVS student payout verification or Academy/Lab student reward**. No frontend file is changed in this audit, but the following occurrences require a dedicated follow-up:

| Frontend location | Obsolete content to remove or rewrite |
|---|---|
| `frontend/src/pages/public/academyContent.js:10-12` | Separate WOLVS reward FAQ, qualifying payout milestone, result/payout verification |
| `frontend/src/pages/public/Academy.jsx:15,42-47` | “Conditional / Verified” journey step, separate Academy reward section, milestone/verification/ineligibility copy |
| `frontend/src/pages/public/labContent.js:21,23,30-31` | Conditional reward review service, `labReward`, and reward FAQ references |
| `frontend/src/pages/public/Lab.jsx:4,17-18` | `labReward` import, reward guarantee wording, and separate WOLVS reward section |
| `frontend/src/pages/public/faqContent.js:19,28` | Academy/rewards group label and student reward guarantee wording |
| `frontend/src/pages/public/legalContent.js:16,29,31,44,60` | Reward/payout verification terms, privacy collection/use of evaluation/reward records, refund and risk wording tied to hoped-for rewards |

Statements that students independently choose/pay providers, control their accounts/trades, and receive provider payouts directly may remain as educational/legal boundary copy, but must not imply WOLVS records or verifies that activity. Career/Desk candidate experience references in `careersContent.js` concern future employment screening, not Academy/Lab student verification, and should be reviewed with the future Desk/careers scope rather than mapped to the legacy Reward model.

The active admin frontend also depends on the obsolete backend: `frontend/src/api/evaluations.js`; evaluation/reward routes in `app/App.jsx` and `auth/returnDestination.js`; Finance and Sidebar reward navigation; `StudentEnrollmentWorkspace.jsx`; `Cohorts.jsx`; `Dashboard.jsx`; `evaluationFormat.js`; `EvaluationLifecycle.jsx`; `Evaluations.jsx`; and Finance Overview/Payments/Rewards pages. These require staged deprecation alongside backend compatibility reads.

## 6. Verified endpoint inventory

All routes have `/api/v1`. “Admin” means bearer JWT through `get_current_admin`; “public” means no JWT. Request/response names are the concrete Pydantic schemas where present. “UI” refers to repository frontend usage.

### Admissions, catalog, Academy operations, auth

| Method and route | Auth; request -> response | Rule/dependency | UI / disposition |
|---|---|---|---|
| POST `/leads` | Public; `LeadCreateRequest` -> `LeadResponse` | Creates lead only | Public forms; valid |
| GET `/leads` | Admin; none -> list `LeadResponse` | Newest first | Leads UI; valid |
| PATCH `/leads/{id}/status` | Admin; `LeadStatusUpdateRequest` -> `LeadResponse` | Cannot set/undo converted | Leads UI; valid; appointment statuses later derived, not hand-maintained |
| POST `/leads/{id}/convert` | Admin; none -> `StudentResponse` | locks lead, unique student email, no enrollment | Leads UI; valid but later appointment-aware command |
| POST/GET `/students` | Admin; `StudentCreateRequest` / none -> student/list | unique email | Used; valid |
| GET `/students/{id}` | Admin; none -> student | lookup | Used; valid |
| POST/GET `/products` | Admin; product create / none -> product/list | generic catalog | Used; add LAB safely |
| GET/PATCH `/products/{id}` | Admin; none/update -> product | Academy duration/billing changes consult legacy evaluation rows | Used; valid core, remove legacy guard dependency later |
| GET `/products/management/summaries`, `/products/{id}/summary` | Admin -> counts | enrollment counts | Used; valid |
| POST/GET `/cohorts`, GET/PATCH `/cohorts/{id}` | Admin; cohort schemas | date/capacity guards; edits consult enrollments and legacy milestones | Used; valid core |
| GET `/cohorts/management/summaries`, `/cohorts/{id}/summary` | Admin -> counts | enrollment/capacity | Used; valid |
| POST `/enrollments` | Admin; `EnrollmentCreateRequest` -> `EnrollmentResponse` | active product; price snapshot; Academy cohort/config rules; duplicate checks | Used; retain, add Lab eligibility service |
| GET `/enrollments`, `/enrollments/{id}`, `/enrollments/management` | Admin -> enrollment/detail rows | joins consent/payment progress | Used; consent projection changes later |
| PATCH `/enrollments/{id}/status` | Admin; status update -> enrollment | guarded but general state mutation | Existing management; replace sensitive transitions with commands over time |
| Academy session/attendance routes | Admin; Academy operation schemas | session dates/rosters/attendance | Used; unaffected |
| POST `/auth/login`, POST `/auth/token` | Public credential exchange -> token | Admin only | login uses `/login`; valid |
| GET `/auth/me` | Admin -> profile | active admin | Used; valid; roles later |
| GET `/admin/dashboard/summary`, `/admin/dashboard/operations` | Admin -> dashboard schemas | includes evaluation/reward metrics | Used; must replace legacy metrics |

### Consent, payments, subscriptions

| Method and route | Auth; request -> response | Current rule | UI / disposition |
|---|---|---|---|
| POST `/enrollments/{id}/consents` | Admin; URL-based create -> consent | Deprecated; row immediately counts signed | UI still exposes API function; deprecate fully after artifact backfill |
| POST `/enrollments/{id}/consents/upload` | Admin; multipart PDF/type/IP -> consent | exact MIME plus `%PDF-`, max size, private key; immediately counts signed | Used; compatibility adapter into new record/artifact flow |
| GET `/enrollments/{id}/consents` | Admin -> list | newest signed first | Used; replace response with version/status projection |
| GET `/consents/{id}/document` | Admin -> private PDF stream | path-safe storage, auth, safe headers | Used; retain pattern with RBAC/audit |
| POST `/enrollments/{id}/payments` | Admin; amount/ref -> payment | exact enrollment fee; reuses pending manual row; Academy one-paid guard | Used; valid Academy base, introduce explicit purpose |
| GET `/enrollments/{id}/payments` | Admin -> payments | enrollment history | Used; valid with purpose exposed |
| PATCH `/payments/{id}/status` | Admin; status/ref -> payment | manual PAID requires all hard-coded consents; activates pending; advances monthly subscription | Used; split transition service by purpose |
| POST `/enrollments/{id}/payments/link` | Admin -> link | Academy consent gate, one obligation, creates internal row first | Used; optional for target Academy; make purpose/order explicit |
| POST `/enrollments/{id}/subscription` | Admin -> subscription | any MONTHLY product; no Academy eligibility | No direct frontend module; reusable but insufficient for Lab |
| GET `/enrollments/{id}/subscription` | Admin -> subscription | one/enrollment | Not directly used; retain |
| PATCH `/subscriptions/{id}/status` | Admin; arbitrary enum -> subscription | no transition matrix | Not directly used; replace with explicit commands/transition validation |
| POST `/subscriptions/{id}/generate-link` | Admin -> payment link | creates enrollment payment at current product price; description still “Guided Trading”; no period uniqueness | Not directly used; needs Lab/purpose/idempotency changes |
| POST `/webhooks/razorpay` | Signed public webhook -> dict | validates HMAC, structure, UUID, IDs, amount/currency; PAID replay returns already_processed | Gateway; retain and add event ledger |

### Evaluation, rewards and reporting

| Method and route | Auth; request -> response | Current rule | UI / disposition |
|---|---|---|---|
| GET `/enrollments/{id}/evaluation-lifecycle` | Admin -> `EvaluationLifecycle` | month schedule, INR 15k, PRE/FINAL, rewards, completion | Actively used; obsolete; deprecate then legacy read-only |
| POST `/enrollments/{id}/evaluation-opportunities/{n}/payment` | Admin -> retry payment | active Academy/month availability | Actively used; stop new writes |
| POST `/enrollments/{id}/evaluation-opportunities/{n}/cycle` | Admin -> cycle | requires paid milestone | Actively used; stop new writes |
| POST/GET `/enrollments/{id}/evaluation-cycles` | Admin -> cycle(s) | POST already deprecated compatibility route | Remove write later; retain historical read temporarily |
| POST/GET `/evaluation-cycles/{id}/evaluations` | Admin; attempt create -> attempts | PRE/FINAL sequence | Actively used; stop writes/read legacy |
| PATCH `/evaluations/{id}/status` | Admin; status/notes -> attempt | terminal immutability; WOLVS progression | Actively used; stop writes |
| POST `/evaluation-cycles/{id}/retry-payment` | Admin -> payment | deprecated | Remove after compatibility window |
| PATCH `/evaluation-payments/{id}/status` and deprecated `/evaluation-retry-payments/{id}/status` | Admin -> payment | manual legacy fee progression | Active current alias plus old alias; stop writes |
| POST/GET `/evaluation-cycles/{id}/reward` | Admin; reward amounts -> reward | passed PRE and FINAL; retained amount required; default student 50k | Actively used; disable POST, retain temporary legacy GET, then remove |
| PATCH `/rewards/{id}/disburse` | Admin -> reward | marks implicit receipt and disbursement; one-shot | Actively used; disable and retire, with no replacement in Academy/Lab |
| POST `/enrollments/{id}/complete` | Admin -> completion/lifecycle | early after reward disbursement or normal by end date | Actively used; remove early path; redesign Academy completion independently |
| GET `/admin/evaluations` | Admin -> registry | search/filter legacy workspace | Actively used; deprecate, retain temporary historical registry/export, then remove |
| GET `/admin/finance/summary`, `/payments`, `/subscriptions`, `/rewards` | Admin -> finance schemas | evaluation fees counted as revenue; reward retained/received states exposed | Used; payment/subscription remain, reward metrics must change |

Health/readiness, waitlist, operations list/summary and Academy attendance endpoints are valid but outside reconciliation except shared dashboard/navigation. There is no recruitment API. Career forms call public lead creation; `publicLeadContext` prefixes the message with the chosen role. There is no resume upload.

## 7. Payment-flow analysis

### Current lifecycle

1. Enrollment snapshots `Product.price` into `Enrollment.fee_amount`.
2. An admin creates a manual pending `Payment` or an Academy/subscription Razorpay link. The local row is committed before the remote link call.
3. Manual PAID checks hard-coded consent rows, records `paid_at`, activates a pending enrollment, and advances a monthly subscription.
4. Razorpay webhook verifies HMAC over raw body, allows `payment_link.paid` and `payment.captured`, validates internal UUID in notes, locks enrollment then payment, verifies source/IDs/amount/INR, and makes replay a no-op once paid.
5. A verified webhook can activate despite missing consent, setting `consent_warning=true`; manual payment cannot. This asymmetry is intentional recovery behavior in current code but needs an approved target policy.
6. Evaluation fees bypass `Payment` entirely through `EvaluationRetryPayment`; Finance/Dashboard explicitly union/count both tables.

Strengths are row locking on PostgreSQL, local-first payment references, HMAC verification, amount/currency checks, payment-state idempotency, paid-row immutability, and retaining failed/pending attempts. Gaps are no webhook event ID/body digest ledger, no general payment purpose, no invoice/order/billing period, nullable and non-unique gateway IDs, no explicit refund transaction/audit fields, and a subscription advancing after **any** successful enrollment payment.

### Target suitability

- **Academy:** current one-time product/enrollment/payment shape supports the full-course fee. Keep `Enrollment.fee_amount` as the commercial snapshot. Centre/manual collection can be primary; Razorpay remains optional.
- **Lab:** current monthly product/subscription shape is directionally correct, but enrollment-only payments cannot identify which billing period they settle. Repeated webhooks are safe per payment ID, yet duplicate links for the same period are not structurally prevented.
- **Future Floor:** the same generic recurring infrastructure could support it, but Floor must not inherit Lab Academy-eligibility rules.
- **After evaluation retirement:** retain generic `Payment` for Academy, Lab and future products. `EvaluationRetryPayment` is a separate legacy table, so removing its routes/services and current-revenue union does not require replacing generic payments. Historical evaluation charges stay in the legacy table/export until archival retention permits removal.

### Recommended accounting boundary

Add a small general billable record, preferably `BillingOrder` (or `Invoice` if invoice/legal numbering is actually required), rather than polymorphic nullable foreign keys directly on `Payment`.

`BillingOrder`: UUID, enrollment_id, subscription_id nullable, purpose enum (`ACADEMY_COURSE_FEE`, `LAB_MEMBERSHIP_PERIOD`, later `FLOOR_MEMBERSHIP_PERIOD`), amount/currency snapshot, service_period_start/end nullable, status, idempotency_key, created/updated timestamps, and unique `(subscription_id, service_period_start, purpose)` where applicable. `Payment` then references one order; multiple attempts can exist without ambiguity. The order is the obligation; payments are attempts/settlements. A single `Payment.purpose` is a smaller interim change but cannot safely model retries, partial/future refunds, or one obligation with multiple attempts.

Trade-off: `BillingOrder` adds a table and transition logic, but prevents duplicate monthly obligations and decouples enrollment status from payment-attempt status. Do not call it an invoice until tax numbering, GST, issuance and cancellation rules are decided.

Add `GatewayWebhookEvent` before high-volume recurring use: provider, external_event_id if supplied, payload SHA-256 (not full sensitive payload by default), event type, received/processed timestamps, outcome and linked payment. Unique provider/event ID or provider/payload hash supplies replay protection beyond current payment state.

## 8. Target-domain design

### A. Lead appointments

Use `AdmissionAppointment` with the smallest coherent V1:

- `id` UUID PK; `lead_id` required indexed FK.
- `scheduled_start` and `scheduled_end` as timezone-aware UTC instants. Do not persist a free-form timezone for arithmetic; use the centre's configured IANA timezone for display. Until centres exist, optional `location_text` is sufficient.
- status enum: `SCHEDULED`, `CONFIRMED`, `COMPLETED`, `CANCELLED`, `NO_SHOW`, `RESCHEDULED`. Confirmation is an explicit staff-recorded state; reminder delivery remains deferred.
- optional `assigned_admin_id`, `notes`, `outcome`; `created_at`, `updated_at`, and terminal timestamps.
- nullable self-FK `rescheduled_from_id`, unique so one appointment has at most one direct replacement.
- nullable `converted_student_id` only if conversion is performed atomically through the appointment completion command; otherwise conversion can be resolved via an explicit lead-student association added later. Current `Lead` lacks `converted_student_id`, so recording it here gives traceability.

Rescheduling should lock and close the original row as `RESCHEDULED`, then create a replacement in the same transaction. Mutating time in place destroys history and makes reminders/audit reconciliation impossible. Enforce end after start, terminal-state immutability, no self-link, same lead across a reschedule chain, and at most one open `SCHEDULED` or `CONFIRMED` appointment per lead initially (partial unique index on PostgreSQL). `Lead.status=VISIT_SCHEDULED` becomes a derived/synchronized summary for compatibility; appointment is authoritative.

### B. WOLVS Lab membership

Reuse the generic catalog/enrollment/subscription structure:

- Add `ProductType.LAB`; create an active monthly Product priced INR 4,999 through seed/admin configuration, not a code constant. Validate Lab products are `MONTHLY`; price remains configurable and `Enrollment.fee_amount` snapshots the joining price while each billing order snapshots its cycle price.
- Treat a Lab `Enrollment` as the membership agreement/scope and `Subscription` as recurring service state. Rename only in a later cleanup; generic names are useful.
- Eligibility service requires the same student to have an Academy enrollment with `ACTIVE` or `COMPLETED`. Do not use evaluation success. Enforce at Lab enrollment/start command and re-check on reactivation; database cross-row eligibility needs application transaction/locking, not a simple check constraint.
- Add membership statuses or refine generic subscription status to `PENDING_START`, `ACTIVE`, `PAST_DUE`, `PAUSED` (only after policy), `CANCELLED`, `EXPIRED`. Payment remains `PENDING/PAID/FAILED/REFUNDED`; never equate it to membership status.
- Add billing orders/period uniqueness before production recurring use. Payment success settles the order, then a purpose-aware service advances the subscription exactly once.
- No evaluation/provider account/credential fields belong on Product, Enrollment or Subscription.

Minimal admin schemas/endpoints: eligibility response with qualifying Academy enrollment; start request with student/product and idempotency key; membership detail including subscription and current period; explicit cancel/reactivate commands. Automatic renewal, refund, grace and pause remain configuration/policy gates, not guessed transitions.

### C. Third-party activity boundary

Academy and Lab have no funded-account or payout-verification domain. Do not create `PayoutMilestoneSubmission`, `FundedMilestoneClaim`, `RewardEligibilitySubmission`, evidence-artifact, provider-account, payout, profit-share, or student-reward tables, schemas, services, endpoints, background jobs, metrics, or consent types. WOLVS may teach provider concepts and Lab may later store strictly internal educational readiness, coaching notes, journals, completed review sessions and process assessments. Those records must describe WOLVS services and learning progress only; they must not verify provider outcomes or store account identifiers, payout claims/evidence/amounts/statuses, credentials or profit-sharing data.

The existing `Reward` is not evolved. It remains a deprecated legacy evaluation artifact. Disable new creation/disbursement after deployed-data and accounting review, expose authenticated historical reads/export temporarily, and remove it only after retention approval. It must not be renamed or reused for Desk incentives.

### D. Consent/document system

Phased entities:

- `LegalDocumentTemplate`: document type/code, semantic version, effective date, language, template private storage key/checksum/MIME/size, status `DRAFT/ACTIVE/SUPERSEDED/RETIRED`, supersedes FK, creator/approver/timestamps. Unique `(document_type, version, language)`.
- `ConsentRecord`: student/enrollment/product scope, required template FK, signing method (`WET_INK_UPLOAD` initially; later `ESIGN_PROVIDER` and approved electronic acknowledgement), status `REQUIRED/UPLOADED/UNDER_REVIEW/VERIFIED/REJECTED/SUPERSEDED`, signed date, uploader/verifier, rejection reason, physical-original reference, future provider identifiers, supersedes record, timestamps.
- `ConsentArtifact`: consent FK, immutable private storage key, signed-PDF SHA-256, MIME, size, sanitized original name, uploaded_at/by, malware-scan state. No update or overwrite; corrected files supersede records/artifacts.
- `ConsentAuditEvent`: actor, event type, before/after state, reason, timestamp and correlation ID.

V1 supports only wet-ink upload and staff verification. A row or file upload must **not** satisfy a consent requirement until verified. The current Academy set is Enrollment Agreement, Risk Disclosure, and Programme Policies & Code of Conduct. `EVALUATION_TERMS` belongs only to the deprecated historical evaluation model: its templates, consent records, artifacts, checksums, and audit events remain readable, but it cannot be created, published, submitted, or used for current readiness. No Programme Policies content or consent is automatically published or fabricated; approved templates are published through authenticated Swagger APIs. Existing active/completed enrollments are not retroactively deactivated, while pending enrollments must meet the current requirement and run `alembic upgrade head` locally. The additive PostgreSQL enum downgrade refuses while Programme Policies data exists rather than delete or falsely relabel evidence.

Existing local private storage has useful path traversal defense, atomic temp-file replacement, max size, filename sanitization and authenticated streaming. It lacks checksum, robust PDF parsing/detected MIME, malware scanning, verification, immutable version history, download audit, object-store abstraction and retention controls. Wrap it behind an artifact storage interface; production may remain a restricted persistent volume initially if backup/restore is proven. Never expose public URLs.

### E. Legacy evaluation and Academy reward retirement

1. Inventory deployed row counts and whether any INR 15,000 payment was real. Add a feature/config switch that prevents new legacy evaluation payment/cycle/attempt/reward creation while reads remain.
2. Add target appointment, consent and Lab billing structures through new migrations. Add no replacement payout or student-reward domain.
3. Backfill only facts: legacy consent artifact metadata where files exist; mark legacy evaluation/reward rows as legacy in a registry or projection. Never translate PRE/FINAL, provider/account fields or Reward values into a current Academy/Lab concept.
4. Update Finance/Dashboard and admin navigation to separate historical evaluation money/rewards from current operational metrics.
5. Mark all legacy endpoints deprecated and return a stable retirement error for writes after the switch; retain authenticated history endpoints/export.
6. Remove active dependencies from product/cohort guards, completion, payment revenue, services and frontend.
7. After a confirmed retention/export window and deployed-data sign-off, drop obsolete constraints/tables/enums in a later migration. PostgreSQL enums may remain harmless longer than tables.

Historically preservable as recorded facts: ownership FKs, recorded amounts/currencies/statuses/timestamps, existing retry links and document file metadata. Not translatable into the target domain: month opportunity meaning for null history, PRE/FINAL results, `received_at`, retained amount, default 50k intent, early completion reason, provider/account fields, or legacy consent as verified/versioned acceptance. Preserve or archive them without semantic reinterpretation.

## 9. Proposed target ER diagram

```mermaid
erDiagram
  ADMINUSER ||--o{ ADMISSIONAPPOINTMENT : assigned
  LEAD ||--o{ ADMISSIONAPPOINTMENT : schedules
  ADMISSIONAPPOINTMENT o|--o| ADMISSIONAPPOINTMENT : rescheduled_from
  ADMISSIONAPPOINTMENT o|--o| STUDENT : converts_to
  STUDENT ||--o{ ENROLLMENT : has
  PRODUCT ||--o{ ENROLLMENT : selected_for
  COHORT o|--o{ ENROLLMENT : groups
  ENROLLMENT ||--o| SUBSCRIPTION : recurring_membership
  ENROLLMENT ||--o{ PAYMENT : pays
  LEGALDOCUMENTTEMPLATE ||--o{ CONSENTRECORD : required_version
  ENROLLMENT ||--o{ CONSENTRECORD : requires
  CONSENTRECORD ||--o{ CONSENTARTIFACT : immutable_files
  CONSENTRECORD ||--o{ CONSENTAUDITEVENT : audit_history

  EVALUATIONCYCLE_LEGACY ||--o| REWARD_LEGACY : deprecated
```

Recruitment and Desk are intentionally absent from the immediate model. Recruitment later gets a bounded application/vacancy/document domain.

### Future architecture—not part of immediate implementation: WOLVS Desk and Desk Trader Portal

Desk is a planned internal operation, not an Academy/Lab customer product. Its compensation cannot reuse legacy `Reward`. A future design may evaluate employee identity, desk-trader profile, employment status, trading mandate, company-owned account assignment, capital/risk allocation, permitted instruments/sessions, risk limits, performance/drawdown, breaches/incidents, allocation changes, payroll references, incentive plans/calculation periods/statements, approvals/payments and audit history.

```mermaid
flowchart LR
  Admin[WOLVSTREET Admin\noperations / finance / risk] --> Employment[Future employment and mandate domain]
  Admin --> Risk[Future allocation, limits and incident domain]
  Admin --> Compensation[Future payroll-reference and performance-incentive domain]
  Trader[Desk Trader Portal\nown trader only] --> OwnProfile[Own employment/profile status]
  Trader --> OwnRisk[Own assignment, allocation, limits, performance, drawdown and reviews]
  Trader --> OwnComp[Own appropriate salary statements and approved incentive status]
  Employment --> OwnProfile
  Risk --> OwnRisk
  Compensation --> OwnComp
```

The Desk Trader Portal is a separate authorization surface from Admin. A trader sees only their own approved data and receives no general admin controls, other traders' data, company-wide finances, raw provider credentials, unauthorized account assignments or other employees' compensation. Provider authorization, legal account ownership and assignment rules must be decided before modeling accounts.

## 10. Proposed versioned API

Keep `/api/v1` for additive endpoints; versioning is semantic, not a reason to fork the whole API. All endpoints below are admin-only until a future portal is explicitly introduced.

### Appointments

- `POST /leads/{lead_id}/appointments`: start/end/location/assignee/notes/idempotency key -> appointment. Lock lead; reject converted/closed lead, invalid interval, duplicate key, conflicting open appointment.
- `GET /appointments`: date/status/assignee/lead filters with bounded pagination.
- `POST /appointments/{id}/confirm`: confirms a scheduled appointment idempotently; rejects terminal appointments.
- `POST /appointments/{id}/reschedule`: new interval/reason/idempotency key -> old plus replacement. Atomic terminal transition and create; replay returns same replacement.
- `POST /appointments/{id}/cancel`: reason -> cancelled; terminal-state guard.
- `POST /appointments/{id}/complete`: outcome (`ENROLL`, `FOLLOW_UP`, `NOT_PROCEEDING`) and notes -> completed.
- `POST /appointments/{id}/convert`: student fields, product/cohort, consent requirements as appropriate -> student plus optional pending enrollment. Lock appointment/lead; unique email; all-or-nothing; do not accept payment here.

Audit every create/transition/conversion with actor and correlation ID. Return 404 for missing resources, 409 for invalid/duplicate transitions, 422 for intervals or incompatible outcome payloads.

### Lab

- `GET /students/{id}/lab-eligibility`: qualifying Academy enrollment and reason codes.
- `POST /students/{id}/lab-memberships`: Lab product ID, start date, idempotency key -> Lab enrollment/subscription. Re-check eligibility under locks; product must be active LAB/MONTHLY.
- `GET /students/{id}/lab-membership` and `GET /lab-memberships/{id}`: membership, subscription, current billing order and status.
- `POST /lab-memberships/{id}/billing-orders`: period/idempotency key -> obligation; unique period.
- Explicit `cancel`/`reactivate` commands only after policy; avoid arbitrary status patch.

Payment-link creation operates on billing order, e.g. `POST /billing-orders/{id}/payment-link`, so a third-party evaluation fee cannot be mislabeled as Lab.

### Consent

- Template CRUD/activation under `/legal-document-templates`; activation requires checksum/artifact and legal/admin permission.
- `GET /enrollments/{id}/consent-requirements` returns template/version/status.
- `POST /enrollments/{id}/consent-records` creates requirement idempotently.
- `POST /consent-records/{id}/artifacts` uploads wet-ink PDF into quarantine/private storage.
- `POST /consent-records/{id}/verify` and `/reject` enforce reviewer separation if required, reason on reject, checksum/scan completion and valid transition.
- `GET /consent-artifacts/{id}/document` checks permission/ownership and writes a download audit event.
- `POST /consent-records/{id}/supersede` links replacement to a newer template.

### Legacy evaluation and reward compatibility

- Add no replacement milestone or student-reward endpoints.
- After deployed-data review, legacy write endpoints return a stable retirement response (prefer `410 Gone` after a communicated compatibility window; a feature-disabled `409` during rollout) and emit an audit/monitoring event.
- Keep authenticated read-only lifecycle/reward history or an export endpoint only for the approved retention window. Responses must be labelled legacy and must not suggest current eligibility.
- Remove legacy routes from OpenAPI and application registration only after admin frontend consumers and operational exports are retired.

Every remaining target mutation records actor, state transition, reason and correlation/idempotency key. Consent errors include unsafe MIME/signature, size, malware/quarantine, checksum mismatch, missing prerequisite, stale state, and unauthorized/IDOR access.

## 11. Security and privacy requirements

| Priority | Requirements |
|---|---|
| Required before implementation | Define admin roles/permissions; object-level authorization helpers; private consent storage interface and safe random keys; allowlisted MIME plus signature/parser checks; size limits; SHA-256; immutable consent artifacts; filename sanitization; logging redaction; mutation audit events; idempotency keys and state-transition matrices; PII minimization; prohibit funded-account/payout data in Academy/Lab schemas and operator guidance |
| Required before production | Malware scanning/quarantine; encrypted storage and transport; restricted service identity; authorized streaming or short-lived signed download; download audit; retention/deletion/legal-hold policy; database+artifact paired backups and restore drill; webhook event replay ledger; gateway reconciliation; rate limiting for auth/webhooks and future public portal; monitoring; IDOR tests; secrets rotation; privacy notice/consent templates |
| Later hardening | Dedicated object store with version lock, SIEM export, future eSign provider integration, portal upload intents and user rate limits; separate future Desk security threat model and trader-scoped authorization |

Files must never be public or database blobs by default. Academy/Lab must not solicit or retain funded-account or payout evidence at all. Backups must preserve consent checksums and database/artifact consistency. Deletion must be a policy-driven audited action, not cascade deletion from Student/Enrollment. Use opaque UUIDs but do not treat them as authorization.

## 12. Additive Alembic migration sequence

Never edit the nine released revision files or frozen bootstrap. New revisions start at `e12a4b6c8d90`.

Complete Batch 0's timestamp investigation before generating domain migrations. It changes no schema unless inspection proves timezone-column normalization needs a separately reviewed migration; do not silently change stored timestamp semantics while replacing Python callables.

1. **Appointments.** Create appointment enum/type, table, FKs and indexes `(lead_id,status)`, `(scheduled_start,status)`, assignee/date, unique replacement link, optional PostgreSQL partial unique open appointment. No backfill from `VISIT_SCHEDULED` because time/history is unknowable. Deploy schema, then compatible API. Downgrade only if table empty or explicitly preserves/export data; avoid destructive downgrade in production.
2. **Consent foundation — implemented in Batch 3.** Versioned templates, explicit pending/review lifecycle, immutable artifact metadata, SHA-256 verification, append-only API audit history, and staged legacy reconciliation are implemented. Existing accepted rows remain activation-compatible through explicit legacy provenance; the migration does not inspect files or invent hashes. Production legal templates, malware scanning, finer permissions, and any future e-sign adapter remain follow-up work.
3. **LAB membership — implemented in Batches 4A-4B.** Batch 4A added `LAB`, fixed INR 4,999 monthly configuration, Academy-based eligibility, and Student-row-locked pending enrollment creation. Batch 4B adds separate Lab consent types; `BillingOrder` and `MembershipPeriod`; a minimal Payment relationship; transactional manual/Razorpay settlement; calendar-month renewal; paid-period access; expiry reconciliation; and cancellation at period end. Existing Academy monthly advancement remains unchanged and existing payments are not speculatively migrated. Tax/GST, invoice generation, production reconciliation scheduling, and legal template content remain operational decisions.
4. **Legacy evaluation deprecation controls.** Add optional retirement metadata/event registry only if operationally useful; application deployment disables evaluation payment/cycle/attempt writes. Add no replacement tables. Preserve reads and records. No table drops.
5. **Legacy Academy reward deprecation.** Disable reward creation/disbursement separately after accounting confirms handling of existing rows. Update Finance/Dashboard projections to label retained history and exclude it from current Academy/Lab workflow. Add no new student reward table.
6. **Core Academy/shared finance reconciliation.** Decouple Academy completion from evaluation/reward state; move subscription advancement to purpose-aware settled billing orders; preserve generic payments and remove evaluation-specific revenue unions from current metrics while retaining historical reporting.
7. **Constraint hardening.** After compatibility data/jobs succeed, validate new FKs/check constraints using PostgreSQL `NOT VALID` then `VALIDATE CONSTRAINT` where useful; add concurrent indexes in a non-transactional revision for large deployed tables.
8. **Later removal.** Only after deployed row inventory, retention/export and frontend/API retirement: archive/export, remove FKs/routes/services, then drop legacy evaluation and Reward tables/types in separate reversible-as-practical revisions. Enum label removal requires creating a replacement type and casting columns; leaving unused enum values is safer.

Table-creation locks are short, but enum changes and constraints can block concurrent transactions. Avoid combining enum alterations, large backfills and constraint validation in one revision. Backfills should be restartable batches outside long DDL transactions. Rollback means deploy prior compatible app and leave additive schema in place; destructive down migrations are not the primary production recovery strategy.

## 13. Implementation batches

| Batch | Dependencies | Main risks | Completion criteria |
|---|---|---|---|
| 0. Warning and timestamp cleanup | PostgreSQL timestamp-column inspection; supported dependency matrix | aware/naive datetime incompatibility, changed comparisons or serialization | consistent UTC contract; nine factories plus direct app/test calls fixed; HTTP 413 alias fixed; FastAPI/Starlette/httpx and Razorpay/setuptools compatibility evaluated; full SQLite suite and disposable PostgreSQL verification; no global suppression |
| 1. Admission appointments | duration, confirmation, rescheduling/no-show and location conventions; basic admin permission assumption | double booking, lost reschedule history, lead-status drift | append-oriented model; scheduled/confirmed/completed/cancelled/no-show states; linked replacement; admin APIs/tests; no public enrollment creation |
| 2. Consent/document hardening | Implemented in Batch 3; production storage, retention and role decisions remain operational blockers | treating upload as verified; artifact/DB inconsistency; mismatched frontend/backend release | versioned templates; wet-ink upload; immutable metadata/checksum; verify/reject/supersede; authenticated downloads; backend-derived readiness; one activation guard shared by manual payment, webhooks, direct status changes and final verification; compatible legacy reconciliation |
| 3. WOLVS Lab membership — implemented in Batches 4A-4B | legal template publication and deployment scheduling remain operational prerequisites | duplicate periods, wrong eligibility, Academy payment advancing Lab | `ProductType.LAB`; active/graduated Academy eligibility; separate verified Lab consent; purpose-aware orders; exact INR 4,999 settlement; paid periods; renewal/expiry/cancellation; unified admin; no third-party account data |
| 4. Legacy evaluation and reward retirement | deployed Evaluation/Reward/payment inventory, frontend correction, retention/accounting decision | hiding financial history, breaking Finance/Dashboard/UI | new evaluation/reward writes off; INR 15,000 and PRE/FINAL progression removed; early completion removed; Finance/Dashboard decoupled; authenticated history retained; table drops deferred |
| 5. Core Academy and shared finance completion | enrollment/completion rules, billing-order design, refund/accounting policy | wrong activation/completion or recurring advancement | complete enrollment operations; non-evaluation Academy completion; clarified payment purposes; shared finance reporting; remaining legacy assumptions removed |
| Later | careers backend, invite-only student portal, Floor operations, WOLVS Desk, Desk Trader Portal, licensed eSign, notifications, multi-centre support | scope and regulatory expansion | separate approved designs and PRs |

## 14. Decision register

| Decision | Blocks | Gate / treatment |
|---|---|---|
| Academy course price | Seed/configuration, not core schema | Configuration; existing Product supports it |
| Academy payment schedule | obligation/payment timing | API + operations; current model assumes a full-fee obligation |
| Academy refund policy | payment/refund API and production | API + launch; schema should allow explicit refund records |
| Academy enrollment and completion policy | activation/completion commands | Blocks Batch 5; must not depend on evaluation/reward state |
| Appointment duration, overlap, rescheduling/no-show rules | exact validation/reminders | API; base schema can proceed with start/end and append-only reschedule |
| Appointment confirmation and assigned-staff rules | transition/authorization behavior | Blocks final Batch 1 API rules |
| Appointment location / centre model | centre FK | Schema only if multi-centre V1; otherwise location text/config |
| Lab eligibility timing | start/reactivation checks | API; active Academy students and graduates qualify, exact effective dates remain open |
| Lab automatic renewal | charging/scheduler | Decided for Batch 4B: no automatic charge; renewal orders are explicit |
| Lab cancellation/refund/grace/pause/freeze | subscription transitions and access dates | Cancellation at period end implemented; no grace, proration or automated refund; pause/freeze deferred |
| Lab service limits | entitlements/usage | Later schema/API if enforced; do not encode now |
| Data retention period | deletion/archive jobs and storage class | Blocks production consent/document launch and legacy archival policy |
| Physical-document retention/reference format | consent record fields/operations | API + launch; generic reference can be nullable initially |
| Electronic consent/artifact retention | archive/delete/legal-hold behavior | Blocks production consent lifecycle |
| File-storage provider | adapter/deployment | Production launch; schema uses private storage key regardless |
| Consent file-size limit and malware scanner | upload validation/quarantine | Production launch; current 10 MiB config is not automatically the target policy |
| Admin permission levels / separation of duties | authorization and audit | Required before implementing sensitive workflows |
| Future licensed eSign provider | provider identifiers/integration | Later; V1 remains wet-ink upload and verification |
| Historical evaluation rows in deployed DB | backfill/export/retirement | Blocks legacy removal, not additive batches |
| Whether INR 15,000 flow processed real payments | accounting/Finance history and refunds | Blocks deprecation/removal and financial reporting changes |
| Whether deployed Reward rows exist | accounting/export/retirement | Blocks Reward write shutdown/removal plan validation |
| Historical evaluation/Reward retention requirements | archive/read API duration | Blocks final endpoint and table removal |
| Final legacy table-drop timing | destructive migration scheduling | Only after deployed-data verification, export, retention and consumer retirement |
| Consent/payment ordering when verified webhook arrives first | activation rule | Blocks activation redesign; current `consent_warning` behavior must be consciously retained or changed |
| Billing order versus full invoice | payment schema | BillingOrder implemented for Lab; GST/tax treatment and invoice generation remain unresolved legal/operational work |

Schema blockers: multi-centre appointment scope and billing-order choice. API blockers: appointment operational rules, Lab lifecycle policies and admin roles. Production blockers: storage/scanning/retention, refund/cancellation/accounting, roles, deployed legacy data and real-payment inventory. Academy price and Lab grace periods can remain configuration when modeled explicitly.

### Future Desk decisions — separate and non-blocking for Academy/Lab

The future Desk design must separately decide company/provider account ownership and authorization for employed traders, capital/risk-allocation policy, salary, performance-incentive calculation and loss/drawdown treatment, approval workflow/payment cycle, payroll/tax treatment, and Desk Trader Portal permissions. None belongs in the immediate target schema, and none justifies retaining or repurposing the legacy Academy `Reward` model.

## 15. Risks and rollback considerations

- **Historical financial meaning:** evaluation payment/reward rows may be legally/accountingly material. Never relabel them as Lab, provider payout, or new reward.
- **Native enums:** code values are lower-case strings but PostgreSQL enum labels are member names in released migrations. Always inspect deployed types before adding values; deploy enum first.
- **Completion regression:** removing early completion touches route, lifecycle service, registry, UI and tests. Keep normal Academy completion behavior available through a non-evaluation service before disabling the old endpoint.
- **Payment ambiguity:** reusing enrollment-only payments for Lab can advance the wrong period. Introduce purpose/order first.
- **Consent false assurance:** existing upload means signed immediately and has no checksum/reviewer. Import as legacy/unverified, not verified.
- **Filesystem consistency:** database and artifacts are separate; migrations cannot atomically move files. Use resumable jobs, checksums, quarantine, reconciliation and paired backups.
- **Dashboard/Finance drift:** both explicitly incorporate evaluation payments/rewards. Change reporting only after preservation rules and historical labeling are approved.
- **Application compatibility:** use expand/contract deployments: additive schema, compatible code, backfill, switch reads/writes, constraints, later cleanup. Roll back code while leaving additive tables intact.

## 16. Recommended next task

Implement **Batch 0: warning and timestamp cleanup**, then Batch 1 appointments. Batch 0 is deliberately separate from domain work because timestamp-column semantics must be established before new timestamped tables are designed.

Batch 0 completion criteria:

1. inspect actual PostgreSQL timestamp column types and representative stored values without changing production/shared data;
2. document one UTC-aware application/storage contract compatible with PostgreSQL and SQLite;
3. safely replace the nine `datetime.utcnow` model factories plus the direct application and test calls;
4. replace the deprecated HTTP 413 alias;
5. evaluate and test compatible FastAPI/Starlette/httpx and Razorpay/setuptools upgrade paths;
6. run the complete SQLite suite with visible warnings plus disposable PostgreSQL timestamp/migration verification;
7. add no global warning suppression and do not mix appointment/domain changes into the PR.

Likely Batch 0 files include the seven model modules containing the nine timestamp factories (`admin_user.py`, `academy.py`, `enrollment.py`, `lead.py`, `academy_flow.py`, `academy_operations.py`, and `subscription.py`), `app/api/routes/admin.py`, `app/api/routes/consents.py`, `tests/test_dashboard_summary.py`, focused timestamp/production tests, and dependency manifests only if compatibility testing justifies a separately reviewed version change. Batch 0 must preserve behavior and the released Alembic chain.

Batch 1 then adds the append-oriented appointment model/migration, schemas, service, router registration and tests described above. No frontend/admin UI file is required unless separately requested.

## 17. Audit evidence map

Primary files inspected: application entry/config/dependencies/security/gateway; every backend model and enum; schemas; route inventory and all domain routes; all services; Alembic environment, every released revision and frozen bootstrap/provisioning documentation; all test modules/fixtures; release/architecture documentation; frontend API modules; public enquiry/careers/Lab pages and shared lead context.

## Batch 5A reconciliation status

`EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment`, and `Reward` are now legacy archive records. New writes return stable `410 Gone` retirement codes, and PostgreSQL revision `5c7d9e2a4b61` freezes `evaluationcycle` and `reward` against insert, update, and delete without altering historical rows or schema. Authenticated archive endpoints and the unified-admin Legacy Archive preserve historical visibility. Current revenue excludes legacy evaluation collections; those financial values remain separately visible for reconciliation. Legacy outcomes no longer affect Academy completion. Physical retention/export/deletion decisions are deferred to Batch 5B. See `docs/legacy-evaluation-reward-archive.md`.

## Batch 6A reconciliation status

Academy activation, course-end completion, withdrawal, and legacy timeline reconciliation now use a dedicated one-to-one `AcademyEnrollmentTerm` and append-only lifecycle events. Cohort schedules are snapshotted; cohortless terms begin at activation and use safe three-calendar-month arithmetic. Completion is controlled solely by the snapshotted term boundary, while withdrawal is a terminal audited action with no refund side effect. Report-first API/CLI reconciliation creates only deterministic terms and leaves ambiguous history unchanged. Active Academy-based Lab eligibility now requires a valid current Academy term; completed historical Academy enrollments remain graduate-eligible. Academy BillingOrder classification and consolidated Finance changes remain deferred to Batch 6B. See `docs/academy-enrollment-lifecycle.md`.

Particularly important dependencies:

- `backend/app/core/evaluation_policy.py`: hard-coded INR 15,000.
- `backend/app/services/evaluation_lifecycle.py`: month opportunities, PRE/FINAL result, early/normal completion, reward state.
- `backend/app/api/routes/evaluations.py`, `rewards.py`, `evaluation_workspace.py`: active obsolete writes and completion.
- `backend/app/api/routes/admin.py`, `finance.py`: evaluation/reward operational and financial metrics.
- `backend/app/api/routes/products.py`, `cohorts.py`: legacy rows constrain catalog/schedule edits.
- `backend/app/api/routes/payments.py`, `gateway.py`, `webhooks.py`, `services/subscription.py`: activation, consent, idempotency and recurring advancement.
- `frontend/src/api/evaluations.js`: full obsolete admin workflow remains an active consumer.
- `frontend/src/pages/public/EnquiryForm.jsx`: applications remain generic leads; career and Lab context are message prefixes.

This inventory is based on code and released migration history. It does not claim facts about production row counts, real INR 15,000 transactions, or artifact contents; those require an authorized deployed-data inventory.
