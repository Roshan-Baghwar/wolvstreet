# WOLVSTREET — Phase 2 Engineering State

**Status:** Engineering checkpoint (not a product specification)
**Checkpoint baseline:** `dev` at `527eea4` (merge of PR #45, Phase 2 Task 06), amended in Task 09 (`dev` at `051c52d`) and Task 10 (branch `task/phase2-10-clean-slate-schema-reset` from `dev` at `68bf5ad`)
**Alembic head at this checkpoint:** `67d220efa493` — V2 foundation baseline, the single revision of the active lineage (§6.1)

> **Clean-slate amendment (Task 09).** WOLVSTREET is **pre-production** and **V2
> is authoritative**. Obsolete legacy business architecture may be removed
> completely, `Student` is **not** retained as a historical anchor, legacy
> migration compatibility is **not** required, and a **clean V2 migration
> baseline** is the intended strategy. See
> [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md).
> Where the Task 08 inventory
> ([WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md))
> left options open, it is superseded by those decisions. Future Academy/Lab
> engineering is designed from the V2 specifications, not from legacy schema
> constraints.

> **Clean-slate reset completed (Task 10).** The legacy Academy and Lab
> business systems, `Student`, the Academy → Lab coupling, legacy
> billing/subscription/consent/evaluation/reward code, `Lead` and
> `AdmissionAppointment` have been **removed** from the backend, the database
> and the admin frontend. The active Alembic lineage was reset to a single V2
> foundation baseline containing only `UserAccount`/`UserRole`. See §6.

---

## 1. Document purpose

This is the current **Phase 2 engineering-state checkpoint**. It lets an
engineer, or a future conversation, understand where WOLVSTREET Phase 2 stands
without relying on chat history.

It summarises and points to the authoritative documents. It does not replace
them, and it makes no new product or architecture decisions. Where this
document and an authoritative document disagree, the authoritative document
wins (§11) and this document should be corrected.

Update this document at meaningful architectural milestones: when a task
changes the domain model, a boundary, the source-of-truth hierarchy, or the
planned sequence, or when an open decision (§8) is resolved.

---

## 2. Current Phase 2 status

Phase 2 is at the **end of the architectural / product-specification foundation
stage**. The technical foundation (database baseline, identity, authorisation
boundaries) and the Academy and Lab product specifications are complete. **No
v2 Academy or v2 Lab domain has been implemented yet.**

| Task | Title | Status | Commit | Merge |
|---|---|---|---|---|
| 01 | Reproducible Database & Migration Baseline | **COMPLETED** | `cb4c72c` chore: establish reproducible postgres migration baseline | Committed directly on `dev` (no PR merge commit in history) |
| 02 | Unified Identity & Authentication Foundation | **COMPLETED** | `2ab7a6d` feat(auth): establish unified identity and authorization | PR #41 → `ab6dafb` |
| 03 | Unified Identity → Product Participant Boundary | **COMPLETED** | `36fa7cc` feat(identity): establish product participant boundary | PR #42 → `ca6d8d4` |
| 04 | Authorization & Domain Access Boundaries | **COMPLETED** | `2972c56` feat(auth): establish authorization boundaries | PR #43 → `54117bf` |
| 05 | Academy Product Specification | **COMPLETED** | `1d20aef` docs(academy): define Academy product specification | PR #44 → `44c25ee` |
| 06 | Lab Product Specification | **COMPLETED** | `338e45e` docs(lab): define Lab product specification; `daa6e22` docs(lab): clarify membership and product decision boundaries | PR #45 → `527eea4` |

Task 01 also added `docs/WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md` to the
repository.

Follow-on documentation tasks:

| Task | Title | Status | Reference |
|---|---|---|---|
| — | Phase 2 Engineering State checkpoint (this document) | **COMPLETED** | `4af8998`, PR #46 → `bf7e6bf` |
| 08 | Pre-Production Legacy Retirement Inventory | **COMPLETED** | `174aeb2`, PR #47 → `051c52d` |
| 09 | Clean-Slate Decisions + Source-of-Truth Alignment | **COMPLETED** | `17b5fb5`, PR #48 → `68bf5ad`; [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) |

Engineering tasks after the specification foundation:

| Task | Title | Status | Reference |
|---|---|---|---|
| 10 | Clean-Slate Schema Reset (legacy retirement + fresh V2 migration baseline) | **COMPLETED** on branch `task/phase2-10-clean-slate-schema-reset` (PR pending) | §6 |

---

## 3. Architecture decisions currently established

These are **locked** unless changed by an explicit architecture decision. Detail
lives in the documents referenced.

| Decision | Source |
|---|---|
| `UserAccount` is the single canonical WOLVSTREET identity. | [identity-and-authentication.md](identity-and-authentication.md) |
| Platform roles (`UserRole`: `MEMBER`, `STAFF`, `MENTOR`, `ADMIN`) are separate from product participation; roles are non-hierarchical and imply no product membership. | [authorization-boundaries.md](authorization-boundaries.md) |
| Identity ≠ product membership ≠ authorisation. | [authorization-boundaries.md](authorization-boundaries.md), [identity-product-participant-boundary.md](identity-product-participant-boundary.md) |
| Academy participation is owned by the Academy domain. | [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md) §12, §21 |
| Lab membership is owned by the Lab domain, keyed to `user_id`, and independent of Academy. | [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md) §4, §9, §24 |
| There is no generic `ProductMembership` table and no `require_product_membership()` dependency. | [identity-product-participant-boundary.md](identity-product-participant-boundary.md), [authorization-boundaries.md](authorization-boundaries.md) |
| No new generic or product-specific platform role is introduced; product relationships are domain records. | Academy spec §4.2; Lab spec §7 |
| Domain access is enforced by each domain's own access module layered after authentication and role checks (Academy and Lab: future domain-owned modules; the legacy `academy_access.py` was retired in Task 10). No policy engine or permission tables. | [authorization-boundaries.md](authorization-boundaries.md) |
| Academy and Lab are separate products with separate data, lifecycles and rules. | Product Architecture v2 §3, §8, §38 |
| Academy → Lab is an optional progression, not a dependency, entitlement or mandatory funnel. | Product Architecture v2 §7, §28, §40 |
| WOLVSTREET is pre-production; V2 is authoritative. Obsolete legacy Academy/Lab structures are **retired completely**: not preserved as history, no compatibility layer, no legacy migration compatibility. Valid shared infrastructure is retained. | [Clean-Slate Decisions](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) D1–D6; Product Architecture v2 §42 |
| `Student` is not a historical anchor and retires; the future Academy participant is `UserAccount → Academy-owned participant`. | Clean-Slate D4 |
| The active Alembic lineage is a fresh V2 baseline (`67d220efa493`, Task 10); Git history preserves the old files. | Clean-Slate D3 |
| Tests verify behaviour and architectural guarantees, not implementation counts. | Clean-Slate D11 |
| v2 Lab is a paid professional trader-development platform. It is **not** a signal, brokerage, prop-firm, payout, managed-account, copy-trading, guaranteed-income, or P&L/lifestyle product. | Product Architecture v2 §8–§9, §41; Lab spec §2.2 |

---

## 4. Academy state

**Authoritative document:** [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md).
This section is a summary; the specification governs Academy product behaviour.

- **Product:** the free, open, digital-first educational layer of WOLVSTREET.
- **Conceptual model:** Participants → Events → Sessions → Registrations →
  Attendance → Resources.
- **Participant direction:** a new Academy-owned participant record keyed by
  `user_id`, created on first registration. The legacy `Student` is **retired
  completely** and is not linked to or read by the v2 participant (Clean-Slate
  D4; OQ-13 resolved). The exact schema is decided by the Academy domain-design
  task.
- **Events and sessions:** events (open sessions, workshops, weekend and
  intensive bootcamps) with one or more sessions stored as UTC instants plus an
  IANA timezone.
- **Registrations:** event-level, free, capacity-aware, with a manual waitlist
  and idempotent duplicates.
- **Attendance:** recorded per session per registration.
- **Resources:** scoped to an event or session, `PUBLIC` or `REGISTRANTS`.
- **Operations:** ADMIN-only in V1, inside the existing admin console.
  Hosts are display metadata only.
- **Important exclusions:** payments or fees of any kind; LMS or course
  engine; certificates or exams; gamification; notifications infrastructure;
  anything that creates, gates or feeds Lab membership.
- **Unresolved questions that matter for upcoming work:** registration terms
  acknowledgement (OQ-4); notifications (OQ-5); STAFF operations (OQ-16).
  Account acquisition (OQ-1) is resolved at the architectural/identity level
  (§4.4), but self-service launch still needs email delivery, resend
  verification and abuse protection. The participant model (OQ-13) and the
  legacy paid-course cut-over (OQ-17) are resolved by the Clean-Slate Decisions.

### 4.1 Academy API (Phase 3 Task 05)

The V1 Academy HTTP surface is mounted under `/api/v1/academy` (tag
`academy`), over the Phase 3 Tasks 01–04 models and services:

| Router | Prefix | Guard | Surface |
|---|---|---|---|
| `routes/academy_public.py` | `/academy` | none | published / cancelled / completed events by slug, their sessions, `PUBLISHED`+`PUBLIC` resources |
| `routes/academy_participant.py` | `/academy/me` | `get_current_user` | register, own registrations (upcoming / past / cancelled), own registration detail, cancel own registration, own attendance, event resources by access, session join details |
| `routes/academy_admin.py` | `/academy/admin` | `get_current_admin` | events, sessions, registrations (list / inspect / register a user / cancel / promote), attendance (record-or-correct, list, read), resources (create / edit / publish / archive / restore / list), reports (§4.3) |

- **Domain access:** `app/core/academy_access.py` answers Academy-only
  questions over `AcademyParticipant` (public visibility, ownership,
  `REGISTRANTS` resources, join details). No roles, Lab or Floor.
- **Services own the rules.** Task 05 added the missing event/session
  create/edit services (§7.4, §8.2–§8.4, BR-17, BR-25) and read helpers
  (`list_*`, `capacity_state`, `is_registration_open`). Handlers commit on
  success and roll back on failure (`app/api/academy_support.py`).
- **Errors:** `{"detail": {"code", "message"}}`; 404 for missing or not-owned
  records, 409 for state conflicts (`academy_event_full` for a full event
  without a waitlist), 422 for invalid values.
- **Response schemas** (`app/schemas/academy.py`) are split by audience; public
  and participant schemas cannot carry `join_url`, `join_instructions`, notes,
  counts, attendee data or actor ids.
- **[assumption]** A user with no participant record gets empty "My Academy"
  lists (the first registration creates the record, §19); records addressed
  by id are 404.
- **[assumption]** "My events" grouping: *cancelled* = the registration or
  the event is cancelled; *past* = the event is completed or its last session
  has ended; *upcoming* = the rest.
- **[assumption]** `REGISTRANTS` resources: CONFIRMED registrants, plus
  registrants who attended (ATTENDED/PARTIAL) and later cancelled — the OQ-12
  recommended default. Join details: CONFIRMED registrants, non-cancelled
  sessions only.
- **[assumption]** A published event keeps its display timezone (§7.4 does not
  list it as editable); `waitlist_enabled` stays editable with capacity.
- **[deferred]** Academy audit trail for reschedules (§8.4); event unpublish / draft deletion (§18.1); participant
  directory and suspension (§18.4); cross-event reporting (§18.7); hosts and tags; IANA
  timezone validation. Self-service launch still needs the OQ-1 follow-ups
  (§4.4: email delivery, abuse protection).

### 4.2 Attendance correction audit (Phase 3 Task 07)

- `academy_session_attendance_audit` (revision `15cfe65f434a`) closes BR-30:
  `record_attendance` stages one append-only row per correction that changes
  status, method or notes (actor, time, `CORRECTED`, before/after values), in
  the same transaction as the update. The first recording and no-op
  re-recordings are not audited (Academy spec §10.2).
- Academy-owned and attendance-only: no generic audit log, no triggers. There
  is no audit API yet; `list_attendance_audit` is the service-level read for a
  future admin history view.

### 4.3 Operational reporting (Phase 3 Task 08)

- `app/services/academy_reporting.py` derives the per-event part of Academy
  spec §18.7 from current rows (BR-31): no migration, index, counter or stored
  report. Read-only; nothing is staged on the session.
- Admin-only reads under `/academy/admin`: `GET /events/{id}/registration-summary`
  (total / confirmed / waitlisted / cancelled; `remaining_capacity =
  max(capacity - confirmed, 0)`, null with `is_full` false for unlimited
  capacity), `GET /sessions/{id}/attendance-summary` (attended / partial /
  absent / recorded / not recorded over the event's CONFIRMED registrations)
  and `GET /events/{id}/operational-summary` (event identity, the registration
  summary and every session's attendance summary, in a fixed number of queries).
- Attendance kept by a registration that is no longer CONFIRMED (§10.4) is
  history, not counted. A cancelled session is reported with its status.
- **[deferred]** Rates and ratios (derivable from the counts), cross-event /
  date-range reporting and the admin reports UI (§18.7).

### 4.4 Identity acquisition for product workflows (Academy OQ-1)

- WOLVSTREET provides system-wide identity acquisition for authenticated
  product workflows. Public website navigation remains institution-first:
  there is no global `Sign Up | Log In`, and account creation is contextual
  to actions that require identity (Product Architecture v2 §48.1). Academy
  event registration is the first consumer; the Portal's location is
  **[open]**.
- An identity-domain feature, not an Academy one: `POST /auth/register`
  creates an ACTIVE, **unverified** `UserAccount` holding only MEMBER, and
  `POST /auth/verify-email` consumes a single-use token. Login and
  `get_current_user` require a verified email. Registration creates no
  Academy participant, Lab member or other product record.
- Revision `3ae223a8368d`: `useraccount.email_verified_at` (status stays
  ACTIVE/DISABLED) and `email_verification_token` (SHA-256 digests only,
  24-hour expiry). Pre-existing, operator-provisioned accounts were marked
  verified.
- **[deferred]** Email delivery, resend-verification, rate limiting / CAPTCHA /
  abuse protection, password reset, MFA and OAuth/social login. Academy
  self-service is **not** production-ready until these operational pieces
  land. Details and the security decisions:
  [identity-and-authentication.md](identity-and-authentication.md).
- **Frontend principle (for a later task):** `Academy → Register for Event →
  Authentication`, `Lab → Apply → Authentication`, `Floor → Access →
  Authentication`, not `Homepage → Sign Up / Log In`. The authenticated Portal
  will become the persistent user environment.

---

## 5. Lab state

**Authoritative document:** [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md).
This section is a summary; the specification governs Lab product behaviour.

- **Independent paid product.** ₹4,999/month is a commercial hypothesis, not a
  domain rule. Price must not be hard-coded into domain rules or schema.
- **Membership:** one Lab member record per `UserAccount`. Status is
  `PENDING` / `ACTIVE` / `LAPSED` / `SUSPENDED` / `ENDED`, with a separate end
  reason. Access requires `ACTIVE` status **and** a current immutable
  entitlement period. Cancellation takes effect at the end of the period;
  termination is immediate; rejoining reuses the same record.
- **Starting development:**
  - onboarding, with minimal required fields and an explicit list of data never
    to collect;
  - one instructor-reviewed baseline diagnostic, with no composite score;
  - a development profile built from append-only capability assessments over
    eight capability areas with qualitative levels.
- **Content and work:**
  - one curriculum of modules and lessons, with no prerequisite locking;
  - formative text/number practice with auto-marking;
  - instructor-reviewed assignments with numbered, immutable submission
    attempts.
  - Lesson progress, practice attempts, assignment submissions and milestones
    stay separate records.
- **Journal:** private by default, shared per entry, with no admin access to
  content and no currency P&L fields.
- **Calendar, cohorts, instructors:**
  - a Lab-owned calendar, separate from Academy events;
  - optional cohorts with membership history;
  - instructors are users with the `MENTOR` role plus a Lab instructor
    assignment;
  - feedback keeps its revision history.
- **Milestones:** demonstrated capability, never certificates, badges or
  eligibility for another product.
- **Development loop:** Learn → Understand → Practice → Apply → Review →
  Demonstrate, aimed at increasing member independence.
- **V1 excludes** live market data, simulation, paper trading, brokerage
  integration or execution, AI coaching, gamification and leaderboards.
- **Future practice progression** (chart exercises, historical scenarios,
  decision exercises in V2; trade simulation, paper trading, process analytics
  and intelligent development in V3+) is explicitly future work.
- **Legacy coupling:** the Lab-to-Academy dependency (Lab spec §24.1, §32;
  Inventory §6) was **removed** with the whole legacy Lab in Task 10
  (Clean-Slate D6). No code path computes Lab eligibility from Academy data.
  The V2 Lab is built fresh from its specification.

---

## 6. Clean-slate reset state (Task 10)

The legacy business systems that were **settled for retirement** (Clean-Slate
D1–D10) have been deleted, not migrated or preserved. Git history is the only
record. The component-level map remains the
[Legacy Retirement Inventory](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md).

### 6.1 Database and migrations

- **Active lineage:** one revision, `67d220efa493` (V2 foundation baseline).
  It creates `useraccount`, `userrole` and the `accountstatus` / `identityrole`
  enum types, in the shape Task 02 established. Nothing else.
- **Retired:** the 20-revision legacy lineage (`f38950098cb3` → `b8d3e6f1a2c5`)
  and `alembic/bootstrap_e12a4b6c8d90.sql` were removed from the working tree.
  A database carrying a legacy revision is refused and must be recreated.
- **Removed database objects:** the 23 legacy tables (`student`, `cohort`,
  `enrollment`, `product`, `academyenrollmentterm`, `academylifecycleevent`,
  `academysession`, `attendance`, `subscription`, `billingorder`,
  `membershipperiod`, `payment`, `legalconsent`, `consenttemplateversion`,
  `consentartifact`, `consentauditevent`, `consentartifactsecurityevent`,
  `evaluationcycle`, `evaluationattempt`, `evaluationretrypayment`, `reward`,
  `lead`, `admissionappointment`), their 27 legacy enum types, the 11
  PostgreSQL triggers and their 10 functions, and every legacy CHECK constraint,
  partial unique index and `*_admin_id` foreign key. None is created by the new
  baseline.
- **Verified clean lifecycle:** empty database → `alembic upgrade head` → only
  `alembic_version`, `useraccount`, `userrole`, two enum types, zero triggers,
  zero functions; the schema matches the SQLModel metadata; the application
  starts; health, readiness, login, `/auth/me` and role checks work. The local
  development database was dropped and recreated this way.
- **CI:** the *Backend PostgreSQL migrations* job runs
  `tests/test_postgres_migrations.py`, which now validates the V2 foundation
  (single-baseline lineage, models ↔ schema, enum labels, no orphaned
  triggers/functions/views/sequences, idempotent upgrade, clean downgrade,
  refusal of pre-populated and legacy-lineage databases, application smoke).

### 6.2 Removed code

| Area | Removed |
|---|---|
| Legacy Academy | `Student`, `Cohort`, `Enrollment`, `Product`, `AcademyEnrollmentTerm`, `AcademyLifecycleEvent`, `AcademySession`, `Attendance`; course-fee billing (`academy_billing`, `course_payment`); per-enrollment consent; lifecycle, operations and product-write policy services; their routes and schemas |
| `Student` identity bridge | `student.user_id`, `services/academy_participants.py`, `scripts/reconcile_student_identities.py`, `core/academy_access.py` |
| Legacy Lab and Academy → Lab coupling | `services/lab_eligibility.py`, `services/lab_membership.py`, `core/lab_policy.py`, `routes/lab_memberships.py`, `schemas/lab*.py`, `GET /students/{id}/lab-eligibility`, Lab branches of enrollment/consent/activation, `MembershipPeriod`, `Subscription` |
| Billing / payments | `BillingOrder`, `Payment`, `payments`/`gateway`/`subscriptions`/`finance` routes, `POST /webhooks/razorpay`, `core/razorpay_client.py`, the `razorpay` package and `RAZORPAY_*` settings (Clean-Slate D10) |
| Evaluation / reward | `EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment`, `Reward`, evaluation/reward/legacy-archive routes, `core/evaluation_policy.py`, `core/legacy_retirement.py` |
| Document security | `consent_storage`, `document_security`, `pdf_security`, `malware_scanner`, `consent_security_reconciliation`, the `pypdf` package, `CONSENT_*`/`CLAMAV_*` settings, and the staging/production consent-storage startup requirement (Clean-Slate D9; used only by the retired consent workflow) |
| CRM | `Lead` (typed by the retiring `ProductType` enum, with Student-conversion semantics) and `AdmissionAppointment` with their routes, services, schemas and tests (Clean-Slate D7/D8). **Legacy Lead: retired.** A future neutral enquiry/Lead capability is **open** (not designed, no schema) |
| Other | in-memory `/waitlist`, legacy admin dashboard/operations endpoints, 12 legacy reconciliation/verification/seed scripts, `verify_payment_locks`, `backend/pytest_results.txt` |
| Admin frontend | every legacy admin page, component and API module; the admin console is a neutral shell (Dashboard placeholder, single sidebar entry) until V2 admin screens exist |
| Public frontend | the enquiry form's submission to `POST /leads`; the enquiry sections now point to the WOLVSTREET mailbox as a **temporary contact fallback, not a V2 Lead implementation**. Public positioning copy is otherwise unchanged (see §6.4) |

### 6.3 Retained foundation

`UserAccount`, `UserRole`, `AccountStatus`, `IdentityRole` (MEMBER, STAFF,
MENTOR, ADMIN — unchanged); `core/config.py` (deployment validation),
`core/deps.py`, `core/security.py`, `core/time.py`; `services/identity.py`;
`routes/auth.py`, `routes/health.py`; the `main.py` app factory, CORS,
trusted-host and safe-error middleware; Alembic `env.py`;
`scripts/bootstrap_database.py`, `scripts/create_admin.py`,
`scripts/verify_database_bootstrap.py`; the CI workflow; the admin/public
frontend shells, auth primitives and design system.

Mounted API (at Task 10): `/`, `/health`, `/ready`, `POST /auth/login`, `POST /auth/token`,
`GET /auth/me` (public registration and email verification were added later, §4.4). Backend tests cover identity, authentication, account status,
roles, authorisation layering and import boundaries, configuration, readiness,
safe errors, CORS, the UTC clock contract and the PostgreSQL migration lineage.
Count-based route assertions were replaced by structural guards (D11).

### 6.4 Intentionally not implemented / still outstanding

- **Not implemented at Task 10 (by design):** Academy V2 (participants, events, sessions,
  registrations, attendance, resources — since implemented in Phase 3, §4.1–§4.3), Lab V2 (members, billing, curriculum,
  practice, …), any payment provider, any enquiry/lead capture, any document
  upload pipeline, any admin screen for V2 domains.
- **Public content:** *(resolved by the September 2026 frontend reset.)* The
  legacy public pages, login and admin console were removed and replaced by the
  C3 frontend foundation, whose working copy follows v2 (free Academy, Lab by
  enquiry, Desk internal). Approved public copy still needs product and legal
  review (Lab LOQ-28).
- **Legacy documentation:** *(resolved 2026-09-30.)* Legacy docs describing
  deleted code were moved to [docs/archive/](archive/README.md), each marked
  RETIRED, and five with no historical value were removed.
- **Local untracked data:** git-ignored local files (`backend/storage/`,
  `backend/*.db`, `*.sqlite`) are legacy test artifacts and can be deleted
  locally; nothing depends on them.

## 7. Completed engineering foundation (Tasks 01–04)

| Task | What was established |
|---|---|
| 01 | Alembic is the schema authority. An empty PostgreSQL database is built by `alembic upgrade head` alone. Bootstrap/verification scripts were updated. `tests/test_postgres_migrations.py` was added. The GitHub Actions workflow `.github/workflows/backend-tests.yml` was added with two jobs, SQLite pytest and PostgreSQL migrations, running on pushes to `dev`/`main` and on PRs targeting them. (The legacy root `f38950098cb3` it hardened was replaced by the V2 baseline in Task 10.) See [database-provisioning.md](database-provisioning.md). |
| 02 | Migration `a3f1c9e7b2d4` renamed `adminuser` → `useraccount` in place, replaced `is_active` with `status` (`ACTIVE`/`DISABLED`), lower-cased emails with a CHECK, and added `userrole` (ADMIN granted to pre-existing accounts). JWT (HS256, `sub` + `exp`) is issued via `/auth/login` and `/auth/token`, with `/auth/me`. Status and roles are re-read on every request. There is no public registration; accounts are provisioned by `create_admin` / `services/identity.py`. See [identity-and-authentication.md](identity-and-authentication.md). |
| 03 | Established the rule that product participation is owned by each product domain and keyed by `user_id`, with no `ProductMembership`. Its `Student`-based mechanism (`student.user_id`, backfill, `academy_participants.py`, `reconcile_student_identities`) was retired in Task 10; the rule stands. See [identity-product-participant-boundary.md](identity-product-participant-boundary.md). |
| 04 | Request layering: authentication → platform role → domain participation → resource rules. It added `require_any_role`, `require_role`, `get_current_admin` and a legacy Academy access module (retired in Task 10; the layering pattern stands). Tests cover 401/403 semantics, route-guard inventory and import boundaries (the identity layer imports no product module). No schema change. See [authorization-boundaries.md](authorization-boundaries.md). |

Known foundation debt (Task 04, updated in Task 10):

- no individual token revocation (disabling the account is the mechanism);
- STAFF operations must be opted into route by route;
- any future public write route (e.g. a V2 enquiry capture) needs rate
  limiting designed with it.

(The public `POST /leads` / `POST /waitlist` routes and the legacy `*_admin_id`
audit columns no longer exist.)

CI status of individual runs is not recorded in Git history and is not asserted
here. The workflow above is the required gate.

---

## 8. Current unresolved decisions

### 8.1 Locked architecture decisions

See §3. These are not open.

### 8.2 Working product assumptions / recommendations

The Academy and Lab specifications tag their working directions
`[assumption]`. Their open-question tables give a **recommended default** for
each question. These are current working directions to keep engineering
unblocked. They are **not** settled business rules, and implementation must not
hard-code them as if they were decided (Lab spec §31; Academy spec §26.2).

### 8.3 Unresolved human/product decisions affecting upcoming engineering

| Decision | Reference |
|---|---|
| Account acquisition: resolved at the identity level (§4.4); self-service launch still needs email delivery, resend verification and abuse protection. Self-serve Lab admission remains open | Academy OQ-1; Lab LOQ-8 |
| Location (URL / domain / path) of the authenticated WOLVSTREET Portal | Product Architecture v2 §48.1 [open] |
| Lab billing, tax/GST, payment, renewal and refund model | Lab LOQ-1 |
| Lab admission / joining model | Lab LOQ-8 |
| Lab agreement / terms mechanism and text | Lab LOQ-2 |
| Lab instructor/mentor operating model (staffing, review cadence) | Lab LOQ-11 |
| Whether V2 needs enquiry/lead capture, and its shape (the legacy `Lead` and `AdmissionAppointment` were retired in Task 10) | Clean-Slate D7, D8 |
| Whether V2 needs document uploads (the legacy pipeline was retired in Task 10) | Clean-Slate D9; Academy OQ-11; Lab LOQ-2/LOQ-16 |
| Payment provider selection (after the V2 billing model; the legacy Razorpay integration was retired in Task 10) | Clean-Slate D10; Lab LOQ-1 |
| Relationship of future Floor, Mind and Intelligence to Lab | Lab LOQ-24, LOQ-25, LOQ-26 |
| STAFF (non-admin) operations for Academy and Lab | Academy OQ-16; Lab LOQ-20 |
| Notifications capability | Academy OQ-5; Lab §33 D8 |

This document does not answer these questions.

**Resolved by the Clean-Slate Decisions (Task 09)**, and no longer open:

- the Academy participant vs historical `Student` question (Academy OQ-13);
- the freeze of the legacy paid Academy course (OQ-17);
- the migration of existing Lab members (Lab LOQ-27);
- the migration of legacy subscription/billing structures.

In each case the legacy structures are retired and nothing is migrated.

**Executed by the clean-slate reset (Task 10):** migration reset execution
(baseline contents, CI sequencing, dev database recreation — Clean-Slate D3
§13); retirement of `AdmissionAppointment` (D8), the document-security pipeline
(D9) and the Razorpay integration (D10). The legacy `Lead` implementation was
retired rather than kept as a CRM shell (D7); whether V2 needs a neutral
enquiry model remains open.

---

## 9. Engineering rules for upcoming work

1. **Architecture before implementation.** The order is product architecture →
   domain architecture → technical architecture → implementation (v2 §42, §46).
2. **Product specifications before domain implementation.**
3. **Small, scoped tasks** with explicit files/domains, acceptance criteria and
   tests; no speculative architecture (v2 §47).
4. **One task branch per task** (`task/*` from the latest `dev`). Roshan pushes,
   opens PRs, reviews, merges and deletes branches.
5. **No unrelated refactors** inside a task.
6. **No generic abstractions merely for symmetry.** No `ProductMembership`, no
   generic progress table, no policy engine.
7. **Do not reintroduce Academy → Lab coupling.** Also, do not extend the
   existing legacy coupling.
8. **Preserve domain ownership.** Each product owns its participation records,
   keyed by `user_id`. Identity code never imports product modules.
9. **Legacy code is not authoritative.** V2 wins every conflict. Obsolete
   legacy business code is retired, not reused or kept for compatibility. Valid
   shared infrastructure is retained (Clean-Slate D1, D2).
10. **Migrations.** The active lineage was reset **once**, to the V2 baseline
    `67d220efa493`, in the pre-production clean-slate reset (Clean-Slate D3,
    Task 10). From that baseline on, migrations are additive and reviewed and
    applied revisions are not edited. No legacy (pre-production) rows were
    preserved.
11. **Tests and CI remain mandatory.** Tests verify behaviour and architectural
    guarantees, not implementation counts. Legacy tests are removed with the
    behaviour they pin (Clean-Slate D11).
12. **Documentation identifies open decisions** instead of silently inventing
    them.

---

## 10. Planned next sequence

This is a **working engineering sequence**. It is not a locked roadmap and may
change after product/architecture review, especially as the open decisions in
§8.3 are resolved.

0. ~~Clean-slate implementation~~ — **done in Task 10** (§6): legacy domains
   retired, fresh V2 migration baseline, count-based tests replaced.
1. **Next — Task 11:** Academy domain model & persistence design (from the
   Academy spec, on the identity foundation only)
2. Academy implementation slices
3. Lab domain model & persistence design (from the Lab spec, including the V2
   billing design; no legacy migration)
4. Lab implementation slices
5. Experience / frontend integration (public Academy and Lab pages, participant
   and member workspaces, admin screens)
6. Applied practice capabilities
7. Later: Phase 3 simulation / trading infrastructure

---

## 11. Source-of-truth hierarchy

> **Canonical implementation boundary.** WOLVSTREET's current implementation
> is based on the **v2 backend** and the **C3 frontend foundation**. Legacy v1
> architecture is historical and superseded. New engineering work must not
> derive requirements from retired v1 architecture unless a specific
> historical reference is required. Retired documents are in
> [docs/archive/](archive/README.md) and are never a source of truth.

| Source | Authority for |
|---|---|
| [WOLVSTREET_VISION.md](WOLVSTREET_VISION.md), [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md), [strategy/](strategy/WOLVSTREET_GLOBAL_STRATEGY.md), [desk/](desk/WOLVSTREET_DESK_VISION.md), [intelligence/](intelligence/WOLVS_INTELLIGENCE_VISION.md) | Foundational direction (added 2026-09-30). Sets purpose, institutional architecture, strategy, roadmap, Desk and Intelligence. Creates no implementation scope by itself: only Current / Near-term capabilities adopted into Product Architecture v2 or a product specification drive engineering (Vision §12). |
| [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) | Ecosystem and product-architecture source of truth (v2.1). Changes to product direction happen here first. |
| [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md) | Academy product source of truth |
| [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md) | Lab product source of truth |
| [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) | Clean-slate / legacy-retirement decisions (D1–D11); these override preservation language anywhere else |
| [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md) | Component-level retirement map (superseded by the decisions where they differ) |
| [WOLVSTREET_Long_Term_Ecosystem_Vision.md](archive/WOLVSTREET_Long_Term_Ecosystem_Vision.md) | **Superseded** by the foundational set (2026-09-30); historical record only |
| `WOLVSTREET_Phase2_Engineering_State.md` (this document) | Current engineering checkpoint and status |
| Technical notes (`identity-and-authentication.md`, `identity-product-participant-boundary.md`, `authorization-boundaries.md`, `database-provisioning.md`, …) | How the completed foundation is implemented |
| Git history | Implementation history |
| Chat / conversation | Reasoning and temporary working context. **Not** the durable source of truth; anything decided in conversation must be written into the documents above to count. |

---

*End of Phase 2 engineering-state checkpoint.*
