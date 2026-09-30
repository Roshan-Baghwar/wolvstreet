# WOLVSTREET — Pre-Production Clean-Slate Decisions

**Status:** Architectural/engineering decision record (Phase 2, Task 09). Documentation only.
**Baseline:** `dev` at `051c52d` (after PR #47).
**Builds on:** [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md) (Task 08).
**Aligned documents:** [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md),
[WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md),
[WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md),
[WOLVSTREET_Phase2_Engineering_State.md](WOLVSTREET_Phase2_Engineering_State.md),
[identity-product-participant-boundary.md](identity-product-participant-boundary.md).

---

## 1. Purpose

Record, durably and in one place, the decisions that let WOLVSTREET remove its
obsolete legacy business architecture before building the V2 Academy and Lab
domains. Align the source-of-truth documents so they no longer require that
architecture to be preserved.

This record **decides direction**. It does not delete code, change the schema,
reset migrations, or design the V2 Academy or Lab domains. Those are later
tasks (§12).

---

## 2. Pre-production status

- WOLVSTREET is **pre-production**. **[repo]**
- The existing database rows, local files under `backend/storage/`, seeds and
  fixtures are **development/test data only**. **[repo]**
- There is **no production data**, no customer migration requirement, and no
  backward-compatibility requirement for the existing business model. **[repo]**

---

## 3. Clean-slate principle (D1 — SETTLED)

> WOLVSTREET is pre-production. Obsolete legacy business models, domain
> entities, services, APIs, frontend flows, database structures and supporting
> code may be completely removed when they conflict with the WOLVSTREET V2
> architecture. We do not preserve legacy architecture merely for backward
> compatibility. WOLVSTREET V2 is the authoritative business model.

Therefore, during the clean-slate implementation:

- obsolete legacy domain models may be removed;
- obsolete database tables may be dropped;
- obsolete migrations may be replaced/reset as part of the V2 schema reset (§5);
- obsolete APIs may be removed;
- obsolete frontend flows may be removed;
- obsolete tests, fixtures and seeds may be removed;
- no compatibility layer is required solely to preserve the old business model.

**This is not permission to delete valid shared infrastructure.** Shared
technical infrastructure is retained when it remains valid and useful to V2.
That covers `UserAccount`/`UserRole`, JWT authentication, `deps.py`
authorisation and domain-access layering, Alembic/database provisioning
infrastructure, health/readiness, settings validation, CORS/trusted-host/safe
error middleware, CI, and the admin/public frontend shells (Task 08 inventory
§10). **[repo]**

**Git history** preserves the old implementation for historical reference. The
active application does not. **[repo]**

---

## 4. V2 authority (D2 — SETTLED)

- When legacy implementation conflicts with the V2 product/architecture
  documents, **V2 wins**. **[v2]**
- Legacy code, tables and tests are **evidence**, not requirements. They are
  never a reason to shape a V2 domain.
- Future Academy and Lab engineering is designed from the V2 specifications,
  **not** from legacy schema constraints.

---

## 5. Migration strategy (D3 — SETTLED DIRECTION)

**Direction:** a **fresh V2 migration baseline**. The active Alembic lineage is
reset so that it describes the V2 schema rather than an abandoned business
model.

| Point | Decision | Tag |
|---|---|---|
| Git history | Preserved. Old migration files remain visible in history. | [repo] |
| Active migration lineage | May be reset/rebuilt. The current 20-revision chain (root `f38950098cb3` → head `b8d3e6f1a2c5`) is not carried forward as the V2 lineage. | [assumption] (direction settled; exact form in the reset task) |
| Dev/test databases | Recreated from scratch against the new baseline. | [assumption] |
| Production migration path | Not required (none exists). | [repo] |
| Frozen snapshot `alembic/bootstrap_e12a4b6c8d90.sql` | Not carried forward. | [assumption] |
| Retained infrastructure schema | `useraccount` / `userrole` (and their enums) are part of the new baseline in their current shape. The exact baseline contents are decided in the reset task. | [assumption] |
| Engineering rule "applied revisions are never edited" | Superseded **for this one pre-production reset**. After the V2 baseline exists, migrations are again additive and reviewed. | [assumption] |

The actual reset/rebuild happens in a **later engineering task**. Task 09
performs no migration change. What the reset task must decide is in §13.

---

## 6. Domain retirement decisions

### 6.1 `Student` (D4 — SETTLED)

- `Student` is a legacy Academy concept. It is **not a historical anchor** for
  V2 and is **retired completely**. **[v2; repo]**
- `student.user_id` and its reconciliation tooling
  (`services/academy_participants.py`, `scripts/reconcile_student_identities.py`)
  retire with it. Task 03's *principle* (identity ≠ product participation;
  each domain owns its participant record keyed by `user_id`) is retained.
  Its `Student` *mechanism* is not.
- The new Academy must not depend on `Student → Enrollment → AcademyEnrollmentTerm`.
- The future Academy participant is designed cleanly on the identity
  foundation: `UserAccount → Academy-owned participant`. Its exact shape belongs
  to the Academy domain-design task. **[assumption]**

### 6.2 Legacy Academy model (D5 — SETTLED FOR RETIREMENT)

These are not authoritative for V2 and may be completely removed in the
clean-slate reset **[v2]**:

- `Student`
- `Cohort` (Academy use)
- `Enrollment`
- `AcademyEnrollmentTerm` / `AcademyLifecycleEvent`
- legacy `AcademySession`
- legacy `Attendance`
- legacy Academy billing: `BillingOrderPurpose.ACADEMY_COURSE_FEE`,
  `academy_billing`, `course_payment`, the Academy use of `Payment`
- legacy Academy product/course structures: `Product` / `ProductType.ACADEMY`,
  the three-month course
- legacy Academy consent tied to the old model: per-enrollment
  `LegalConsent` and the Academy document types

The V2 Academy is designed from its product specification. It is not adapted
around these tables.

### 6.3 Legacy Lab model and Academy coupling (D6 — SETTLED FOR RETIREMENT)

Retire **[v2]**:

- Academy-based Lab eligibility (`services/lab_eligibility.py`,
  `GET /students/{id}/lab-eligibility`, and every coupling site in Task 08
  inventory §6.2)
- Lab-as-`Enrollment` of a `Student`
- legacy subscription structures (`Subscription`, the `MembershipPeriod` container
  model)
- the legacy billing activation flow (Lab `BillingOrder`/`Payment`/settlement as
  currently keyed and gated)
- legacy funded-provider assumptions (e.g. "Third-Party Provider"
  acknowledgement framing, funded-trader positioning)
- old evaluation/reward concepts (`EvaluationCycle`, `EvaluationAttempt`,
  `EvaluationRetryPayment`, `Reward`, the legacy archive)
- any Lab access rule requiring Academy participation

*Behaviours* the Lab specification already defines (for example immutable
half-open entitlement periods and calendar-month clamping) remain **product
requirements in the Lab spec**. They are rebuilt in the V2 Lab domain, not
preserved as legacy code. **[v2]**

---

## 7. Academy independence

- Academy V2 is free, open and event-based. Its entities and rules are defined in
  the Academy specification. **[v2]**
- Academy has no architectural dependency on legacy tables, and no
  compatibility obligation towards legacy paid-course data. **[v2]** (this
  record)
- Academy participation never creates, gates or feeds Lab membership. **[v2]**

---

## 8. Lab independence

- Lab V2 is an independent paid development product keyed on
  `UserAccount → Lab-owned membership`. **[v2]**
- Academy → Lab is an **optional product progression**, not an architectural
  dependency. **[v2]**
- No Lab V2 rule, table or service reads Academy data to decide membership,
  access, billing or pricing. **[v2]**
- The legacy Lab implementation is not refactored into V2. The V2 Lab is built
  fresh from its specification. **[assumption]**

---

## 9. Lead / AdmissionAppointment decisions

### 9.1 Lead (D7 — WORKING DECISION)

- The **legacy `Lead` implementation is retired completely** (executed in
  Task 10): no `lead` table, no `/leads` routes, no compatibility layer. The
  possibility of a future capability is **not** a reason to retain the legacy
  implementation. **[repo]**
- The possibility of a future **neutral enquiry / CRM-style `Lead`** (a
  prospective relationship or contact) remains **open**. **[assumption]**
- Any future Lead is detached completely from the obsolete model:
  - no `Student` dependency;
  - no `POST /leads/{id}/convert` → Student;
  - no Academy `Enrollment` dependency;
  - no legacy `ProductType` coupling (`interested_in` must not be typed by the
    retiring product enum);
  - no automatic Academy/Lab membership semantics.
- Whether such a capability is built, and its exact domain shape (fields,
  statuses, interest vocabulary, public capture flow), is a later
  product/domain decision with its own scoped task. Task 10 introduces no Lead
  schema. **[open]**
- Until then, the public enquiry sections are a **temporary email (mailbox)
  contact fallback**, not a V2 enquiry architecture. **[repo]**

### 9.2 AdmissionAppointment (D8 — WORKING DECISION)

- The current `AdmissionAppointment` is treated as **legacy**. It is coupled to
  the old admission/student counselling flow. **[assumption]**
- It is a **candidate for retirement** in the clean-slate implementation,
  unless a V2 product/operations requirement explicitly asks for appointment
  scheduling. **[open]**
- It must not constrain the new architecture. It is neither implemented nor
  deleted in Task 09.

---

## 10. Infrastructure decisions

### 10.1 Document-security / PDF / ClamAV pipeline (D9 — WORKING DECISION)

- The pipeline (`consent_storage.py`, `document_security.py`,
  `pdf_security.py`, `malware_scanner.py`, `consent_security_reconciliation.py`,
  `pypdf`, the ClamAV/consent settings, and the staging/production
  consent-storage startup check in `app/main.py` / `app/core/config.py`) exists
  primarily for obsolete consent/document-upload flows. **[repo]**
- No V2 requirement currently justifies carrying it forward. It is **candidate
  legacy infrastructure for retirement**. **[assumption]**
- It may be rebuilt if V2 introduces an actual upload requirement (Academy OQ-11,
  Lab LOQ-2/LOQ-16). **[open]**
- If it is retired, the staging/production startup and settings requirements
  that depend on it must be removed in the same change. **[repo]**

### 10.2 Razorpay (D10 — WORKING DECISION)

- The existing integration (`core/razorpay_client.py`, the `razorpay` package,
  `RAZORPAY_*` settings/validators, and the `POST /webhooks/razorpay` handler)
  is **candidate legacy infrastructure**. **[assumption]**
- It is not authoritative and must not dictate V2 billing architecture.
- Payment integration is selected **after** the V2 Lab billing model is
  designed (Lab LOQ-1). **[open]**

### 10.3 Retained infrastructure

These are unchanged by this record **[repo]**:

- **Identity and authorisation:** `UserAccount`, `UserRole`, `AccountStatus`,
  `IdentityRole`, `app/core/deps.py`, `security.py`, `services/identity.py`,
  `routes/auth.py`, `schemas/auth.py`.
- **Platform services:** `routes/health.py`, `config.py`, `time.py`,
  the `main.py` middleware, Alembic `env.py`, `scripts/bootstrap_database.py`,
  `scripts/create_admin.py`.
- **Tests and CI:** `tests/identity_helpers.py`, `tests/conftest.py`, and the CI
  workflow.
- **Frontend:** the admin/public frontend shells.

Their legacy couplings are listed in Task 08 inventory §10 and are cleaned up
by the implementation tasks.

---

## 11. Testing philosophy (D11 — SETTLED)

- Tests validate **behaviour and architectural guarantees**, not historical
  implementation counts.
- An assertion such as "there must be exactly 114 admin routes"
  (`tests/test_identity_auth.py`) is **not** a durable invariant.
- Durable tests verify, for example:
  - protected routes require the correct authorisation;
  - public routes remain public only where intended;
  - domain access boundaries are enforced;
  - prohibited cross-domain dependencies are absent where such checks are
    appropriate (identity imports no product module, and Lab imports no Academy
    module).
- Legacy tests are removed with the behaviour they pin. Infrastructure tests are
  retained and re-pointed away from legacy sample models/routes.
- Test changes belong to the cleanup implementation tasks. Task 09 changes no
  tests.

---

## 12. Consequences for upcoming engineering tasks

1. **Clean-slate implementation task(s)** remove the legacy domains, following
   the order in Task 08 inventory §15. Removal proceeds evaluation/reward → legacy
   Lab and Academy→Lab coupling → legacy Academy → shell decoupling. That order
   is a working plan **[assumption]**.
2. **V2 migration baseline task** resets the active Alembic lineage (§5),
   updates the Postgres migration tests and CI job, and recreates dev/test
   databases. With a fresh baseline, per-slice drop revisions are unnecessary.
   The "models ↔ schema" CI check is satisfied at the reset point. How to keep CI
   green between code removal and the reset is decided in that task. **[assumption]**
3. **Test cleanup** replaces count-based route assertions with structural
   guarantees (§11), and re-points retained tests (UTC-time samples, readiness
   probes, identity migration smoke tests) away from legacy models and routes.
4. **Frontend** removes legacy admin screens and reduces the admin shell to a
   neutral state until V2 screens exist. The interim near-empty admin console is
   accepted because the system is pre-production **[assumption]**.
5. **Academy domain design** starts from the Academy specification on the
   identity foundation only.
6. **Lab domain design** starts from the Lab specification on the identity
   foundation only.
7. **Documentation**: legacy docs listed in Task 08 inventory §9.5 are retired
   or labelled in the cleanup tasks. The identity/authorisation technical notes
   are updated when the code they describe changes.

---

## 13. Explicitly deferred decisions

Not decided by Task 09 **[open]**:

- **Academy:** the exact database schema, and the exact participant schema.
- **Accounts:** public registration and account creation (Academy OQ-1, Lab LOQ-8).
- **Academy implementation:** events and sessions.
- **Lab:** the database schema, membership implementation, billing model
  (LOQ-1), payment-provider selection (D10), agreement mechanism (LOQ-2), and
  instructor model (LOQ-11).
- **Lead:** the exact shape (D7); whether `AdmissionAppointment` is retired or
  replaced (D8).
- **Document uploads:** whether V2 needs any (D9).
- **Other products:** Floor, Mind and Intelligence implementations.
- **Notifications.**
- **Frontend:** the redesign, and the replacement public/legal copy (with legal
  review, Lab LOQ-28).
- **Migration reset execution:**
  - the exact baseline contents;
  - whether `lead` survives in the baseline;
  - the CI sequencing across the reset;
  - dev database recreation;
  - the fate of the `ck_useraccount_email_lowercase` / legacy-named FK
    constraints.
- **Deletion itself:** legacy code deletion, test deletion, database reset.

---

## 14. Decision taxonomy

| Tag | Meaning in this record |
|---|---|
| **[v2]** | Settled by the V2 architecture/product specifications. |
| **[repo]** | Confirmed by the current repository state. |
| **[assumption]** | A working assumption used for planning. It is not a settled requirement and may change on review. |
| **[open]** | Intentionally unresolved; needs a later decision. |

The **status column below is authoritative** for whether a decision is settled.
Inline tags describe the basis of individual statements. For example, D3's
direction is settled, while its execution details are tagged `[assumption]`
until the reset task.

Decision status summary:

| ID | Decision | Status |
|---|---|---|
| D1 | Pre-production clean slate | **SETTLED** |
| D2 | V2 is authoritative | **SETTLED** |
| D3 | Fresh V2 migration baseline | **SETTLED DIRECTION** (execution deferred) |
| D4 | `Student` retired; not a historical anchor | **SETTLED** |
| D5 | Legacy Academy model retired | **SETTLED FOR RETIREMENT** |
| D6 | Legacy Lab model and Academy coupling retired | **SETTLED FOR RETIREMENT** |
| D7 | Legacy `Lead` retired; a future neutral enquiry/`Lead` capability stays open, detached from the legacy model | **WORKING DECISION** (legacy retired in Task 10; future capability and shape open) |
| D8 | `AdmissionAppointment` is legacy, a retirement candidate | **WORKING DECISION** |
| D9 | Document-security pipeline is a retirement candidate | **WORKING DECISION** |
| D10 | Razorpay is a retirement candidate; not authoritative | **WORKING DECISION** |
| D11 | Behaviour/guarantee tests, not route counts | **SETTLED** |

### 14.1 Effect on the Task 08 inventory

Where it conflicts, this record **supersedes** the Task 08 inventory:

- Inventory §17 items 1–5 and 8 are decided here (D1–D4, D7–D11).
- Inventory R2 (migration strategy) is resolved as option (b), a fresh baseline
  (D3).
- R1/R5 are resolved as D7/D8 working decisions.
- R3 is resolved as D9 and R4 as D10.
- Items 6 (admin console interim state) and 7 (public content approval) remain
  as §12.4 and §13.

The inventory's component classifications remain the working map for the
cleanup tasks.
