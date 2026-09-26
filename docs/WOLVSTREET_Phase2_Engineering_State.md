# WOLVSTREET — Phase 2 Engineering State

**Status:** Engineering checkpoint (not a product specification)
**Checkpoint baseline:** `dev` at `527eea4` (merge of PR #45, Phase 2 Task 06), amended in Task 09 (`dev` at `051c52d`)
**Alembic head at this checkpoint:** `b8d3e6f1a2c5` (legacy lineage; to be replaced by a fresh V2 baseline, §6)

> **Clean-slate amendment (Task 09).** WOLVSTREET is **pre-production** and **V2
> is authoritative**. Obsolete legacy business architecture may be removed
> completely, `Student` is **not** retained as a historical anchor, legacy
> migration compatibility is **not** required, and a **clean V2 migration
> baseline** is the intended strategy. See
> [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md).
> Where the Task 08 inventory
> ([WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md))
> left options open, it is superseded by those decisions. Future Academy/Lab
> engineering is designed from the V2 specifications, not from legacy schema
> constraints.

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

Task 01 also added `docs/WOLVSTREET_Product_Architecture_v2.md` to the
repository.

Follow-on documentation tasks:

| Task | Title | Status | Reference |
|---|---|---|---|
| — | Phase 2 Engineering State checkpoint (this document) | **COMPLETED** | `4af8998`, PR #46 → `bf7e6bf` |
| 08 | Pre-Production Legacy Retirement Inventory | **COMPLETED** | `174aeb2`, PR #47 → `051c52d` |
| 09 | Clean-Slate Decisions + Source-of-Truth Alignment | This change | [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) |

No legacy code, schema or test has been removed yet. Removal and the migration
reset are later engineering tasks (§10).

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
| Domain access is enforced by each domain's own access module layered after authentication and role checks (Academy: `app/core/academy_access.py`; Lab: future Lab-owned module). No policy engine or permission tables. | [authorization-boundaries.md](authorization-boundaries.md) |
| Academy and Lab are separate products with separate data, lifecycles and rules. | Product Architecture v2 §3, §8, §38 |
| Academy → Lab is an optional progression, not a dependency, entitlement or mandatory funnel. | Product Architecture v2 §7, §28, §40 |
| WOLVSTREET is pre-production; V2 is authoritative. Obsolete legacy Academy/Lab structures are **retired completely**: not preserved as history, no compatibility layer, no legacy migration compatibility. Valid shared infrastructure is retained. | [Clean-Slate Decisions](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) D1–D6; Product Architecture v2 §42 |
| `Student` is not a historical anchor and retires; the future Academy participant is `UserAccount → Academy-owned participant`. | Clean-Slate D4 |
| The active Alembic lineage is reset to a fresh V2 baseline (execution deferred); Git history preserves the old files. | Clean-Slate D3 |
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
- **Unresolved questions that matter for upcoming work:** public account
  acquisition (OQ-1); registration terms acknowledgement (OQ-4); notifications
  (OQ-5); STAFF operations (OQ-16). The participant model (OQ-13) and the legacy
  paid-course cut-over (OQ-17) are resolved by the Clean-Slate Decisions.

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
- **Legacy coupling:** the Lab-to-Academy dependency in the current
  implementation is documented (Lab spec §24.1, §32; Inventory §6) but **not yet
  removed**. It is **settled for retirement** together with the whole legacy Lab
  (Clean-Slate D6). The V2 Lab is built fresh, not refactored from it.

---

## 6. Legacy / transition state

The following are **settled for retirement** (Clean-Slate D1–D10). They are
not accidental architecture decisions and not historical anchors. They remain in
the codebase **only until the clean-slate implementation tasks remove them**.
They are then deleted, not migrated or preserved; Git history is the only record.
**Do not modify them outside such a task.** The complete component-level map is
the [Legacy Retirement Inventory](WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md).

| Area | Legacy state | Reference |
|---|---|---|
| Academy-dependent Lab eligibility | `app/services/lab_eligibility.py` requires an active or completed Academy `Enrollment`/`AcademyEnrollmentTerm`. It is used by `GET /students/{id}/lab-eligibility`, Lab enrollment creation, Lab order and renewal creation, and post-payment activation. | Lab spec §24.1, §32 C1 |
| Lab anchored on Academy records | Lab membership is an `Enrollment` of a legacy `Student` in a `LAB` `Product`. | Lab spec §29.1, §32 C4 |
| Lab billing/subscription structures | `BillingOrder` → `Payment` → `MembershipPeriod`, with `Subscription` as the period container. They are keyed to `enrollment_id` / `subscription_id`. | Lab spec §6, §29.1 |
| Hard-coded Lab price | The ₹4,999 price is enforced by a DB check constraint (`ck_billingorder_purpose_amount`), by `LAB_LAUNCH_PRICE`, in product/enrollment validation, in the seed data and in frontend copy. | Lab spec §32 C3 |
| Lab consent framing | The risk acknowledgement is titled "Third-Party Provider Acknowledgement". | Lab spec §9.8, §32 C5 |
| Public Lab positioning | `frontend/src/pages/public/Lab.jsx` and `labContent.js` present "Funded Trader Preparation" exclusively for Academy students. | Lab spec §32 C2 |
| Legacy paid Academy | The three-month paid course is built on `Student`, `Cohort`, `Enrollment`, `AcademyEnrollmentTerm`, course-fee `BillingOrder`/`Payment`, per-enrollment consent PDFs, `AcademySession`/`Attendance`, and the matching routes, services and admin pages. | Academy spec §22–§23 |
| Public Academy positioning | The current public Academy page markets a paid programme, which contradicts v2. | Academy spec §22.6 |
| Retired evaluation/reward | `EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment` and `Reward` are archived and read-only; their write routes return 410. | [legacy-evaluation-reward-archive.md](legacy-evaluation-reward-archive.md) |
| Stale architecture doc | `docs/architecture/target-architecture.md` describes an older product set. | Academy spec §22.7 |
| Legacy docs | `wolvs-lab-foundation.md`, `wolvs-lab-membership-lifecycle.md` and `wolvs-lab-frontend-handoff.md` describe the Academy-gated, payout-readiness Lab. | Lab spec §29.5 |

Legacy tests pin legacy behaviour (e.g. `tests/test_lab_foundation.py` pins
Academy-based Lab eligibility). They are removed together with that behaviour
in the clean-slate implementation. Retained infrastructure tests are re-pointed
away from legacy models/routes (Clean-Slate D11).

---

## 7. Completed engineering foundation (Tasks 01–04)

| Task | What was established |
|---|---|
| 01 | Alembic is the schema authority. An empty PostgreSQL database is built by `alembic upgrade head` alone: the root revision `f38950098cb3` now creates the original schema. Bootstrap/verification scripts were updated. `tests/test_postgres_migrations.py` was added. The GitHub Actions workflow `.github/workflows/backend-tests.yml` was added with two jobs, SQLite pytest and PostgreSQL migrations, running on pushes to `dev`/`main` and on PRs targeting them. See [academy-database-provisioning.md](academy-database-provisioning.md). |
| 02 | Migration `a3f1c9e7b2d4` renamed `adminuser` → `useraccount` in place, replaced `is_active` with `status` (`ACTIVE`/`DISABLED`), lower-cased emails with a CHECK, and added `userrole` (ADMIN granted to pre-existing accounts). JWT (HS256, `sub` + `exp`) is issued via `/auth/login` and `/auth/token`, with `/auth/me`. Status and roles are re-read on every request. There is no public registration; accounts are provisioned by `create_admin` / `services/identity.py`. See [identity-and-authentication.md](identity-and-authentication.md). |
| 03 | Migration `b8d3e6f1a2c5` added a nullable, unique `student.user_id` → `useraccount.id` with a deterministic, ambiguity-refusing backfill. It added `services/academy_participants.py` for resolution, reconciliation and explicit linking, and `python -m app.scripts.reconcile_student_identities` (dry run, `--apply`, `--link-student/--to-user`). `student_id` remains a legacy Academy-domain identifier. See [identity-product-participant-boundary.md](identity-product-participant-boundary.md). |
| 04 | Request layering: authentication → platform role → domain participation → resource rules. It added `require_any_role`, `require_role`, `get_current_admin` and `app/core/academy_access.py` (`require_academy_participant`, `ensure_own_student` → 404 for others' records). The route audit found 124 routes: 114 admin, 1 identity, 9 public. Tests cover 401/403 semantics, route-guard inventory and import boundaries (the identity layer imports no product module). No schema change. See [authorization-boundaries.md](authorization-boundaries.md). |

Known foundation debt recorded in Task 04:

- every operational route is ADMIN-only;
- no rate limiting on public `POST /leads` / `POST /waitlist`;
- no individual token revocation;
- audit columns keep historical `*_admin_id` names.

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
| Public account creation for Academy (and self-serve Lab) participants | Academy OQ-1; Lab LOQ-8 |
| Lab billing, tax/GST, payment, renewal and refund model | Lab LOQ-1 |
| Lab admission / joining model | Lab LOQ-8 |
| Lab agreement / terms mechanism and text | Lab LOQ-2 |
| Lab instructor/mentor operating model (staffing, review cadence) | Lab LOQ-11 |
| Exact Lead domain shape; whether `AdmissionAppointment` is retired or replaced | Clean-Slate D7, D8 |
| Whether V2 needs document uploads (fate of the document-security pipeline) | Clean-Slate D9 |
| Payment provider selection (after the V2 billing model) | Clean-Slate D10; Lab LOQ-1 |
| Migration reset execution: baseline contents, CI sequencing, dev DB recreation | Clean-Slate D3, §13 |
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
10. **Migrations.** The active lineage is reset **once**, to a fresh V2 baseline,
    during the pre-production clean-slate reset (Clean-Slate D3). From that
    baseline on, migrations are additive and reviewed and applied revisions are
    not edited. No legacy (pre-production) rows are preserved.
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

0. **Clean-slate implementation:**
   - Retire the legacy domains, in the working order evaluation/reward → legacy
     Lab and Academy→Lab coupling → legacy Academy → shell decoupling
     (Inventory §15).
   - Reset to a fresh V2 migration baseline (Clean-Slate D3).
   - Replace count-based tests (D11).
1. Academy domain model & persistence design (from the Academy spec, on the
   identity foundation only)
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

| Source | Authority for |
|---|---|
| [WOLVSTREET_Product_Architecture_v2.md](WOLVSTREET_Product_Architecture_v2.md) | Ecosystem and product-architecture source of truth. Changes to product direction happen here first. |
| [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md) | Academy product source of truth |
| [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md) | Lab product source of truth |
| [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) | Clean-slate / legacy-retirement decisions (D1–D11); these override preservation language anywhere else |
| [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md) | Component-level retirement map (superseded by the decisions where they differ) |
| `WOLVSTREET_Phase2_Engineering_State.md` (this document) | Current engineering checkpoint and status |
| Technical notes (`identity-and-authentication.md`, `identity-product-participant-boundary.md`, `authorization-boundaries.md`, `academy-database-provisioning.md`, …) | How the completed foundation is implemented |
| Git history | Implementation history |
| Chat / conversation | Reasoning and temporary working context. **Not** the durable source of truth; anything decided in conversation must be written into the documents above to count. |

---

*End of Phase 2 engineering-state checkpoint.*
