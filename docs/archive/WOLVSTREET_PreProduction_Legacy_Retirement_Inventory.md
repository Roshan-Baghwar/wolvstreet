> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# WOLVSTREET — Pre-Production Legacy Retirement Inventory

**Status:** Read-only inventory (Phase 2, Task 08). Nothing is deleted by this document.
**Baseline inspected:** `dev` at `bf7e6bf` (after PR #46). Alembic head `b8d3e6f1a2c5`.
**Scope:** backend (`backend/`), frontend (`frontend/`), migrations, tests, scripts, local storage, CI, docs.

> **Task 09 update.** The approval items in §17, and REVIEW items R1–R4 in §14,
> are decided in
> [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](../WOLVSTREET_PreProduction_Clean_Slate_Decisions.md):
> - R2 is resolved as a fresh V2 migration baseline (D3).
> - R1/R5 are working decisions D7/D8.
> - R3 is D9; R4 is D10.
> - The spec conflicts listed in §2.1 are corrected.
>
> Where this inventory and the decision record differ, the decision record wins.
> The component classifications below remain the working map for the
> clean-slate implementation.

---

## 1. Purpose

Identify exactly which obsolete legacy Academy/Lab business code, schema, UI,
tests, scripts and docs must disappear before the V2 Academy domain is
designed. It also identifies which pieces are still-valid shared
infrastructure and must stay.

This document **classifies**. It does not design the V2 Academy or Lab domains
and does not perform any deletion.

---

## 2. Pre-Production Clean-Slate Principle

> WOLVSTREET is pre-production. Obsolete legacy business models, domain
> entities, services, APIs, frontend flows, database structures and supporting
> code may be completely removed when they conflict with the WOLVSTREET V2
> architecture. We do not preserve legacy architecture merely for backward
> compatibility. WOLVSTREET V2 is the authoritative business model.

Consequences applied throughout this inventory:

- Existing database rows, local PDFs in `backend/storage/` and seed data are
  **development/test artifacts**. There is no production-data migration or
  historical-preservation requirement.
- `Student`, `Enrollment`, `Cohort`, `AcademyEnrollmentTerm`, legacy sessions
  and attendance, course-fee and Lab billing, `Subscription`, consent-per-enrollment,
  Academy-based Lab eligibility and evaluation/reward are **not** kept as
  historical anchors.
- Obsolete **business/domain** code is distinguished from valid **shared
  infrastructure**. The following stay even though they predate V2:
  `UserAccount`/`UserRole`, JWT authentication, `deps.py` authorisation,
  Alembic and database infrastructure, health/readiness, settings validation,
  and the admin/public frontend shells.

### 2.1 Conflict with current documents (requires approval, §17)

The principle **supersedes** preservation language in the current authoritative
documents. Those documents are not edited by this task:

| Document | Preservation language now superseded |
|---|---|
| `WOLVS_Academy_Product_Specification.md` | §12.2 "`Student` becomes read-mostly legacy history"; §23 DEPRECATE (not remove) for `Student`, `Enrollment`, `AcademyEnrollmentTerm`, billing, consent; BR-12 "legacy history is resolved through `Student.user_id`"; OQ-13/OQ-17 framing |
| `WOLVS_Lab_Product_Specification.md` | §29 MIGRATE/HISTORICAL for Lab `Enrollment`, `Subscription`, billing rows; LB-59 "legacy Lab financial rows … never rewritten"; LOQ-27 "honour all paid periods"; §6 "Existing financial rows are never rewritten" |
| `WOLVSTREET_Phase2_Engineering_State.md` | §6 "remain … intentionally until scoped tasks replace them"; §9 rule 10 "applied revisions are never edited; historical financial or legal rows are never rewritten" |
| `identity-product-participant-boundary.md` | "Why `Student` is not deleted or renamed yet"; `student.user_id` as the Academy participant link |

---

## 3. V2 Source-of-Truth Documents

| Document (actual path) | Role |
|---|---|
| `docs/WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md` | Ecosystem/product architecture |
| `docs/WOLVS_Academy_Product_Specification.md` | Academy product behaviour |
| `docs/WOLVS_Lab_Product_Specification.md` | Lab product behaviour |
| `docs/WOLVSTREET_Phase2_Engineering_State.md` | Engineering checkpoint |

The task brief names these as `WOLVSTREET_Academy_Product_Specification.md` and
`WOLVSTREET_Lab_Product_Specification.md`. **Those paths do not exist**; the
files are prefixed `WOLVS_`.

---

## 4. Legacy Academy Inventory

The legacy Academy is a **paid, staff-operated, three-calendar-month cohort
programme**:

```text
Student → Enrollment(Product ACADEMY, Cohort) → LegalConsent ×3 (signed PDF)
        → BillingOrder(ACADEMY_COURSE_FEE) → Payment → AcademyEnrollmentTerm
        → AcademySession(Cohort) / Attendance(Enrollment) → complete/withdraw
```

V2 Academy is free, event-based and keyed on `UserAccount` (Academy spec §6–§12).
None of the legacy chain carries into V2.

### 4.1 Models (`backend/app/models/`)

| Model (table) | File | What it does | Depends on / depended on by | Kind | Class | V2 replacement |
|---|---|---|---|---|---|---|
| `Student` (`student`) | `academy.py` | Legacy participant with its own unique email and required phone; nullable unique `user_id` → `useraccount.id` | ← `enrollment.student_id`; used by `lab_eligibility`, `academy_participants`, `academy_access`, leads convert, dashboard, evaluation lifecycle | Domain | **RETIRE** | Academy participant record keyed by `user_id` (to be designed) |
| `Cohort` (`cohort`) | `academy.py` | Training batch (name, city, dates, capacity) | ← `enrollment.cohort_id`, `academysession.cohort_id`, `academyenrollmentterm.source_cohort_id` | Domain | **RETIRE** | Academy Event (Academy); Lab cohort is a separate Lab concept |
| `Enrollment` (`enrollment`) | `enrollment.py` | Student × Product × Cohort, status, fee snapshot. **Shared by Academy and Lab** | → student, product, cohort; ← 11 FKs (§7.3) | Domain | **RETIRE** | Academy Registration; Lab member record |
| `Product` (`product`) | `product.py` | Catalog with price, billing cycle, duration | ← `enrollment.product_id`; read by DB triggers | Domain | **RETIRE** | None (Academy is free; Lab price is configuration, Lab spec §6) |
| `AcademyEnrollmentTerm` (`academyenrollmentterm`) | `academy_lifecycle.py` | 3-month access term | → enrollment, cohort, useraccount ×2 | Domain | **RETIRE** | None |
| `AcademyLifecycleEvent` (`academylifecycleevent`) | `academy_lifecycle.py` | Append-only enrollment lifecycle log | → enrollment, term, useraccount | Domain | **RETIRE** (pattern reusable) | V2 Academy audit trail (design task) |
| `AcademySession` (`academysession`) | `academy_operations.py` | Cohort session, local date and naive time | → cohort; ← attendance | Domain | **REPLACE** | Academy Session under Event (UTC + IANA tz) |
| `Attendance` (`attendance`) | `academy_operations.py` | Per (session, enrollment) PRESENT/ABSENT/LATE/EXCUSED | → academysession, enrollment | Domain | **REPLACE** | Academy session attendance per registration |
| `LegalConsent`, `ConsentTemplateVersion`, `ConsentArtifact`, `ConsentAuditEvent`, `ConsentArtifactSecurityEvent` | `academy_flow.py` | Signed-PDF consent per enrollment, template registry, artifacts, audit, security events | → enrollment, useraccount; PG triggers | Domain (+ document-security infra) | **RETIRE** (per-enrollment workflow); document pipeline → **REVIEW** (§14) | Academy OQ-4 click-through (undecided); Lab LOQ-2 (undecided) |
| `Payment` (`payment`) | `academy_flow.py` | Settlement row keyed to `enrollment_id` | → enrollment, billingorder, useraccount | Domain | **RETIRE** | Lab-owned billing (Lab spec §6, to be designed) |
| `BillingOrder` (`billingorder`) | `lab_membership.py` | Purpose-aware order (Academy course fee **and** Lab) | → enrollment, subscription, useraccount; PG triggers; hard-coded 4999 check | Domain | **RETIRE** (Academy purpose) / **REPLACE** (Lab) | Lab-owned billing order keyed to Lab member |
| `Subscription` (`subscription`) | `subscription.py` | Legacy monthly container; Lab period container | → enrollment; ← billingorder, membershipperiod | Domain | **RETIRE** | Lab member lifecycle (Lab spec §9) |
| `Lead` (`lead`) | `lead.py` | Public enquiry; `interested_in: ProductType` | ← admissionappointment | CRM | **REVIEW** (§14) | — |
| `AdmissionAppointment` (`admissionappointment`) | `admission_appointment.py` | Admin-scheduled counselling per lead | → lead, useraccount | CRM | **REVIEW** (§14) | — |
| Evaluation/reward: `EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment`, `Reward` | `academy_flow.py` | Retired funded-evaluation and reward programme (already 410 on write) | → enrollment, evaluationcycle; PG read-only triggers | Domain | **RETIRE** | None (v2 §41.8) |

Legacy enums in `enums.py`, all **RETIRE**:

- `EnrollmentStatus`, `AcademyTermSource`, `AcademyLifecycleEventType`, `AcademySessionStatus`, `AttendanceStatus`
- `PaymentStatus`, `PaymentSource`, `BillingCycle`, `SubscriptionStatus`, `BillingOrderPurpose`, `BillingOrderStatus`
- `ConsentDocumentType`, `ConsentTemplateStatus`, `ConsentStatus`, `ConsentCaptureMethod`, `ConsentIntegrityStatus`, `ConsentArtifactSecurityStatus`, `ConsentArtifactKind`, `ConsentSecurityEventType`, `ConsentAuditEventType`
- `EvaluationStatus`, `EvaluationRetryPaymentStatus`, `EvaluationPhase`

`ProductType`, `LeadStatus`, `AppointmentMode` and `AppointmentStatus` are
**REVIEW**. `AccountStatus` and `IdentityRole` are **RETAIN**.

### 4.2 Services and core (`backend/app/services/`, `backend/app/core/`)

| Module | What it does | Kind | Class | Note |
|---|---|---|---|---|
| `services/academy_lifecycle.py` | Term creation/activation/completion/withdraw/reconcile; **calls `evaluate_lab_eligibility`** in its lifecycle projection (line 335/357) | Domain | **RETIRE** | Also an Academy→Lab coupling site (§6) |
| `services/enrollment_activation.py` | Readiness/activation for Academy **and Lab** (`LAB_REQUIRED_CONSENT_TYPES`) | Domain | **RETIRE** | |
| `services/enrollment_guards.py` | Enrollment locking, consent writability, `require_lab_finance_supported` | Domain | **RETIRE** | |
| `services/academy_billing.py` | Course-fee orders, settlement, reconcile | Domain | **RETIRE** | |
| `services/course_payment.py` | Legacy course payment helpers | Domain | **RETIRE** | |
| `services/academy_operations.py` | Session timing (hard-coded `Asia/Kolkata`), attendance due; `academy_local_now` also used by evaluation lifecycle | Domain | **RETIRE** | |
| `services/academy_participants.py` | `Student` ↔ `UserAccount` resolution/reconciliation (Task 03) | Domain bridge | **RETIRE** | Goes with `Student` |
| `services/subscription.py` | Legacy generic subscription advance | Domain | **RETIRE** | |
| `services/evaluation_lifecycle.py` | Legacy evaluation projection | Domain | **RETIRE** | |
| `services/consent.py`, `consent_reconciliation.py` | Per-enrollment consent rules (Academy + Lab types) | Domain | **RETIRE** | |
| `services/consent_storage.py`, `document_security.py`, `pdf_security.py`, `malware_scanner.py`, `consent_security_reconciliation.py` | Private storage, quarantine, PDF structural validation, ClamAV scanning | Infrastructure used only by consent | **REVIEW** | §14 R3 |
| `services/admission_appointments.py` | Appointment scheduling for leads | CRM | **REVIEW** | §14 R1 |
| `core/academy_access.py` | `require_academy_participant` (resolves `Student`), `ensure_own_student` | Domain access | **REPLACE** | V2 Academy access module over the V2 participant record; the *pattern* is retained |
| `core/product_operations.py` | Product-type write-path policy (Academy/Lab/Floor) | Domain | **RETIRE** | Obsolete once `Product`/`Enrollment` are gone |
| `core/evaluation_policy.py` (`EVALUATION_FEE`) | Legacy evaluation fee | Domain | **RETIRE** | |
| `core/legacy_retirement.py` | 410 responses for retired evaluation/reward writes | Domain | **RETIRE** | Unneeded once the routes are deleted |
| `core/razorpay_client.py` | Razorpay payment-link client | Integration infra | **REVIEW** | §14 R4 |

### 4.3 API routes (`backend/app/api/routes/`, all registered in `app/main.py`)

| Router file | Endpoints | Class |
|---|---|---|
| `students.py` | `POST/GET /students`, `GET /students/{id}`, `GET /students/{id}/lab-eligibility` | **RETIRE** |
| `cohorts.py` | `POST/GET /cohorts`, `GET /cohorts/management/summaries`, `GET/PATCH /cohorts/{id}`, `GET /cohorts/{id}/summary` | **RETIRE** |
| `enrollments.py` | `GET /enrollments/management`, `POST/GET /enrollments`, `GET /enrollments/{id}`, `GET /enrollments/{id}/readiness`, `PATCH /enrollments/{id}/status` | **RETIRE** |
| `academy_lifecycle.py` | `GET /enrollments/{id}/academy-lifecycle`, `POST /enrollments/{id}/withdraw`, `POST …/academy-lifecycle/reconcile-term`, `POST /admin/academy-lifecycle/reconcile` | **RETIRE** |
| `academy_operations.py` | `POST/GET /cohorts/{id}/sessions`, `GET /academy/sessions/{id}`, `PATCH …/status`, `GET …/roster`, `POST …/attendance`, `PATCH /attendance/{id}` (+ `GET /students/{id}/attendance`) | **RETIRE** |
| `academy_billing.py` | `GET /enrollments/{id}/academy-billing`, `POST /enrollments/{id}/academy-billing-orders`, `POST /academy-billing-orders/{id}/manual-settlement`, `…/payment-link`, `POST /admin/academy-billing/reconcile` | **RETIRE** |
| `consents.py` (3 routers) | `/consent-templates` (create, list, get, publish, retire, document); `/enrollments/{id}/consents` (+ `/upload`, 410 legacy URL route); `/consents` (list, security reconcile, get, verify, reject, audit-events, integrity, document) | **RETIRE** |
| `payments.py` | `POST/GET /enrollments/{id}/payments`, `PATCH /payments/{id}/status` | **RETIRE** |
| `gateway.py` | `POST /enrollments/{id}/payments/link` | **RETIRE** |
| `subscriptions.py` | `POST/GET /enrollments/{id}/subscription`, `PATCH /subscriptions/{id}/status`, `POST /subscriptions/{id}/generate-link` | **RETIRE** |
| `products.py` | `POST/GET /products`, `GET /products/management/summaries`, `GET/PATCH /products/{id}`, `GET /products/{id}/summary` | **RETIRE** |
| `finance.py` | `/admin/finance/summary`, `/payments`, `/collections`, `/subscriptions`, `/rewards` | **RETIRE** |
| `operations.py` | `/admin/operations/summary`, `/admin/operations/sessions` | **RETIRE** |
| `admin.py` | `/admin/dashboard/summary`, `/admin/dashboard/operations` (legacy counts, Lab collections, notifications over consent/payment) | **REPLACE** (dashboard slot retained; data sources replaced by V2 domains) |
| `evaluations.py`, `evaluation_workspace.py`, `rewards.py`, `legacy_archive.py` | Evaluation lifecycle/opportunities/cycles/attempts/retry payments (mostly 410), `POST /enrollments/{id}/complete`, `GET /admin/evaluations`, reward routes, `/admin/legacy/*` | **RETIRE** |
| `leads.py` | `POST /leads` (public), `GET /leads`, `PATCH /leads/{id}/status`, **`POST /leads/{id}/convert` → Student** | `/convert` **RETIRE**; the rest **REVIEW** |
| `admission_appointments.py` | `/admin/leads/{id}/appointments`, `/admin/appointments*` | **REVIEW** |
| `webhooks.py` | `POST /webhooks/razorpay`: settles Academy course fee, Lab orders and legacy `EvaluationRetryPayment` | **RETIRE** (current handler); gateway webhook concept **REVIEW** |
| `waitlist.py` | `POST /waitlist`, `GET /waitlist/count` (in-memory set) | **RETIRE** (placeholder; Academy spec §22.3) |
| `auth.py`, `health.py` | `/auth/login`, `/auth/token`, `/auth/me`, `/health`, `/ready` | **RETAIN** |

Schemas under `backend/app/schemas/` follow their routes. **RETIRE**:
`academy`, `academy_billing`, `academy_lifecycle`, `academy_operations`,
`consent`, `enrollment`, `evaluation`, `evaluation_lifecycle`, `finance`,
`gateway`, `lab`, `lab_membership`, `legacy_archive`, `operations`, `payment`,
`product`, `reward`, `subscription`, `waitlist`. **REPLACE**: `dashboard`.
**REVIEW**: `lead`, `admission_appointment`. **RETAIN**: `auth`.

---

## 5. Legacy Lab Inventory

The legacy Lab is an Academy-gated "funded-trader preparation" membership. It is
modelled as an `Enrollment` of a `Student` in a `LAB` `Product`, uses
`LAB_MEMBERSHIP_AGREEMENT` and `LAB_RISK_ACKNOWLEDGEMENT` consent PDFs, and is
billed through `BillingOrder` → `Payment` → `MembershipPeriod` inside a
`Subscription`.

| Component | What it does | Class | V2 replacement |
|---|---|---|---|
| `services/lab_eligibility.py` (`evaluate_lab_eligibility`, `CURRENT_LAB_STATUSES`) | Eligibility from Academy `Enrollment` + `AcademyEnrollmentTerm` | **RETIRE** | Lab-owned admission policy with no Academy input (Lab spec §9.4) |
| `schemas/lab.py` (`LabEligibilityReason`, `LabEligibilityResponse`, `LabEligibilityEnrollment`) | Academy-based reason codes | **RETIRE** | Lab membership reason codes |
| `services/lab_membership.py` | Orders, settlement, calendar-month periods, cancellation, reconciliation over `Enrollment`/`Subscription` | **REPLACE** | Lab-owned entitlement/billing (Lab spec §6, §9.2). Reusable *behaviours* are specified in the Lab spec, not kept as code |
| `models/lab_membership.py` `MembershipPeriod` (`membershipperiod`) | Immutable half-open paid interval keyed to `subscription_id` | **REPLACE** | Lab entitlement period keyed to Lab member |
| `models/lab_membership.py` `BillingOrder` (Lab purposes) | Lab initial/renewal orders; `ck_billingorder_purpose_amount` hard-codes 4999.00 | **REPLACE** | Lab billing order with price snapshot, no hard-coded amount |
| `core/lab_policy.py` (`LAB_LAUNCH_PRICE`, `LAB_BILLING_UNAVAILABLE`) | Hard-coded price; stale guard message | **RETIRE** | Price configuration |
| `api/routes/lab_memberships.py` | `GET /enrollments/{id}/lab-membership`; `POST /enrollments/{id}/lab-billing-orders/initial` and `/renewal`; `GET /admin/billing-orders`; `POST /lab-billing-orders/{id}/manual-settlement` and `/payment-link`; `GET /lab-subscriptions/{id}/periods`; `POST …/cancel-at-period-end` and `/undo-cancellation`; `POST /admin/lab-memberships/reconcile` | **RETIRE** | Lab member admin API (design task) |
| Lab branch of `api/routes/enrollments.py` (create, fixed price, no cohort, eligibility) | Creates PENDING Lab enrollment | **RETIRE** | Lab admission |
| Lab branch of `api/routes/products.py` and `schemas/product.py` (4999 validation) | Enforces Lab product shape | **RETIRE** | — |
| `services/consent.py` `LAB_REQUIRED_CONSENT_TYPES`; `ConsentDocumentType.LAB_*` | Lab consent per enrollment | **RETIRE** | Lab agreement acceptance (LOQ-2 undecided) |
| `ProductType.LAB` | Product type; also a `Lead.interested_in` value | **RETIRE** for products; **REVIEW** for leads | — |
| `scripts/reconcile_lab_memberships.py`, `verify_lab_postgresql.py`, `verify_lab_billing_postgresql.py` | Lab CLI and verifiers | **RETIRE** | New Lab reconciliation later |
| Alembic `4a9f2c7d8e31_add_lab_product_type`, `8b6e1d4f2a90_add_lab_membership_billing` | Lab enum/tables | See §7 | — |
| `storage/consents/templates/lab_risk_acknowledgement/…` | Local Lab template PDF (git-ignored) | **RETIRE** (local data) | — |

---

## 6. Academy → Lab Legacy Coupling

### 6.1 Current dependency chain (verified)

```text
Lab operation
   │
   ├─ services/lab_eligibility.evaluate_lab_eligibility(session, student_id)
   │     ├─ select Student (optionally FOR UPDATE)
   │     ├─ select Enrollment ⋈ Product WHERE type = ACADEMY
   │     ├─ select AcademyEnrollmentTerm (valid current term for ACTIVE)
   │     └─ select Enrollment ⋈ Product WHERE type = LAB (existing current Lab)
   │
   └─ Lab identity itself = Enrollment(student_id → student.id, product type LAB)
         └─ Subscription(enrollment_id) → MembershipPeriod / BillingOrder / Payment (enrollment_id)
```

### 6.2 Every coupling site

| # | Location | Coupling |
|---|---|---|
| 1 | `app/services/lab_eligibility.py` | Reads `Student`, Academy `Enrollment`, `Product.type`, `AcademyEnrollmentTerm` |
| 2 | `app/api/routes/students.py` `GET /students/{student_id}/lab-eligibility` | Exposes Academy-based Lab eligibility |
| 3 | `app/api/routes/enrollments.py` (Lab branch, line ~165–175) | Lab enrollment creation requires eligibility, locks the `Student` row |
| 4 | `app/api/routes/lab_memberships.py` `get_lab_membership_detail` (line ~100) | Membership projection embeds eligibility |
| 5 | `app/services/lab_membership.py` `create_initial_order` | Order creation requires Academy eligibility |
| 6 | `app/services/lab_membership.py` `create_renewal_order` | Renewal requires Academy eligibility |
| 7 | `app/services/lab_membership.py` `_advance_membership_for_paid_order` | **Post-payment activation** blocked by Academy eligibility (sets `reconciliation_reason`) |
| 8 | `app/api/routes/webhooks.py` → `settle_billing_order` | Gateway settlement inherits #7 |
| 9 | `app/services/academy_lifecycle.py` lifecycle projection (lines 335, 357) | Academy admin projection computes Lab eligibility (reverse direction) |
| 10 | `app/services/enrollment_activation.py`, `enrollment_guards.py`, `consent.py` | Lab handled as a product type of the Academy enrollment/consent machinery |
| 11 | `app/models/*` | Lab anchored on `enrollment.student_id → student.id` (`subscription`, `billingorder`, `payment`, `legalconsent`) |
| 12 | `app/scripts/verify_lab_postgresql.py` | Asserts Academy-based reason codes |
| 13 | `tests/test_lab_foundation.py`, `tests/test_academy_lifecycle.py`, `tests/test_student_identity_boundary.py` | Pin Academy-based eligibility |
| 14 | `frontend/src/api/students.js` `getLabEligibility`; `components/Students/StudentEnrollmentWorkspace.jsx` | Admin UI shows and uses eligibility |
| 15 | `frontend/src/pages/public/Lab.jsx`, `labContent.js`, `PublicLayout.jsx` ProductCard, `academyContent.js`, `legalContent.js`, `EnquiryForm.jsx`, `publicConfig.js` metadata | Public copy: "Current WOLVS Academy students and Academy graduates only" |
| 16 | `frontend/tests/labContent.test.mjs`, `labAdminCompatibility.test.mjs` | Pin the Academy-only Lab copy and the eligibility endpoint |

### 6.3 Target

```text
UserAccount
     │
     └── Lab-owned membership / access model   (Lab spec §9, keyed by user_id)
```

Retiring items 1–16 removes the coupling entirely. The V2 Lab will be built fresh
and does not refactor this code. **No part of the current Lab implementation needs to
survive for the V2 Lab to be built.**

---

## 7. Database / Migration Inventory

### 7.1 Current tables (22)

| Table | Concept | Class |
|---|---|---|
| `useraccount`, `userrole` | Identity | **RETAIN** |
| `student`, `cohort`, `enrollment`, `product`, `academyenrollmentterm`, `academylifecycleevent`, `academysession`, `attendance` | Legacy Academy | **RETIRE** |
| `subscription`, `billingorder`, `membershipperiod`, `payment` | Legacy Academy/Lab billing | **RETIRE** |
| `legalconsent`, `consenttemplateversion`, `consentartifact`, `consentauditevent`, `consentartifactsecurityevent` | Legacy consent | **RETIRE** |
| `evaluationcycle`, `evaluationattempt`, `evaluationretrypayment`, `reward` | Retired evaluation/reward | **RETIRE** |
| `lead`, `admissionappointment` | CRM | **REVIEW** |

### 7.2 Obsolete constraints, indexes, triggers and enum types (all RETIRE with their tables)

- **PostgreSQL triggers and functions:**
  - `trg_protect_consent_template`, `trg_protect_consent_artifact`, `trg_protect_consent_audit`
  - `trg_legacy_evaluationcycle_read_only`, `trg_legacy_reward_read_only`
  - `trg_academyenrollmentterm_validate`, `trg_academylifecycleevent_append_only`, `trg_academyenrollmentterm_no_delete`
  - `trg_billingorder_validate_purpose`, `trg_billingorder_financial_guard`
  - `trg_consent_security_event_append_only`; the SQLite equivalents are `trg_consent_security_event_no_update` / `_no_delete`
  - Their functions: `protect_consent_*()`, `legacy_*_read_only_guard()`, `academy_term_validate_enrollment()`, `academy_lifecycle_history_guard()`, `billing_order_validate_purpose()`, `billing_order_financial_guard()`, `consent_security_event_append_only()`
- **Business-rule checks:**
  - `ck_billingorder_purpose_amount` (hard-coded 4999.00), `ck_billingorder_currency_inr`, `ck_billingorder_academy_shape`, `ck_billingorder_service_period`
  - `ck_membershipperiod_positive_range`
  - the four `ck_academyenrollmentterm_*` checks, `ck_academylifecycleevent_metadata_length`
  - the consent `ck_*_clean_location` / `ck_*_blocked_quarantine` / `ck_consentartifact_size_positive` / `ck_consentartifactsecurityevent_one_target`
- **Partial unique indexes:**
  - `uq_billingorder_pending_initial`, `uq_billingorder_pending_renewal`, `uq_billingorder_academy_course_fee_current`
  - `uq_legalconsent_current_enrollment_type`, `uq_consenttemplateversion_current_published`
  - `uq_cycle_opportunity`, `uq_payment_opportunity`
- **Identity bridge:** `student.user_id` with `fk_student_user_id_useraccount` and `uq_student_user_id`.
- **PostgreSQL enum types:**
  - `enrollmentstatus`, `producttype`\*, `billingcycle`, `subscriptionstatus`
  - `consentdocumenttype`, `paymentstatus`, `paymentsource`
  - `evaluationphase`, `evaluationstatus`, `evaluationretrypaymentstatus`
  - `academysessionstatus`, `attendancestatus`
  - `consenttemplatestatus`, `consentstatus`, `consentcapturemethod`, `consentintegritystatus`, `consentauditeventtype`, `consentartifactsecuritystatus`, `consentartifactkind`, `consentsecurityeventtype`
  - `billingorderpurpose`, `billingorderstatus`, `academytermsource`, `academylifecycleeventtype`
  - \*`producttype` is also used by `lead.interested_in` (**REVIEW** R1).

### 7.3 Foreign-key graph relevant to deletion order

- `enrollment` is the hub, with 11 inbound FKs: `subscription`, `legalconsent`,
  `payment`, `evaluationcycle`, `evaluationretrypayment`, `evaluationattempt`,
  `attendance`, `billingorder`, `academyenrollmentterm`, `academylifecycleevent`
  (plus trigger joins to `product`).
- `enrollment` → `student`, `product`, `cohort`.
- `subscription` ← `billingorder`, `membershipperiod`. `billingorder` ←
  `membershipperiod`, `payment`. `legalconsent` ← `consentartifact`,
  `consentauditevent`. `consenttemplateversion` ← `legalconsent`,
  `consentartifactsecurityevent`. `evaluationcycle` ← self, `evaluationretrypayment`,
  `evaluationattempt`, `reward`. `academysession` ← `attendance`.
  `academyenrollmentterm` ← `academylifecycleevent`. `cohort` ← `enrollment`,
  `academysession`, `academyenrollmentterm`.
- There are 18 FKs to `useraccount.id`. Only `userrole.user_id` belongs to retained
  identity. All others (`student.user_id`, consent/billing/payment/term/lifecycle
  `*_admin_id`, `admissionappointment.created_by_admin_id`) disappear with their
  tables. **`useraccount` itself references nothing legacy**, so the identity
  tables are cleanly separable.

### 7.4 Migration chain (linear, 20 revisions, root → head)

| # | Revision | Concept | Class |
|---|---|---|---|
| 1 | `f38950098cb3_initial_academy_schema` | Root: creates `adminuser` (identity) **and** student, cohort, product, lead, enrollment, subscription, legalconsent, payment, evaluationattempt, reward | **Mixed** — infrastructure root with legacy DDL |
| 2 | `ace43ae7ce2c_add_evaluation_cycles_and_retry_flow` | Evaluation | Legacy-only (docstring's "Revises: 0a55b208f889" is stale) |
| 3 | `ee3f6002202e_add_evaluation_retry_payments` | Evaluation | Legacy-only |
| 4 | `aa8f13f9f3d7_add_currency_to_evaluation_retry_` | Evaluation | Legacy-only |
| 5 | `b7c4d2e91a6f_expand_lead_status_for_crm` | Leads (no-op on fresh DBs) | CRM |
| 6 | `d4e8a2c71b90_unique_consent_per_enrollment` | Consent | Legacy-only |
| 7 | `c6a9d0f47e21_add_academy_sessions_attendance` | Academy ops | Legacy-only |
| 8 | `9f2c4b7a1d30_add_consent_document_storage` | Consent | Legacy-only |
| 9 | `e12a4b6c8d90_evaluation_opportunities` | Evaluation (the snapshot point) | Legacy-only |
| 10 | `f2a7c9d4e681_add_admission_appointments` | CRM (FK to `adminuser`) | CRM |
| 11 | `c3d8f1a2b4e6_harden_consent_documents` | Consent | Legacy-only |
| 12 | `d7e4a9c2f5b1_add_programme_policies_consent` | Consent | Legacy-only |
| 13 | `4a9f2c7d8e31_add_lab_product_type` | Legacy Lab | Legacy-only |
| 14 | `8b6e1d4f2a90_add_lab_membership_billing` | Lab billing (also creates the `billingorder` table later reused by Academy, and adds payment columns) | Legacy-only |
| 15 | `5c7d9e2a4b61_archive_legacy_evaluation_reward` | Evaluation archive triggers | Legacy-only |
| 16 | `6a1c3e5f7b92_add_academy_course_lifecycle` | Academy term/lifecycle | Legacy-only |
| 17 | `7b2d4f6a8c03_add_academy_billing_purpose` | Academy billing | Legacy-only |
| 18 | `9c4e7a1b3d62_add_consent_pdf_security` | Consent security | Legacy-only |
| 19 | `a3f1c9e7b2d4_unify_identity_and_roles` | **Identity**: `adminuser` → `useraccount`, `userrole`, `accountstatus`, `identityrole` | **Must remain (or be folded into a new baseline)** |
| 20 | `b8d3e6f1a2c5_link_student_to_user_identity` | `student.user_id` bridge | Legacy-only |

Supporting schema artifacts:

- `backend/alembic/bootstrap_e12a4b6c8d90.sql` (frozen snapshot at #9). It is
  executed only by `tests/test_postgres_migrations.py` and is referenced by the
  root docstring and 4 docs. Almost entirely legacy tables. **RETIRE** (with R2).
- `backend/alembic/env.py`: `from app import models` plus `SQLModel.metadata`.
  **RETAIN**. Removing models from `app/models/__init__.py` makes autogenerate
  emit drops.
- `backend/app/scripts/bootstrap_database.py`: **RETAIN** (schema-agnostic).

**Every migration from #2 to #18 and #20 exists solely for obsolete concepts.**
Only #1 (for `adminuser`) and #19 contain infrastructure. How to remove the legacy
schema — an additive "drop legacy" revision on top of head, or a new clean
baseline — is an architecture decision (**REVIEW** R2, §17).

---

## 8. Frontend Inventory

Paths are relative to `frontend/src/` unless stated.

### 8.1 Admin (legacy business UI) — RETIRE

- **Pages:** `pages/admin/Students.jsx`, `StudentDetails.jsx`, `Cohorts.jsx`,
  `Enrollments.jsx`, `Products.jsx`, `ConsentTemplates.jsx`,
  `OperationsOverview.jsx`, `Sessions.jsx`, `SessionDetails.jsx`,
  `Attendance.jsx`, `FinanceOverview.jsx`, `FinancePayments.jsx`,
  `FinanceSubscriptions.jsx`, `FinanceRewards.jsx` (unrouted), `Archives.jsx`,
  `EvaluationLifecycle.jsx`, `Evaluations.jsx` (unrouted), `evaluationFormat.js`,
  and their CSS (`Operations.css`, `Finance.css`, `Evaluations.css`,
  `Archives.css`, …).
- **Components:**
  - `components/Students/StudentEnrollmentWorkspace.jsx` (+ `.css`, 430 lines):
    enrollment, consent, Academy billing/term, Lab billing/eligibility.
  - `components/Students/StudentAttendancePanel.jsx`
  - `components/Operations/SessionWorkspace.jsx`, `operationsFormat.js`,
    `attendanceDateTime.js`
  - `components/Finance/FinanceNav.jsx`
- **API modules:** `api/students.js`, `enrollments.js`, `cohorts.js`,
  `academyOperations.js`, `academyBilling.js`, `labMemberships.js`,
  `payments.js`, `consents.js`, `products.js`, `finance.js`, `evaluations.js`,
  `operations.js`.

### 8.2 Admin — REPLACE (shell kept, legacy content replaced)

- `pages/admin/Dashboard.jsx` (+ css) and `api/dashboard.js`: built on legacy
  counts, collections and Lab gross.
- `components/Layout/AdminLayout.jsx`: fetches `/admin/dashboard/operations` on
  every route change for header notifications.
- `components/Sidebar/Sidebar.jsx`: hard-coded groups "Academy / Finance /
  Operations / Records" and every legacy path.
- `components/Header/Header.jsx`: `routeTitles` for legacy routes and the
  "ACADEMY OPERATIONS" notification panel.
- `auth/returnDestination.js`: the redirect allowlist hard-codes legacy admin paths.
  The mechanism is retained; the list is replaced.
- `app/App.jsx`: the route table imports every legacy page and defines
  `LegacyArchiveRedirect`.

### 8.3 Admin — REVIEW

- `pages/admin/Leads.jsx`, `api/leads.js` (list/status). Its "Convert to Student"
  (`POST /leads/{id}/convert`) is **RETIRE**.
- `pages/admin/Appointments.jsx`, `api/appointments.js` (R1).

### 8.4 Public marketing with legacy positioning — REPLACE (content), shell RETAIN

- **Content REPLACE:**
  - `pages/public/Home.jsx`, `About.jsx`, `Academy.jsx`, `academyContent.js`
  - `Lab.jsx`, `labContent.js`
  - `FAQ.jsx`, `faqContent.js`
  - `legalContent.js` (terms/privacy/refund/risk)
  - `PublicLayout.jsx` `ProductCard` copy
  - `publicConfig.js` `publicMetadata`
  - `EnquiryForm.jsx` default copy
- **Lighter traces:** `Contact.jsx`, `Desk.jsx`/`deskContent.js`,
  `Careers.jsx`/`careersContent.js` (funded-account and attendance wording).
- **Legacy wording to remove:**
  - "three-month programme" and course fee
  - "Funded Trader Preparation", payout readiness and evaluation-rule mapping
  - "Current WOLVS Academy students and Academy graduates only"
  - ₹4,999 hard-coded
- **Approval needed:** legal page content requires legal review (Lab LOQ-28).

### 8.5 Frontend — RETAIN

- **Entry and app shell:** `main.jsx`, `App.jsx`, `app/App.jsx` (routing
  mechanism).
- **Auth and API client:** `auth/AuthContext.jsx`, `ProtectedRoute.jsx`,
  `adminSession.js`, `returnDestination.js` (mechanism), `api/client.js` (its
  "Unable to reach Academy…" text should be neutralised), `api/auth.js`.
- **Admin shell:** `pages/auth/Login.jsx` (its "Sign in to manage WOLVS
  Academy." text should be neutralised), `components/Modal.jsx`,
  `utils/download.js`, `styles/admin.css`, `styles/admin-patterns.css`,
  `index.css`, `App.css`.
- **Public shell and primitives:** `PublicLayout` shell, `Accordion.jsx`,
  `InteractionArrow.jsx`, `LegalPage.jsx`, `About.PageIntro`, public CSS,
  `Floor.jsx`, `Mind.jsx`, `publicLeadContext.js` (subject to R1).
- **Assets:** `public/*`, `src/assets/*`.

`frontend/package.json` has **no `test` script**. Tests run with
`node --test tests/*.test.mjs` (README and the CI `frontend-checks` job).

---

## 9. Test / Seed / Fixture Inventory

### 9.1 Backend tests (`backend/tests/`, 319 `def test_` functions in total)

**Whole files — RETIRE with the legacy domain:**

- Academy: `test_academy_billing.py` (5), `test_academy_lifecycle.py` (12),
  `test_academy_operations.py` (11)
- Consent: `test_consent_documents.py` (28), `test_consent_pdf_security.py`
  (10, see R3), `test_consent_security_reconciliation.py` (5)
- Dashboard, enrollment, finance, operations: `test_dashboard_operations.py` (7),
  `test_dashboard_summary.py` (5), `test_enrollment_management.py` (6),
  `test_finance.py` (10), `test_operations.py` (5)
- Evaluation and legacy archive: `test_evaluation_opportunities.py` (15),
  `test_evaluations.py` (20), `test_legacy_archive.py` (14)
- Lab: `test_lab_foundation.py` (13), `test_lab_membership_billing.py` (16)
- Leads: `test_leads.py` (7; its convert tests definitely, the rest per R1)
- Products, subscriptions, repairs: `test_product_write_lockdown.py` (6),
  `test_products.py` (8), `test_release_repairs.py` (10; defines the `repair`
  fixture), `test_subscriptions.py` (4)
- Student identity: `test_postgres_student_identity_migration.py` (5),
  `test_student_identity_boundary.py` (11, except the source-scan test below)
- Admission appointments: `test_admission_appointments.py` (13), per R1
- Loose verifier: `postgres_academy_lifecycle_verification.py`

**RETAIN (infrastructure):**

- `test_auth.py` (7)
- `identity_helpers.py` (`user_account`, `admin_account`)
- `conftest.py` (environment guard and env vars). Drop the Razorpay and consent
  env vars once R3/R4 are decided.

**Mixed — keep the infrastructure part, rewrite the legacy dependencies:**

| File | Keep | Must change on removal |
|---|---|---|
| `test_identity_auth.py` (23) | Identity/auth/role tests | `assert len(admin_routes) == 114` (route-inventory test); `NON_ADMIN_ROUTES` includes `/leads`, `/waitlist`, `/waitlist/count`, `/webhooks/razorpay`; `len(routes) > 80`; sample admin routes `/admin/dashboard/summary`, `/students`, `/leads`, `/admin/finance/summary` |
| `test_authorization_boundaries.py` (12) | 401/403 semantics, role isolation, `test_no_generic_product_membership_abstraction_exists` | Remove the Academy-participant tests (they use `academy_access`, `Student`, `link_student_identity`, and `/students/{id}/lab-eligibility`); `PROBE_PATHS` `/academy/*`; the import-boundary prefix list (`app.core.academy_access`, `app.services.academy`, `app.services.lab`, `app.core.lab_policy`, `app.models.academy`, `app.models.lab`, `app.models.enrollment`) |
| `test_student_identity_boundary.py` | `test_identity_layer_does_not_reference_product_participation` (source scan) — move it to a retained file | Rest RETIRE |
| `test_postgres_migrations.py` (9) | Empty DB → single head, models ↔ schema, enum labels, head idempotence, bootstrap refusal | Snapshot-SQL test; the `student` probe table; `test_application_runs_against_the_migrated_database` (legacy routes); `verify_payment_locks` test |
| `test_postgres_identity_migration.py` (5) | Identity migration checks | Smoke routes `/admin/dashboard/summary`, `/students`, `/leads`; `PRE_IDENTITY_REVISION = "9c4e7a1b3d62"` depends on the legacy chain (affected by R2) |
| `test_production_readiness.py` (10) | Config validation, JWT claims, readiness/safe errors, CORS | Webhook/paise tests; the `repair` import; `/students` used as the 500 probe; the CONSENT/CLAMAV/RAZORPAY config cases (R3/R4) |
| `test_utc_time.py` (7) | Clock contract, utcnow scan | `len(values) == 9` over legacy models; `Lead`/`LeadResponse` samples → re-point at `UserAccount`/`UserRole` |

### 9.2 Frontend tests (`frontend/tests/`)

**RETIRE:**

- Legacy Academy/Lab public copy: `academyContent`, `labContent`
- Legacy Lab admin, billing and lifecycle: `labAdminCompatibility`,
  `academyFinance`, `academyLifecycle`
- Consent: `consentApi` (keep its `reasonCode` client assertion elsewhere),
  `consentTemplates`, `consentWorkspace`
- Legacy admin UI batches: `ui3aRefinement`, `ui3bWorkspace`, `ui3cOperations`
- Lockdown, archive and attendance: `productWriteLockdown` (keep its client
  `reasonCode` assertion), `legacyArchive` (the only thing keeping
  `Evaluations.jsx`/`FinanceRewards.jsx` alive), `attendanceDateTime`

**Mixed:**

- `adminCorePages`: shared CSS patterns are retained; Students/Cohorts/Products/Enrollments assertions retire.
- `adminDesignSystem`: tokens and shell are retained; the pinned legacy sidebar paths and dashboard sections are replaced.
- `publicNavigation`: the mechanism is retained; header labels and metadata follow the content decision.

**RETAIN:** `adminSession`, `authExpiry`, `returnDestination` (mechanics),
`publicLeads` (R1), `footerAccent`, `mindContent`, most of `deskCareers`.

### 9.3 Scripts (`backend/app/scripts/`)

| Script | Class |
|---|---|
| `bootstrap_database.py` | **RETAIN** |
| `create_admin.py` | **RETAIN**. Its error message points to `docs/academy-database-provisioning.md`, so rename or relink the doc |
| `verify_database_bootstrap.py` | **RETAIN** `main()`; **RETIRE** `verify_payment_locks` (legacy Student/Product/Enrollment/Payment/BillingOrder; also used by `test_postgres_migrations.py`) |
| `reconcile_academy_billing.py`, `reconcile_academy_lifecycle.py`, `reconcile_consent_artifact_security.py`, `reconcile_consent_storage.py`, `reconcile_lab_memberships.py`, `reconcile_student_identities.py`, `seed_academy_demo.py`, `verify_academy_billing_postgresql.py`, `verify_consent_pdf_security_postgresql.py`, `verify_consent_templates_postgresql.py`, `verify_lab_billing_postgresql.py`, `verify_lab_postgresql.py` | **RETIRE** |

### 9.4 Local data, loose files, dependencies, CI

- **`backend/storage/`** (git-ignored, local only; everything **RETIRE**):
  - `acceptance/`: a throwaway Academy v1 acceptance harness with JSON evidence
  - `consents/`: 7 signed PDFs across 3 enrollments, plus a Lab template
  - `consent-quarantine/`
- **Loose files:**
  - `backend/pytest_results.txt` is **tracked in git** (190 KB of old test
    output). **RETIRE**.
  - Ignored local DBs (`wolvstreet.db`, `temp_ui3c.db`,
    `test_academy_operations.sqlite`, repo-root `test_db.sqlite`) are local only.
- **`backend/requirements.txt`:**
  - `razorpay` is legacy-only (R4).
  - `pypdf` is legacy-only (R3).
  - `python-multipart` is **RETAIN**, because `/auth/token` uses an OAuth2 form.
- **`.env.example` / `app/core/config.py`:**
  - `RAZORPAY_*` (R4)
  - `CONSENT_STORAGE_ROOT`, `CONSENT_QUARANTINE_ROOT`, `MAX_CONSENT_*`,
    `CONSENT_MALWARE_SCANNER_MODE`, `CLAMAV_*` (R3)
  - The staging/production validators require all of these to be set.
- **`backend/app/main.py`:**
  - `lifespan` **refuses staging/production startup** unless consent storage is
    provisioned (R3).
  - The logger name `"academy"` and the "Academy API" log text are cosmetic.
- **`.github/workflows/backend-tests.yml`:**
  - `backend-tests`: `pytest -q` with `RAZORPAY_WEBHOOK_SECRET` in its env.
  - `backend-postgres-migrations`: runs `test_postgres_migrations.py` +
    `test_postgres_identity_migration.py` (snapshot, legacy smoke,
    `verify_payment_locks`).
  - `frontend-checks`: lint, `node --test`, build.
  - The workflow is **RETAIN**, but the listed steps and env need updating with the
    test changes.
- **Repository `README.md`:** describes Academy as "a structured three-month
  programme". Content **REPLACE**.

### 9.5 Documentation

| Docs | Class |
|---|---|
| `academy-billing-finance.md`, `academy-enrollment-lifecycle.md`, `academy-v1-business-acceptance.md`, `academy-v1-payment-operations.md`, `academy-v1-production-readiness.md`, `academy-v1-release-repair-report.md`, `academy-v1-ux-polish-report.md`, `consent-document-operations.md`, `legacy-evaluation-reward-archive.md`, `backend-domain-reconciliation.md`, `batch-7a-test-count-reconciliation.md`, `post-reconciliation-release-audit.md`, `reconciliation-roadmap-batch-6b.md`, `product-write-path-policy.md`, `wolvs-lab-foundation.md`, `wolvs-lab-membership-lifecycle.md`, `wolvs-lab-frontend-handoff.md`, `architecture/evaluation-lifecycle-v1.md`, `architecture/evaluation-lifecycle-frontend-v1.md`, `architecture/target-architecture.md` | **RETIRE** (Git history retains them) |
| `admission-appointments.md` | REVIEW (R1) |
| `academy-database-provisioning.md` | **RETAIN** content (Alembic provisioning), rename to a neutral name and remove the snapshot/legacy references |
| `identity-and-authentication.md`, `authorization-boundaries.md` | **RETAIN**; update the route audit and the Academy-participant sections after removal |
| `identity-product-participant-boundary.md` | **REPLACE** (the principle stays; the `Student` mechanism goes) |
| `admin-ui-design-system.md`, `public-brand-pages.md`, `public-frontend-milestone.md`, `public-frontend-refinement.md`, `architecture/README.md` | **RETAIN** (design/shell), with light review for legacy wording |
| The four V2 source-of-truth documents | **RETAIN**; amend their preservation language (§2.1) once approved |

---

## 10. Shared Infrastructure That Must Be Retained

| Component | Legacy coupling to remove when legacy goes |
|---|---|
| `app/models/identity.py` (`UserAccount`, `UserRole`), `AccountStatus`, `IdentityRole` | None in the model itself |
| `app/models/__init__.py` | Re-exports every legacy model. `deps.py`, `services/identity.py` and `routes/auth.py` import from the **package** `app.models`, so they load all legacy models at import. Trim the file to the retained models |
| `app/core/deps.py`, `security.py`, `config.py`, `time.py` | `config.py` carries the consent, ClamAV and Razorpay settings and validators (R3/R4) |
| `app/services/identity.py`, `app/api/routes/auth.py`, `app/schemas/auth.py` | None |
| `app/api/routes/health.py` (`/health`, `/ready`) | None |
| `app/main.py` (app factory, middleware, CORS/trusted hosts, safe errors) | Router list; the consent-storage startup check (R3); the webhook logging branch |
| Alembic (`alembic.ini`, `alembic/env.py`), `scripts/bootstrap_database.py`, `scripts/create_admin.py`, `verify_database_bootstrap.main` | Chain composition (R2) |
| Test infra: `conftest.py`, `identity_helpers.py`, the retained test files and parts listed in §9.1 | As listed |
| CI workflow (3 jobs) | Env and test list |
| Frontend shell (§8.5) | Sidebar, Header, AdminLayout and returnDestination content (§8.2) |
| `app/repositories/README.md`, `apps/`, `packages/`, `infra/docker-compose.yml` | None (placeholders / local PostgreSQL) |

The architectural pattern "domain access module after `deps.py`" is retained.
The Academy instance of it (`core/academy_access.py`) is replaced (§4.2).

---

## 11. RETIRE classification

- **Backend models and tables:**
  - `Student`, `Cohort`, `Enrollment`, `Product`, `AcademyEnrollmentTerm`, `AcademyLifecycleEvent`
  - `Subscription`, `Payment`, `BillingOrder` (Academy purpose), `LegalConsent` and the four other consent tables
  - `EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment`, `Reward`
  - the legacy enums (§4.1)
  - `student.user_id`
- **Backend services and core:**
  - `academy_lifecycle`, `enrollment_activation`, `enrollment_guards`, `academy_billing`, `course_payment`
  - `academy_operations`, `academy_participants`, `subscription`, `evaluation_lifecycle`
  - `consent`, `consent_reconciliation`, `lab_eligibility`
  - `core/product_operations`, `core/evaluation_policy`, `core/legacy_retirement`, `core/lab_policy`
- **Backend routes:**
  - `students`, `cohorts`, `enrollments`, `academy_lifecycle`, `academy_operations`, `academy_billing`
  - `consents`, `payments`, `gateway`, `subscriptions`, `products`, `finance`, `operations`
  - `evaluations`, `evaluation_workspace`, `rewards`, `legacy_archive`, `lab_memberships`
  - `POST /leads/{id}/convert`, `waitlist`, and the current `webhooks` handler
- **Backend schemas:** those listed in §4.3.
- **Scripts:** the 12 listed in §9.3 and `verify_payment_locks`.
- **Tests:** backend (§9.1) and frontend (§9.2) as listed.
- **Schema and migration artifacts:**
  - the snapshot SQL, the triggers/functions/constraints/enum types (§7.2)
  - `pytest_results.txt`
  - local `backend/storage/*`
- **Frontend:** the admin pages, components and API modules in §8.1.
- **Docs:** the legacy docs in §9.5.

## 12. REPLACE classification

| Legacy | V2 replacement (to be designed; not designed here) |
|---|---|
| `AcademySession`, `Attendance` | Academy Session / session attendance under Event/Registration (Academy spec §8, §10) |
| `core/academy_access.py` | V2 Academy access module over the V2 participant record |
| `Student` as Academy participant | V2 Academy participant keyed by `user_id` (Academy spec §12; OQ-13 must be re-framed, §17) |
| `Cohort` (Academy use) | Academy Event |
| Lab `Enrollment` + `Subscription` | Lab member record + lifecycle (Lab spec §9) |
| `MembershipPeriod`, Lab `BillingOrder`/`Payment`, `lab_membership.py` | Lab entitlement period and Lab-owned billing (Lab spec §6, §9.2) |
| `admin.py` dashboard, `Dashboard.jsx`, `api/dashboard.js` | V2 admin dashboard sourced from V2 domains |
| Sidebar/Header/AdminLayout/returnDestination/`app/App.jsx` content | V2 admin navigation |
| Public Academy/Lab/Home/About/FAQ/legal copy, `publicMetadata`, ProductCard, root `README.md` | V2 positioning (Academy free/events; Lab independent development platform) |
| `identity-product-participant-boundary.md` | Boundary doc without `Student` |

## 13. RETAIN classification

The items in §10, plus these, subject to the couplings noted:

- **Backend:** `test_auth.py`, `identity_helpers.py`, `conftest.py`, and the
  retained parts of the mixed test files.
- **Frontend shell:** listed in §8.5.
- **Infrastructure:** `python-multipart`, the CI workflow, `env.py`,
  `bootstrap_database.py` and `create_admin.py`.
- **Docs:** `identity-and-authentication.md`, `authorization-boundaries.md`,
  `admin-ui-design-system.md`, the public design docs, the renamed provisioning
  doc, and the four V2 documents.

## 14. REVIEW classification

| ID | Component | Why ambiguous | Options |
|---|---|---|---|
| **R1** | `Lead` (`lead`, `LeadStatus`, `routes/leads.py` minus `/convert`, `schemas/lead.py`, public `POST /leads`, `EnquiryForm.jsx`, `publicLeadContext.js`, `api/leads.js`, `Leads.jsx`, `test_leads.py`, `frontend/tests/publicLeads`); `AdmissionAppointment` (+ routes/service/schema/page/tests/doc); `Lead.interested_in: ProductType` | Public enquiry capture and CRM are not the legacy course, and the V2 specs keep enquiries (Academy §23 MODIFY; Lab §9.4 admission via enquiry). But the models encode legacy semantics: statuses `visit_scheduled`/`converted`, Student conversion, `interested_in` typed by the retiring `producttype` enum, and "admission" counselling for a paid course | (a) Retain Lead as neutral CRM; replace `interested_in` with a Lead-owned enum; retire `/convert`, `CONVERTED` and admission appointments. (b) Retain both. (c) Retire both and re-introduce enquiry capture with V2 |
| **R2** | Migration strategy | 18 of 20 revisions are legacy-only; the root mixes identity with legacy DDL; the Engineering State doc says "applied revisions are never edited" | (a) Additive "retire legacy schema" revision on top of `b8d3e6f1a2c5` (keeps history; all dev DBs upgrade in place; fresh DBs still build then drop the legacy tables). (b) **New clean baseline** revision creating only `useraccount`/`userrole` (+ retained CRM), deleting the old chain and the snapshot; every dev/test DB is recreated. (b) matches the clean-slate principle but rewrites migration history and requires resetting every local/staging database |
| **R3** | Document-security pipeline: `consent_storage.py`, `document_security.py`, `pdf_security.py`, `malware_scanner.py`, `consent_security_reconciliation.py`, `pypdf`, ClamAV settings, `main.py` startup storage check, `test_consent_pdf_security.py` | Well-built generic upload/quarantine/scan infrastructure, used today only by legacy consent. Whether V2 needs uploads is undecided (Academy OQ-11, Lab LOQ-2/LOQ-16) | Retire now and re-introduce if a V2 decision needs uploads, or retain dormant under a neutral name. If retired, remove the staging/production startup and config requirements too |
| **R4** | Razorpay integration: `core/razorpay_client.py`, `razorpay` package, `RAZORPAY_*` settings/validators, webhook signature verification pattern | The V2 Lab is paid, but its billing model is undecided (Lab LOQ-1). The current webhook handler is legacy | Retire the handler; retain or retire the client pending LOQ-1 |
| **R5** | `ProductType` enum and `producttype` DB type (`ACADEMY`, `WOLVS_FLOOR`, `LAB`) | Only products and leads use it. After `Product` is retired, only `Lead.interested_in` remains | Follows R1 |
| **R6** | Public Desk/Careers/Contact pages | Planned public pages with light legacy wording | Keep pages; fix wording in the public-content task |
| **R7** | `apps/`, `packages/` placeholder READMEs and `docs/architecture/README.md` | Future-boundary placeholders justified by the stale `target-architecture.md` | Keep or remove in a tidy-up; no functional impact |

---

## 15. Proposed deletion order

Each step is a separate scoped task and PR, keeping CI green. Backend and the
matching frontend are removed together within each step, so the admin console
never calls a deleted endpoint.

0. **Approvals (§17):** R1–R4, the migration strategy, and amendments to the
   V2 docs' preservation language.
1. **Evaluation/reward archive (leaf):**
   - Backend: `routes/evaluations.py`, `evaluation_workspace.py`, `rewards.py`,
     `legacy_archive.py`; `services/evaluation_lifecycle.py`;
     `core/evaluation_policy.py`, `core/legacy_retirement.py`; the evaluation
     models and enums; the `EvaluationRetryPayment` branch of `webhooks.py`.
   - Frontend: the `/admin/legacy` API module and `Archives`/`Evaluations`/
     `EvaluationLifecycle`/`FinanceRewards` pages; the `LegacyArchiveRedirect`
     routes.
   - Tests: `test_evaluations.py`, `test_evaluation_opportunities.py`,
     `test_legacy_archive.py`, `frontend/tests/legacyArchive`.
2. **Legacy Lab and the Academy → Lab coupling (§6.2 items 1–16):**
   - Backend: `lab_eligibility`, `lab_membership`, `lab_policy`,
     `routes/lab_memberships.py`, `schemas/lab*`; the Lab branches in
     `enrollments`/`products`/`consent`/`enrollment_activation`/
     `academy_lifecycle`/`students`/`webhooks`; `MembershipPeriod`, the Lab
     `BillingOrder` purposes and `LAB_*` consent types; the Lab scripts.
   - Frontend: `api/labMemberships.js`, the Lab sections of the workspace, and
     Lab admin tests.
3. **Legacy Academy course:**
   - Billing/payments: `academy_billing`, `course_payment`, `payments`,
     `gateway`, `subscriptions`, `finance`, the remaining `webhooks`,
     `BillingOrder`, `Payment`, `Subscription`.
   - Consent workflow.
   - Lifecycle and terms.
   - Operations: sessions and attendance.
   - Core records: enrollments, cohorts, products, students, `academy_participants`,
     `academy_access`, `/leads/{id}/convert`, `waitlist`.
   - Dashboard/operations endpoints.
   - All matching frontend pages, API modules and tests; the scripts;
     `verify_payment_locks`.
4. **Shell decoupling:**
   - Frontend: neutral `Dashboard` placeholder, sidebar/header/
     returnDestination/`App.jsx`, the AdminLayout operations fetch.
   - Backend: `models/__init__.py` trimmed; `main.py` router list and startup
     check; `config.py` settings (per R3/R4).
   - Tests: route-inventory assertions (`== 114`, `NON_ADMIN_ROUTES`, `> 80`),
     import-boundary prefixes, `test_utc_time.py` samples,
     `test_production_readiness.py` probes.
5. **Schema:**
   - Per R2, either one additive retirement revision (drop triggers → functions →
     dependent tables in FK order → enum types), or a new baseline.
   - Retire the snapshot SQL and the snapshot/legacy smoke tests in
     `test_postgres_migrations.py`.
   - Update `test_postgres_identity_migration.py`.
   - Adjust the CI Postgres job.
   - *Note:* steps 1–4 remove models, so either each step ships its own drop
     revision (keeping the models ↔ schema test green), or the models ↔ schema
     test is temporarily scoped. See §16.
6. **Dependencies and config:** remove `razorpay`/`pypdf` and their settings as
   decided; remove `RAZORPAY_*` from CI env and `.env.example`; drop
   `pytest_results.txt`.
7. **Public content and docs:**
   - Replace legacy public positioning (with legal review for `legalContent.js`)
     and the root `README.md`.
   - Retire the legacy docs.
   - Update the identity/authorization docs and the Engineering State checkpoint.

Steps 1 and 2 may be combined; step 2 is the one that removes the Academy → Lab
coupling. Step 5 may be folded into steps 1–3 if R2(a) is chosen.

---

## 16. Risks / dependencies

| Risk | Detail | Mitigation |
|---|---|---|
| Models ↔ schema drift test | `test_postgres_migrations.py` asserts models match the migrated schema; removing a model without a drop revision fails CI's Postgres job | Pair each model removal with its drop revision (R2 a), or do model and schema removal in one step (R2 b) |
| Route-inventory assertions | `test_identity_auth.py` pins 114 admin routes, the exact non-admin route set, and `> 80` routes for the member-rejection test | Rewrite as structural assertions ("every non-public route has an admin/role guard") rather than counts |
| Import-boundary tests | Prefix lists name legacy modules | Keep the rule and update the prefixes to the V2 module names |
| Package-level imports | `deps.py`/`identity.py`/`auth.py` import `app.models`, which loads every legacy model | Trim `models/__init__.py` in the same step as each model removal |
| PostgreSQL objects | Triggers (and the functions they call) block deletes on consent/term/billing/evaluation tables; enum types outlive tables | Drop in order: triggers → functions → tables (FK order, §7.3) → enum types |
| Shared enum `producttype` | Used by both `product` and `lead.interested_in` | Resolve R1/R5 before dropping |
| Staging/production startup | `main.py` lifespan and `config.py` validators require consent storage, ClamAV and (if set) Razorpay | Change them in the same step as R3/R4 |
| Admin console gap | After steps 1–3 the admin console has little content until V2 screens exist | Accept (pre-production); step 4 provides a neutral shell |
| Public site accuracy | Removing legacy copy before V2 content exists could leave pages that promise nothing or that promise unbuilt features | Step 7 needs product/legal copy; do not advertise V2 features not yet built |
| Local databases | R2(b) requires recreating every dev DB; R2(a) leaves legacy history in the chain | Explicit decision; `bootstrap_database` supports empty-DB provisioning |
| Webhook shared handler | `webhooks.py` settles evaluation, Academy and Lab payments in one function | Remove branches with their domains; delete the route in step 3 unless R4 keeps a gateway |
| CI env | `RAZORPAY_WEBHOOK_SECRET` in `backend-tests.yml`; the Postgres job test list | Update in steps 5–6 |
| Spec conflict | The V2 docs currently mandate preservation (§2.1) | Amend them (§17) before or with step 1 |

## 17. Items requiring explicit architecture approval

1. **Adopt the clean-slate principle in the source-of-truth documents.** Amend
   Academy spec §12.2/§23/BR-12/OQ-13/OQ-17, Lab spec §6/§29/LB-59/LOQ-27,
   Engineering State §6/§9 rule 10, and `identity-product-participant-boundary.md`
   (§2.1).
2. **R2 — migration strategy:** additive retirement revision vs a new clean
   baseline (and resetting all dev/test databases).
3. **R1/R5 — Leads and admission appointments:** retain as neutral CRM (with a
   Lead-owned interest enum, no Student conversion), retain as-is, or retire.
4. **R3 — document-security pipeline:** retire now or retain dormant; this also
   decides the staging/production consent-storage startup requirement.
5. **R4 — Razorpay client and settings:** retire or retain pending Lab LOQ-1.
6. **Admin console interim state:** accept a near-empty admin console until V2
   screens exist.
7. **Public content:** who approves the replacement public/legal copy (Lab LOQ-28),
   and whether legacy pages are removed or replaced by neutral placeholders
   before V2 content exists.
8. **Route-inventory testing approach:** replace count-based assertions with
   structural guard assertions.

## 18. Recommended next implementation task

**Task 09 — Clean-slate decision record and specification alignment
(documentation-only).** Record decisions on §17 items 1–5 and 8, and amend the
four V2 documents' preservation language accordingly.

Then **Task 10 — Legacy retirement slice 1: evaluation/reward archive** (§15
step 1). It is the smallest self-contained leaf, already dead in behaviour, and
exercises the chosen migration strategy and the test-rewrite approach before
the larger Lab and Academy slices.

The V2 Academy domain design should begin after §15 steps 2–3 (Lab decoupling
and legacy Academy removal) have landed, so it starts from a clean domain.
