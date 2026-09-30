> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Post-reconciliation release audit

**Audit window:** 2026-09-11, resumed and finalized 2026-09-13; remediation status updated 2026-09-15
**Branch:** `audit/backend-release-stabilization`
**Starting `origin/dev`:** `3e058c23615a2b15795eea4fba65e10cff775f9d`
**Starting subject:** `Merge pull request #29 from Roshan-Baghwar/feat/backend-academy-finance`
**Scope:** the original report-first audit plus factual Batch 7A, 7B, and 7C remediation status. Remediation code remains in its independently reviewable feature branches.

## Executive decision

**Recommendation: no P0 or P1 release blocker remains from this audit after Batches 7A–7C.**

No P0 was found. Batch 7A closed unsupported-product lifecycle writes and the Academy generic-payment bypass (REL-P1-001/002). Batch 7B closed the unified-admin consent-template dead end (REL-P1-003). Batch 7C adds structural PDF validation, mandatory production ClamAV scanning, quarantine-first storage, explicit security states, clearance guards, and attachment-only delivery, closing REL-P1-004. Remaining P2/P3 findings and operational/legal prerequisites still require deliberate follow-up before production release.

Finding counts:

| Class | Count |
|---|---:|
| P0 | 0 |
| P1 open | 0 |
| P1 remediated | 4 |
| P2 | 7 |
| P3 | 3 |
| Accepted limitation | 5 |
| False positive closed | 5 |

### Batch 7C remediation evidence

- Branch start: `93b26317a1bc9cd7d6d54237566ec7d956c98ded` (the Batch 7B merge); migration head `9c4e7a1b3d62`, parent `7b2d4f6a8c03`.
- Full backend suite with warnings as errors: **383 passed**, zero warnings. Focused consent/PDF suite: **56 passed**. Frontend lint passed; **45 tests passed**; the non-live production build completed with 1,897 modules and only the existing large-chunk advisory.
- Disposable PostgreSQL 16 provisioning, no-drift comparison, empty downgrade/re-upgrade, populated downgrade refusal, real ClamAV clean/EICAR/error behavior, concurrent template clearance, signed-artifact promotion, immutable-checksum enforcement, and checksum-failure blocking passed.
- Authenticated browser checks covered clean template clearance/publication, clean signed-consent clearance/verification, active-content rejection, scanner-unavailable failure, disabled non-clean actions, authenticated attachment retrieval, desktop rendering, explicit 390×844 rendering without horizontal overflow, visible keyboard focus, and an empty warning/error console.
- Existing rows migrate to `LEGACY_UNSCANNED`; the operator command is report-first and refuses to infer cleanliness. Three frozen-bootstrap placeholders without files remained blocked as `artifact_missing` in the disposable dry run.

## Verified baseline

### Repository and versions

- Initial tree was clean after `git fetch --prune origin` and before branch creation.
- Local `dev` and `origin/dev` were both `3e058c23615a2b15795eea4fba65e10cff775f9d`; the audit branch was created from that exact commit.
- Python `3.12.10`; pip `26.2.1`; Node `v22.16.0`; npm `10.9.2`; Vite `8.2.1`.
- Alembic: one linear head, `7b2d4f6a8c03`. History runs from `f38950098cb3` through `e12a4b6c8d90`, `f2a7c9d4e681`, `c3d8f1a2b4e6`, `d7e4a9c2f5b1`, `4a9f2c7d8e31`, `8b6e1d4f2a90`, `5c7d9e2a4b61`, `6a1c3e5f7b92`, and `7b2d4f6a8c03`.
- Frozen bootstrap blob SHA-1 is `2450c12290b989f160da2e4af3b5459dd095032c`; its only file-history commit is `3b1a21c9a62019514891078d8e4e930126a8fae4`. It was not edited.

### Exact verification results

| Area | Command/result |
|---|---|
| Backend full, warnings errors | `python -m pytest -q -W error`: **375 passed**, 0 failed, 0 skipped, 0 warnings, 91.36 s |
| Backend full, ordinary | `python -m pytest -q -p no:cacheprovider`: **375 passed**, 0 failed, 0 skipped, 88.93 s |
| Focused domains | Academy lifecycle/billing, Lab foundation/membership, consent, appointments, release repairs, Finance/Dashboard, legacy archive: **220 passed**, 0 failed, 0 skipped, 0 warnings, 44.68 s |
| Sandbox-only retry | A first focused run under restricted filesystem permissions failed because Windows denied creation/removal of test `TemporaryDirectory` paths. The same unchanged command passed outside that restriction. All 48 audit-created temp directories were removed. This is an execution-environment result, not an application failure. |
| Python compile | `python -m compileall -q app tests`: pass |
| Python dependencies | `python -m pip check`: `No broken requirements found.` |
| Frontend lint | `npm run lint`: pass |
| Frontend tests | `node --test tests/*.test.mjs`: **36 passed**, 0 failed, 0 skipped |
| Frontend build | `VITE_API_BASE_URL=https://api.example.invalid/api/v1 npm run build`: pass; 1,894 modules transformed. Vite warned that the main JS chunk is 506.58 kB after minification. |
| Repository | `git diff --check`: pass before the report; tracked-secret scan found no credential/private-key material. Generated-artifact review found REL-P2-006. |

The focused test list uses `test_release_repairs.py` for shared payment/webhook regressions because there is no `tests/test_payments.py`. An initial command naming that nonexistent file failed collection and is not counted as a product test result.

## Business-domain result

### Academy

The authoritative path is consistent with a three-month educational programme. `academy_billing.py` creates a single `ACADEMY_COURSE_FEE` order only for a pending, supported, consent-complete enrollment. `academy_billing.settle_academy_order` validates the trusted order/payment relationship, preserves financial truth, and invokes the Batch 6A activation service. `academy_lifecycle.py` snapshots cohort dates or computes exactly three calendar months for cohortless activation, completes only at/after the half-open term end, and records terminal withdrawal without refund. Academy settlement creates no `MembershipPeriod`; PostgreSQL verification asserted that invariant. No authoritative Academy service depends on evaluation, Reward, payout, or early-completion state.

Batch 7A removed the former REL-P1-002 exception: generic Payment/link/subscription write paths now reject Academy enrollments in every lifecycle state; purpose-aware BillingOrders remain authoritative.

### Lab

The implemented Lab is an optional INR 4,999 monthly membership, restricted by `lab_eligibility.py` to qualifying active Academy students or graduates. Its required consent types are `LAB_MEMBERSHIP_AGREEMENT` and `LAB_RISK_ACKNOWLEDGEMENT`; Academy documents cannot satisfy them. Trusted BillingOrder purposes distinguish initial membership and renewal. Access is projected from paid half-open MembershipPeriods, not merely Enrollment status. Calendar-month arithmetic clamps end-of-month dates, early renewal extends the paid boundary, renewal after expiry starts at settlement, cancellation preserves current paid access, and reconciliation is idempotent. The PostgreSQL Lab verifier passed order, settlement, webhook, renewal, cancellation, expiry, uniqueness, and concurrency checks.

Public Lab copy states the separate fee, student ownership/control, no WOLVS payout share, no guaranteed result, and no provider-account access. The browser submission created a Lead only.

### Legacy evaluation and Reward

All discovered write routes call `retired(...)` before reaching constructors or mutations. The legacy archive and deprecated Finance views remain authenticated and read-only. A valid signed webhook may settle a pending historical `EvaluationRetryPayment` to preserve financial truth, but explicitly returns `legacy_reconciliation_required` and performs no cycle, reward, enrollment-completion, or payout effect. Legacy evaluation collections remain their own Finance category and are not included in Academy/Lab category totals.

### Floor and Desk

No Desk model, public deposit, fund custody, allocation, trader compensation, or payout-sharing backend was found. Desk copy identifies a planned internal pathway. Floor public Apply remains lead capture. Batch 7A closed REL-P1-001 by denying unsupported enrollment, Payment, gateway-link, Subscription, and status writes while preserving historical reads and the public lead path.

## Complete mutation-path inventory

All normal admin mutations below depend on `get_current_admin` (active AdminUser authenticated by bearer JWT). The only unauthenticated mutations are public lead/waitlist capture and the Razorpay webhook, whose authority is the HMAC signature. “Commit” means the service/route commits atomically unless a noted workflow deliberately commits durable financial or consent truth before a later reconciliation attempt.

| Entity | Mutation paths | Preconditions and transition | Transaction/concurrency | Identity, idempotency, failure |
|---|---|---|---|---|
| Lead | `POST /leads`; `PATCH /leads/{id}/status`; `POST /leads/{id}/convert`; public Academy/Lab/Contact/Floor/Careers forms | Public create validates schema and interest; admin status excludes direct conversion; convert creates Student and marks Lead converted | One request commit; conversion guards existing conversion | Public create has no durable idempotency key; conversion returns controlled conflict; no staff role distinction |
| AdmissionAppointment | `POST /admin/leads/{lead}/appointments`; `PATCH /admin/appointments/{id}/status`; `POST /admin/appointments/{id}/reschedule`; `admission_appointments` service | Future offset-bearing instant; one Scheduled per lead; terminal transition only; reschedule closes old and appends replacement | Lead/appointment row locks; partial unique active-lead and unique predecessor indexes; commit/rollback on IntegrityError | Creator is recorded only on created/replacement row; status actor absent (REL-P2-004); duplicate races return 409 |
| Student | `POST /students`; `POST /leads/{id}/convert`; development `seed_academy_demo` | Unique email/phone behavior per schema; conversion requires unconverted Lead | One commit; database uniqueness | Admin identity is not stored on Student; duplicate failure is controlled by routes/tests |
| Product | `POST /products`; `PATCH /products/{id}`; demo seed | Academy and Lab update guards enforce supported shapes; type immutable on update | Commit; Academy enrollment rows locked before material term changes | Admin-authenticated but no creator/change audit; Floor creation remains possible (REL-P1-001) |
| Enrollment | `POST /enrollments`; `PATCH /enrollments/{id}/status`; Lead conversion does **not** enroll; Academy activation/lifecycle and Lab settlement/reconciliation mutate status | Academy new shape one-time/3 months; Lab 4,999/month and eligibility; generic non-Lab path accepts Floor; Academy active uses guarded activation; Lab generic status blocked | Enrollment row locks in financial/lifecycle services; uniqueness for duplicate relationships; commits per authoritative operation | Academy lifecycle events capture authoritative actor/system transitions; generic Floor status has no audit and permits bypass (REL-P1-001) |
| ConsentTemplateVersion | `POST /consent-templates`; `POST /{id}/publish`; `POST /{id}/retire` | Non-Evaluation PDF enters quarantine; only structurally valid and malware-scanned `CLEAN` Draft publishes; checksum is rechecked; one Published/type | Quarantine truth commits before scanning; clean promotion is atomic/recoverable; per-type PostgreSQL advisory lock, row locks, optimistic publication precondition, and partial unique index | Created/published/retired admin IDs and timestamps; append-only security events; unified admin from Batch 7B and Batch 7C clearance/download gating |
| LegalConsent / ConsentArtifact / ConsentAuditEvent | `POST /enrollments/{id}/consents/upload`; `POST /consents/{id}/verify`; `POST /consents/{id}/reject`; integrity check/download append audit events; consent reconciliation may fill legacy checksum | Enrollment-product document set enforced; current Published template required; upload -> pending; only pending -> verified/rejected; rejected resubmission supersedes; URL route returns 410 | Current-consent row lock, partial unique index, parent flush before artifact/audit children; failed DB write removes just-created file; verification durable before activation check | Submitted/reviewer/download identities recorded; event table append-only trigger verified in PostgreSQL; caller-supplied IP is untrusted (REL-P2-003) |
| Payment | Generic `POST /enrollments/{id}/payments`; `PATCH /payments/{id}/status`; generic gateway link; Academy/Lab manual/link handlers; Razorpay webhook; reconciliation links legacy Academy payments | Amount from enrollment/order; Lab generic finance blocked; pending Academy generic creation blocked but active Academy not blocked; order paths validate purpose/amount/currency | Order/enrollment/payment locks and unique order relation in reconciled flows; generic path locks enrollment/payment; financial truth may commit with reconciliation reason | Server settlement time/admin identity on order flows; duplicate webhooks return success without effects; generic bypass REL-P1-002 |
| BillingOrder | Academy create/manual/link/reconcile; Lab initial/renewal/manual/link; webhook settlement; Lab cancellation cancels safe pending renewal | Trusted server purpose; exact INR price; pending-only settlement; purpose/amount constraints; cancelled/expired ordinary settlement rejected | Row locks; partial unique current order/period indexes; payment/order uniqueness; transactionally advances authoritative entitlement | Creator/admin or documented system reconciliation; duplicate settlement controlled; provider failure leaves recoverable state |
| MembershipPeriod | Created only by `lab_membership.settle_billing_order`; recovered by Lab reconciliation if a paid order is stranded | Exactly one month; no Academy purpose; one future paid period; half-open interval | Unique BillingOrder and subscription/bounds constraints; order/subscription/enrollment locks | One advancement/order; no update/delete route; reconciliation reason preserves blocked financial truth |
| Subscription | Legacy generic create/status/link/`advance_subscription_if_recurring`; Lab settlement/cancel/undo/reconcile | Lab legacy routes blocked; monthly non-Lab accepted, including Floor; Lab status derived from periods | Lab locks and period uniqueness; legacy commits directly | Lab operations idempotent; generic Floor transition unaudited (REL-P1-001) |
| AcademyEnrollmentTerm | Academy activation; explicit legacy term reconciliation; report/apply lifecycle reconciliation | One per Academy enrollment; cohort snapshot or exact three-calendar-month dates; completion/withdrawal terminal rules | Enrollment lock; one-to-one unique; immutable trigger; service commit | Activated/completed/withdrawn/reconciled actor fields plus lifecycle event; ambiguity remains report-only |
| AcademyLifecycleEvent | Academy activation, completion, withdrawal, deterministic reconciliation | Append-only history of authoritative transition | Inserted in lifecycle transaction; PostgreSQL append-only trigger | Admin/system identity, stable event types; update/delete rejected |
| EvaluationCycle / attempts / retry fees | Deprecated evaluation POST/PATCH routes; historical webhook exception only for an already-created gateway retry payment | Every ordinary write calls `retired` first and returns 410 | No ordinary mutation transaction reached; webhook locks historical payment only | No new cycle/attempt/payment; valid duplicate legacy callback is idempotent and lifecycle-neutral |
| Reward | Deprecated reward create/disburse routes | `retired(REWARD)` executes before lookup/constructor/update | No write reached | Archives remain authenticated/read-only |
| Reconciliation/CLI | `reconcile_consent_storage`, `reconcile_lab_memberships`, `reconcile_academy_lifecycle`, `reconcile_academy_billing`; matching authenticated admin endpoints where provided | Dry-run default; explicit `--apply`; limits on Academy commands; ambiguity preserved | Dry-run rolls back; apply commits deterministic changes; row locks/constraints in services | Stable reason codes for business transitions; repeated Lab apply yielded 1 then 0 transitions; bootstrap verifier defect is REL-P2-001 |

No background timer, Celery worker, cron, or hidden scheduler mutates these entities. Periodic reconciliation remains a deployment responsibility.

## Authentication, authorization, and privacy

- HS256 JWTs require `sub` and `exp`, default to 12 hours, and are decoded only with the configured algorithm. `get_current_admin` verifies UUID, existence, and `is_active` on every request.
- Passwords use Passlib bcrypt. Login returns the same generic error for absent, inactive, or incorrect credentials. There is no public signup.
- Staging/production startup validates psycopg PostgreSQL, strong JWT entropy, explicit HTTPS CORS origins, absolute persistent consent storage, coherent Razorpay credentials, and non-wildcard trusted hosts.
- Safe error middleware returns a generic 500 and logs exception type/frames without request bodies, SQL parameters, auth headers, or exception messages.
- Consent/template files and internal notes are behind admin auth. Batch 7C requires `CLEAN` security state and a fresh SHA-256 match, then serves both template and signed evidence as `application/pdf` attachments with server-generated names, `nosniff`, `private, no-store, max-age=0`, and `Pragma: no-cache`. No inline preview remains.
- Payment provider references are exposed only to authenticated admin responses; webhook secrets and credentials are not serialized or logged.
- Public Lead creation necessarily accepts PII. Admin lead/student/appointment APIs expose that PII to every active admin because there is no RBAC. This is acceptable only for a tightly controlled initial administrator population; see REL-P3-001.
- The frontend stores the 12-hour bearer in `localStorage`, clears it on logout/401, and has no refresh, revocation list, or server-side session (REL-P2-007).

## Consent and file-storage result

- Academy requires Enrollment Agreement, Risk Disclosure, and Programme Policies & Code of Conduct. Historical Evaluation Terms is retained but cannot be created, published, submitted, or counted for current readiness.
- Lab requires its separate Membership Agreement and Risk & Third-Party Provider Acknowledgement, verified against the Lab enrollment. Cross-product template use is rejected.
- Only verified Lab consent counts. Academy preserves explicit legacy-acceptance compatibility while pending/rejected/superseded states do not satisfy new readiness.
- One current consent per enrollment/type and one Published template/type are enforced by partial unique indexes on both PostgreSQL and SQLite.
- Uploads stream first to a private quarantine root under server-generated keys, enforce size, compute SHA-256, fsync, prevent overwrite, reject traversal/symlink escapes, and never become publishable/verifiable/downloadable before parser and malware clearance.
- Strict `pypdf` parsing rejects malformed/truncated/prefixed/appended polyglots, encryption, zero pages, excessive pages/object graphs/depth, JavaScript, open/additional/launch/URI actions, embedded files, rich media, XFA, and other active external actions. Exact bytes are accepted or rejected; no legal document is rewritten.
- Production/staging require bounded `clamd` streaming with fail-closed connection/read/protocol behavior. Development structural-only mode is visibly blocked rather than reported clean; the deterministic fake is test-only.
- Artifact checksums and metadata are immutable; consent audit events are append-only. Download/integrity failure records an audit event. Reconciliation reports missing, mismatched, and orphan files and only fills absent legacy checksums with `--apply`; it never deletes.
- Against the disposable empty DB, the configured local storage reconciliation reported seven orphan files under `backend/storage/consents`. These were pre-existing ignored local artifacts, not tracked release files or production data. Operator review is REL-P3-003; the audit did not delete them.

## Payments and Finance result

- Academy and Lab order creation, exact decimal amount/currency checks, provider paise conversion, trusted server notes, manual settlement, link reuse, signature verification, duplicate webhook delivery, concurrent settlement, payment truth on activation failure, and one-time entitlement effects are covered by passing SQLite and PostgreSQL verification.
- `Payment.billing_order_id` is the smallest trusted relationship: historical nulls remain valid, while order-linked payments are unique and constrained. Order purpose—not client metadata or free text—classifies current money.
- Finance uses Decimal values and `paid_at >= start AND paid_at < next boundary`. Failed/pending/refunded payments do not enter collected totals; pending BillingOrders are separate. Academy, Lab initial, Lab renewal, legacy evaluation, legacy unclassified, and other unclassified categories are distinct.
- Dashboard Academy/Lab collection cards use the same purpose filters as Finance. Finance gross additionally includes explicitly separated legacy evaluation and unclassified categories. Thus the displayed Academy/Lab totals agree; consolidated gross is intentionally broader. Deprecated response aliases named `revenue_*` remain for compatibility, while current UI labels say gross collections and expressly disclaim recognized revenue/profit/taxable income/cash.
- REL-P2-002 still limits production scalability of collection history filtering. Batch 7A prevents the former REL-P1-002 path from creating new Academy records in the legacy-unclassified bucket.

## Appointment result

Admin authentication, explicit offset validation, naive-UTC persistence, UTC response serialization, IANA timezone validation/display, future-time checks, one Scheduled row per Lead, append-only rescheduling, terminal-state rules, row locks, partial unique indexes, lead-status independence, deterministic ordering, filters, and pagination passed. Internal notes are not public. Missing transition actor/history is REL-P2-004. Staff assignment, availability, reminders, and calendar integration remain bounded future work (REL-P3-002).

## PostgreSQL 16 and migrations

An isolated container named `codex-release-audit-pg16` ran PostgreSQL **16.15** on local port 55439. The existing `wolvstreet-postgres` container was only listed and was never modified.

- Supported frozen-bootstrap provisioning succeeded independently in `audit_base`, `lab4b_release_audit`, `academy6b_release_audit`, and `lifecycle_release_audit`, applying the snapshot at `e12a4b6c8d90` and all remaining migrations to `7b2d4f6a8c03`.
- `verify_lab_billing_postgresql`: pass—model drift, enum labels, named constraints, initial order, manual settlement, webhook and renewal concurrency, one-period advancement, cancellation, half-open expiry.
- `verify_academy_billing_postgresql`: pass—schema drift, concurrent order creation and settlement, exactly one Payment/order, no Lab period.
- `python -m tests.postgres_academy_lifecycle_verification`: pass—concurrent activation/completion/withdrawal, uniqueness/date/product constraints, immutable terms, append-only events.
- `verify_database_bootstrap`: supported bootstrap produced 24 tables with no model differences, unchanged existing/fresh column inventories, current/head checks, admin creation, populated-bootstrap refusal, and removal of its generated DB. Its final legacy concurrency subcheck then failed as REL-P2-001.
- Empty `audit_base` downgraded `7b2d4f6a8c03 -> 6a1c3e5f7b92` and re-upgraded to head. Populated Academy data correctly caused an explicit downgrade refusal: Academy/system-reconciled order history cannot be preserved at the prior revision.
- A completely empty `raw_empty_release_audit` failed raw `alembic upgrade head` at `ace43ae7ce2c` because `enrollment` does not exist. This confirms the documented inherited limitation: raw Alembic is not the supported fresh-install path; the frozen bootstrap command is.
- Exact inspected enum order included BillingOrder purposes `LAB_INITIAL_MEMBERSHIP`, `LAB_MEMBERSHIP_RENEWAL`, `ACADEMY_COURSE_FEE`; statuses `PENDING`, `PAID`, `CANCELLED`, `EXPIRED`; Lab consent labels; and Subscription statuses `ACTIVE`, `PAST_DUE`, `CANCELLED`, `EXPIRED`.

The named audit container and every database inside it must be removed at audit completion; cleanup result is recorded in the final Git section below.

Batch 7C separately used isolated PostgreSQL 16 and ClamAV containers. Supported frozen bootstrap reached `9c4e7a1b3d62` with 25 tables and no model/schema drift. Existing artifacts upgraded as `LEGACY_UNSCANNED`. Empty downgrade to `7b2d4f6a8c03` and re-upgrade passed; populated downgrade refused because security history cannot be represented at the parent. Concurrent clearance produced one authoritative promotion, both duplicate callers observed `CLEAN`, signed-artifact promotion passed under the revised immutability trigger, and direct checksum mutation remained database-blocked. The production adapter accepted a generated static PDF, rejected runtime-generated EICAR, and failed closed when `clamd` was unavailable.

## Reconciliation command result

| Command | Default dry-run result on disposable/representative data | Apply/idempotency conclusion |
|---|---|---|
| Consent storage | Empty DB plus configured local root: 0 missing, 0 mismatched, 7 orphan files, 0 reconciled | Apply can only fill absent legacy checksums and append deterministic UUID audit events; it never deletes. Orphans remain operator-reviewed. |
| Lab membership | Checked 2, proposed 1 `cancelled -> active`, reason `paid_period_active`; 0 paid orders recovered | First explicit apply made 1 transition; second apply made 0; final dry-run made 0. |
| Academy lifecycle | Checked 3; 0 terms, 0 completion; 1 ambiguous with `legacy_academy_term_reconciliation_required`; 0 failures | Ambiguous record was not changed. Explicit apply is required. |
| Academy billing | Checked 1; 0 created/linked; 1 existing link; 0 ambiguous/skipped/issues | Already classified row unchanged; explicit apply and bounded limit required. |
| Bootstrap/release verifier | Provisioning/drift/admin/cleanup stages passed | Final stale generic Academy payment check failed; REL-P2-001. |

Dry-run is the CLI default for all four reconciliation commands. Lab and Academy admin API endpoints default `apply=false`; the UI explicitly requests apply for its operator action. Deterministic ordering and concurrency protection were confirmed by code, tests, and the PostgreSQL verifiers.

## Browser and frontend audit

The UI was exercised in the only available Codex in-app browser viewport against the disposable PostgreSQL database, local backend `127.0.0.1:8019`, and Vite `127.0.0.1:5189`. The fixed capture surface rendered the responsive layout but did not expose independent numeric desktop/mobile viewport controls; automated frontend tests remain the mobile/keyboard regression evidence.

- Login with a disposable admin succeeded; the dashboard loaded exact zero/one synthetic summaries and categorized Finance cards. A deliberately schema-invalid `.invalid` email produced a controlled 422 projection.
- Students, Leads, Cohorts, Products, Enrollments, Operations, Sessions, Finance overview, Collections, Subscriptions, Historical Evaluations, and Historical Rewards routes loaded with correct headings/empty or populated states.
- The student Academy workspace showed term state, blockers, three consent cards, disabled uploads with no Published templates, Academy BillingOrder state, Lab eligibility, refresh/withdraw/reconcile controls, and safe explanatory wording. One rapid-navigation pass transiently displayed the generic connection error although all logged requests returned 200; a direct repeat loaded normally. This was not reliably reproducible and is not classified as a defect.
- Historical evaluation/reward pages displayed archive-only wording and no write controls.
- Browser logs contained Vite connection/debug and React DevTools development messages, with no uncaught console error.
- Public Lab displayed INR 4,999/month, separate provider fees, student ownership/control, no WOLVS payout share, and no guarantees. A synthetic local Lab enquiry reached “Your enquiry is with us” and created no enrollment/payment.
- Public Academy displayed the three-month educational model and independent-provider disclaimers. A synthetic local Academy enquiry also succeeded and remained lead-only.
- No public checkout, student dashboard, or Desk portal route was found.
- Consent upload/review cards remain enrollment-scoped. Batch 7B added `/admin/consent-templates`; Batch 7C adds visible quarantine/clean/rejected/scanner-error/legacy states, bounded explanations, and security-gated Publish/Verify/Download actions. Synthetic clean template and signed-consent flows passed end to end; JavaScript and unavailable-scanner examples remained blocked.
- Login/logout, 401 clearing, focus handling, modal Escape/keyboard behavior, busy-state duplicate-click prevention, backend error projection, and mobile layouts have passing frontend tests. A true expired JWT could not be injected through the constrained browser automation surface; backend auth tests and the client’s 401 handler were inspected instead.

## Static scan disposition

Repository-wide searches covered all requested terms. Findings were interpreted rather than counted blindly.

- `datetime.utcnow` remains only in historical documentation and a committed old test-output artifact, not current application code.
- `EVALUATION_TERMS`, PRE/FINAL, INR 15,000/50,000, Reward, retained share, and old payout wording remain in historical models/migrations, archive projections, regression tests, and explicit disclaimers. Ordinary writes are retired (FP-001/002).
- `consent_url`/`document_url` remain nullable historical compatibility fields/schemas. The URL mutation route returns 410; new consent uses stored artifacts (FP-003).
- `create_all` occurs in isolated test setup and prohibitive documentation, not production startup (FP-004).
- `localhost` appears in development defaults, examples, Alembic placeholder configuration, and local verification. Staging/production validation rejects local/non-HTTPS CORS (FP-005).
- No `rzp_live_` credential, private key, populated `.env`, DB dump, uploaded PDF, or dependency directory is tracked. `.env.example` contains deliberate blank/placeholders.
- Tracked `backend/pytest_results.txt` is a 190,272-byte generated historical output and is REL-P2-006.
- No actionable current-code `TODO`/`FIXME` was found.

## Confirmed findings

### REL-P1-001 — Planned Floor can acquire a full admin lifecycle

- **Status:** remediated by Batch 7A (`2939ea5` / merged as PR #31). Unsupported product enrollment, finance, subscription, gateway, and direct-status write paths now return the stable `unsupported_product_operation` conflict while historical reads and public lead capture remain.

- **Severity/domain:** P1—release blocker; Floor/domain isolation and finance.
- **Evidence:** `frontend/src/pages/admin/Products.jsx:8,65-68` offers creation of `wolvs_floor`; `backend/app/api/routes/products.py:24-38` accepts it; `backend/app/api/routes/enrollments.py:158-187` has Academy/Lab-specific checks but falls through for Floor; `backend/app/api/routes/payments.py:63-102` blocks Lab and pending Academy only; `backend/app/api/routes/subscriptions.py:38-59` accepts any non-Lab monthly product; `enrollments.py:284-310` directly changes non-Academy/non-Lab status.
- **Reproduction:** On disposable PostgreSQL, authenticated calls created Floor product `ee9f1ec9-3619-40d8-8102-59ccc7381e4f`, enrollment `205dc9f5-297a-4550-9212-91eca9f507d1`, Payment `0a70992f-894e-4962-8b9f-a48e140adb29`, and Subscription `8e85e88e-81cd-454e-8d9b-00a95215965c` without error.
- **Impact:** A planned lead-only offering can be represented as a paid/active customer service, enter Finance/unclassified totals, and create misleading obligations before its business model exists.
- **Correction/batch:** `fix/backend-floor-lifecycle-guard`: reject Floor in enrollment creation, generic payments/gateway/subscriptions/status mutation; hide Floor from admin enrollment/billing selectors while preserving product catalog/history and public lead capture.
- **Proof:** API tests for every shared mutation returning stable 409; UI regression hiding enrollment controls; existing historical Floor rows remain readable. No migration unless deployed write-path inventory discovers such rows; if present, operator classification is required, not deletion.

### REL-P1-002 — Active Academy bypasses purpose-aware BillingOrder

- **Status:** remediated by Batch 7A. The lockdown applies to Academy enrollments regardless of pending/active/completed/withdrawn status; purpose-aware Academy BillingOrders remain the only supported new-money path.

- **Severity/domain:** P1—release blocker; Academy billing/data integrity.
- **Evidence:** `payments.py:76-77` and `gateway.py:49-50` require a BillingOrder only when Academy status is `PENDING`; `course_payment.py:10-18` merely prevents a second paid Payment. An active historical/inconsistent Academy row without a paid Payment can create a new unclassified Payment and later settle through the generic route/webhook.
- **Reproduction:** A synthetic active Academy enrollment `31db5112-8973-411f-8d7c-0c981b53f80e` accepted `POST /enrollments/{id}/payments`, creating Payment `f7aca2d8-60b2-447a-82ce-b6f29c832581` with null `billing_order_id`.
- **Impact:** New post-reconciliation Academy money can enter the legacy-unclassified bucket, bypass trusted purpose/creator invariants, and weaken Finance auditability.
- **Correction/batch:** `fix/backend-academy-billing-closure`: prohibit all new generic Academy payment/link/subscription obligations regardless of Enrollment status; retain read access and a narrowly scoped signed-webhook path for pre-existing pending attempts; require reconciliation/admin exception workflow for history.
- **Proof:** pending/active/completed/withdrawn Academy generic-create/link tests; legacy pending webhook idempotency; Academy BillingOrder regressions. No schema migration expected; production operator must dry-run Academy billing reconciliation and inspect unclassified rows.

### REL-P1-003 — Required consent templates cannot be administered in unified UI

- **Status:** remediated by Batch 7B; verified on a disposable PostgreSQL 16 database and in the authenticated unified admin at desktop and mobile widths.
- **Resolution:** `/admin/consent-templates` provides a current/historical version registry, readiness summary, allowlisted draft creation, guarded publish/retire operations, stable lifecycle errors, and authenticated attachment downloads. Academy and Lab groups remain distinct; Evaluation Terms is historical-only. Enrollment missing-template states name exact blockers and link to the registry.
- **Preservation:** legal approval still occurs outside the software, no legal content is generated, historical consent/version links remain unchanged, and the one-published-version rule remains database-enforced. Lifecycle actors are shown only as recorded identifiers because the API does not expose verified display-name snapshots.
- **Residual risk:** legal approval and document content remain external operational responsibilities; Batch 7C has independently closed the former document-ingress blocker.

### REL-P1-004 — Uploaded PDFs are not structurally validated or quarantined

- **Status:** resolved by Batch 7C on `fix/consent-pdf-security`.
- **Controls:** all new files enter private quarantine; `pypdf` performs strict bounded structural/catalogue/page/object-graph inspection; prohibited active capabilities and URI actions are rejected; `clamd` receives a bounded stream with timeouts and no uploaded filename or shell invocation; scanner errors fail closed. Only `CLEAN` artifacts can publish, verify, satisfy Academy/Lab readiness, or download.
- **State/history:** explicit `QUARANTINED`, `CLEAN`, `REJECTED`, `SCAN_ERROR`, `LEGACY_UNSCANNED`, `STRUCTURAL_ONLY`, and `CHECKSUM_MISMATCH` states carry bounded reason/version/timestamp metadata and append-only security events. Existing files are never assumed clean and are handled by a dry-run-default reconciliation command.
- **Delivery:** both routes recheck immutable SHA-256 and return authenticated attachment-only PDF responses with restrictive cache and `nosniff` headers; the frontend revokes its temporary object URL and exposes no inline preview, storage key, path, signature name, or raw scanner result.
- **Proof:** focused structural/scanner/storage/state tests, full warning-free suite, disposable PostgreSQL upgrade/downgrade/concurrency/immutability checks, real ClamAV clean/EICAR/unavailable behavior, and authenticated desktop/390×844 browser flows all passed. Operational scanner capacity, filesystem encryption/backup, and rejected-file retention duration remain deployment/legal decisions, not a missing application control.

### REL-P2-001 — Bootstrap verifier’s final concurrency check is stale

- **Severity/domain:** P2—near-term; release tooling.
- **Evidence:** `verify_database_bootstrap.py:35-77` creates a pending Academy enrollment then calls generic `create_payment`; `payments.py:76-77` now correctly rejects pending Academy with `academy_billing_order_required`.
- **Reproduction:** `python -m app.scripts.verify_database_bootstrap` against current head. All bootstrap/drift/admin stages pass, then `verify_payment_locks` raises HTTP 409. The verifier still removes its temporary DB in `finally`.
- **Impact:** The documented release verifier cannot finish successfully and no longer proves the concurrency behavior it claims.
- **Correction/batch:** `test/release-verifier-purpose-aware-billing`: use Academy BillingOrder concurrency, or a supported non-Academy fixture solely for legacy generic locking; update output/docs.
- **Proof:** complete verifier exits 0 on PG16 and still removes its generated DB on injected failure. No migration/operator data action.

### REL-P2-002 — Consolidated Finance history paginates after unbounded loads

- **Severity/domain:** P2—near-term; Finance scalability/availability.
- **Evidence:** `finance.py:205-237` loads every Payment and every legacy evaluation payment with `.all()`, filters/searches in Python, sorts all results, then slices at `finance.py:255`. Subscription and deprecated reward listings similarly have no limit/offset.
- **Reproduction:** Insert a large payment/archive history and request `/admin/finance/collections?limit=50`; query count remains unbounded and memory/work grow with total history rather than page size.
- **Impact:** Finance can become slow or exhaust worker memory as records grow; filters/counts are not database-indexable at request time.
- **Correction/batch:** `perf/backend-finance-pagination`: normalized union/query or bounded category queries, SQL predicates, deterministic keyset/offset ordering, and separate count; add pagination to remaining current listings.
- **Proof:** query-count/SQL limit tests, 10k+ fixture boundary/filter/category tests, Dashboard/Finance total parity. No data migration; indexes may require an additive migration after query design.

### REL-P2-003 — Consent IP address is caller-supplied audit data

- **Severity/domain:** P2—near-term; consent evidence/privacy.
- **Evidence:** `consents.py:103,119` accepts `ip_address` as multipart form data and stores it unchanged. The upload is performed by an authenticated administrator, not the signer.
- **Reproduction:** Submit any string/IP in the form field; the stored LegalConsent reflects it without server derivation or provenance label.
- **Impact:** The value may be mistaken for reliable signer/network evidence and can contain inaccurate personal data.
- **Correction/batch:** `fix/backend-consent-provenance`: remove client trust or rename/store explicit admin-asserted provenance separately; if connection IP is required, define trusted-proxy handling and legal purpose first.
- **Proof:** spoofed value rejection/labeling and response privacy tests. Migration only if renaming/backfilling; operator/legal decision required before treating old values as evidence.

### REL-P2-004 — Appointment terminal transitions lack actor/event history

- **Severity/domain:** P2—near-term; admissions auditability.
- **Evidence:** `admission_appointment.py:62-64` records only creator and timestamps; `admission_appointments.py:96-128` changes status without admin ID/event. Reschedule records the creator of the replacement but not a structured event for who closed the original.
- **Reproduction:** Two admins can complete/cancel/no-show the same kind of appointment; the final row cannot identify which admin performed the transition.
- **Impact:** Internal notes/status accountability and dispute reconstruction are incomplete once real staff share access.
- **Correction/batch:** `feat/backend-appointment-audit-events`: append-only appointment events with actor, prior/new status, timestamp, and reschedule link.
- **Proof:** actor/event, append-only, concurrent terminal transition, and privacy tests. Additive migration required; no backfilled actor should be fabricated.

### REL-P2-005 — Active provisioning/reconciliation documentation is stale

- **Severity/domain:** P2—near-term; operations/documentation.
- **Evidence:** `docs/academy-database-provisioning.md:42` expects `5c7d9e2a4b61`, while actual head is `7b2d4f6a8c03`; lines 59 onward claim the now-failing generic course-payment verifier. `docs/backend-domain-reconciliation.md:87-102` still presents an old head/history and its executive “current” evaluation behavior predates retirement, although later appended sections partially supersede it.
- **Reproduction:** Follow the stated verifier/head assertions on current `dev`; expected output differs and the verifier exits 1.
- **Impact:** Operators can misjudge migration completion and release verification; readers can mistake archived business behavior for current behavior.
- **Correction/batch:** `docs/release-operations-current-state`, after REL-P2-001: mark historical reports explicitly, update the canonical provisioning head/verifier behavior, and link this audit/current lifecycle documents.
- **Proof:** documentation command transcript checked against a clean PG16 run and automated link/reference scan. No migration/data action.

### REL-P2-006 — Generated pytest output is committed

- **Severity/domain:** P2—near-term; repository hygiene/privacy.
- **Evidence:** tracked `backend/pytest_results.txt`, 190,272 bytes, contains old warning output and absolute local filesystem paths.
- **Reproduction:** `git ls-files backend/pytest_results.txt`; inspect file metadata/content.
- **Impact:** No runtime effect, but it bloats history, leaks developer path metadata, and creates false positives in security/deprecation scans.
- **Correction/batch:** `chore/repository-artifact-hygiene`: remove tracked output, ignore standard result files, retain summarized results in intentional docs only.
- **Proof:** tracked/generated scan and clean full test run without repository output. No migration/operator data action.

### REL-P2-007 — Long-lived bearer is kept in browser localStorage

- **Severity/domain:** P2—near-term; admin session security.
- **Evidence:** `config.py:27` defaults access tokens to 12 hours; `AuthContext.jsx:20-68` and `api/client.js:4-26` persist the bearer in `localStorage`. Logout only deletes the browser value; there is no rotation/revocation/session cookie.
- **Reproduction:** Login, inspect browser storage behavior, close/reopen the tab: the token persists until expiry/401/logout.
- **Impact:** Any same-origin script injection or shared-device access can reuse an administrator token for up to its remaining lifetime.
- **Correction/batch:** `fix/admin-session-hardening`: choose short-lived access plus secure HttpOnly/SameSite refresh session or another explicit server-revocable design; add CSP and shared-device guidance. Do not broaden into student auth.
- **Proof:** expiry/refresh/rotation/revocation/logout/XSS-storage tests and CORS/CSRF review. Session storage migration may be required; invalidate old secrets/tokens during deployment.

### REL-P3-001 — Single undifferentiated admin role

- **Severity/domain:** P3—deferred until more than a tightly controlled administrator set; authorization/privacy.
- **Evidence:** AdminUser exposes only `is_active`; all admin dependencies grant the same access to finance, PII, consent PDFs, rejection reasons, and mutations.
- **Impact/correction:** Acceptable for a deliberately tiny internal launch, but define least-privilege admissions/finance/consent roles before issuing routine staff accounts. Suggested batch `feat/admin-rbac-foundation`; authorization matrix tests and additive role migration required.

### REL-P3-002 — Appointment resource planning/integrations are absent

- **Severity/domain:** P3—deferred; admissions operations.
- **Evidence:** appointment model has no assignee/availability/calendar/notification fields or services.
- **Impact/correction:** Current single-team manual scheduling remains correct, but does not prevent staff conflicts or send reminders. Separate product decision/batches for assignment/availability and notifications/calendar; tests/migrations depend on approved workflow.

### REL-P3-003 — Local consent storage contains seven orphan files

- **Severity/domain:** P3—local operator hygiene; consent storage.
- **Evidence:** consent reconciliation against a disposable empty DB reported seven keys under the configured ignored `backend/storage/consents` root.
- **Impact/correction:** They are not referenced by the disposable DB and were not deleted because they may belong to another local database. An owner should reconcile against the matching local DB, back up, then quarantine/remove only confirmed orphans. No code migration; operator action only.

## Accepted limitations

1. **Fresh installation uses frozen bootstrap, not raw Alembic.** Confirmed and clearly explained in the canonical provisioning document; raw empty upgrade fails as expected.
2. **No automatic recurring charge, refund, proration, GST engine, invoice, receipt, chargeback, gateway-fee accounting, or revenue recognition.** Current UI correctly calls money gross collections.
3. **Legacy tables/enum labels/routes remain.** They preserve history; mutation guards and archive-only UI are the correct current strategy.
4. **Local filesystem consent storage can support a controlled single-host launch** only when its absolute persistent directory, permissions, encryption/backup/restore, monitoring, and retention procedure are operationally supplied. Object storage is a future availability/scaling choice, not automatically a code blocker after REL-P1-004.
5. **No background scheduler platform.** Reconciliation CLIs/admin endpoints exist; periodic execution and alerting are deployment responsibilities.

The original browser viewport limitation no longer applies: Batch 7C was verified with an explicit 390×844 override, measured zero horizontal document overflow, and confirmed a visible keyboard-focus outline before resetting to the desktop viewport.

## False positives closed

1. **FP-001: constructors beneath retired routes are reachable.** False: evaluation/reward handlers call the raising `retired` guard before lookup or construction.
2. **FP-002: legacy webhook reactivates evaluation/reward/completion.** False: it can preserve only historical Payment truth and returns reconciliation-required with `lifecycle_advanced=false`.
3. **FP-003: `document_url` means arbitrary URL consent remains trusted.** False for new operations: POST URL consent is 410 and current readiness uses stored/verified rules; field remains for history.
4. **FP-004: `create_all` provisions production.** False: uses are isolated test setup; production docs prohibit it and bootstrap is explicit.
5. **FP-005: localhost defaults weaken production CORS.** False: production/staging validation requires explicitly configured HTTPS non-local, non-wildcard origins.

## Proposed correction sequence

1. Completed in Batch 7A: REL-P1-001/002 product write-path and Academy billing closure.
2. Completed in Batch 7B: REL-P1-003 unified consent-template administration, independent of legal template content.
3. Completed in Batch 7C: REL-P1-004 quarantine-first PDF structural/malware security and safe delivery.
4. `test/release-verifier-purpose-aware-billing` plus `docs/release-operations-current-state` (REL-P2-001/005).
5. `perf/backend-finance-pagination` (REL-P2-002).
6. Independent near-term branches for consent provenance, appointment events, repository artifacts, and admin sessions.
7. Product/legal branches only after decisions: RBAC matrix, storage retention/encryption/backup, staff scheduling integrations, GST/invoices/refunds/chargebacks.

Each branch should be independently reviewable and must not combine historical-data cleanup with runtime behavior changes.

## Manual production-readiness checklist

- [ ] Take and verify a restorable PostgreSQL backup; record row counts/checksums for financial and consent metadata.
- [ ] Inventory any historical Floor and unclassified Academy rows; Batch 7A prevents new unsupported writes but does not relabel history.
- [ ] Run supported bootstrap only for an empty DB; otherwise run `alembic current`, `upgrade head`, `current`, and `heads`; require one head `9c4e7a1b3d62` or the later approved release head.
- [ ] Verify downgrade/rollback policy and rehearse application plus DB rollback without fabricating/relabeling financial history.
- [ ] Provision persistent consent storage with least privilege, encryption/backup/restore, scanner/quarantine, monitoring, retention, and incident procedures.
- [ ] Publish legally approved current Academy and Lab template versions deliberately; do not generate legal content from code.
- [ ] Configure a strong JWT secret, explicit HTTPS origins/trusted hosts/public URLs, TLS/proxy forwarding, and controlled admin credentials.
- [ ] If Razorpay is enabled, configure all live credentials, exact webhook secret and public HTTPS endpoint; test signature, amount/currency mismatch, duplicate delivery, and reconciliation without live charging.
- [ ] Run consent artifact security, consent storage, Lab, Academy lifecycle, and Academy billing reconciliation in dry-run; archive outputs; investigate every legacy/missing/mismatched/orphan result before explicit apply.
- [ ] Run the complete warning-free backend suite, frontend lint/tests/build, PG16 verifiers, secret/artifact scan, and fixed release verifier.
- [ ] Smoke login/session expiry, dashboard, students/leads/appointments/cohorts/products/enrollments, Academy/Lab consent and billing, Finance, archives, signed download, and public Academy/Lab enquiries at desktop/mobile widths.
- [ ] Confirm monitoring/alerts, database/storage capacity, logs free of sensitive payloads, and an on-call owner for payment/consent reconciliation.
- [ ] Record rollback owner, commands, backup identifier, maintenance window, and criteria for stopping/reverting the release.

## Final Git and cleanup record

The original audit commit changed only this file. Batch 7C is an independent implementation branch and introduces no PR, merge, deployment, production-data operation, live payment, student dashboard, public checkout, Evaluation/Reward reactivation, or Floor/Desk backend implementation.

The audit began from a clean tree. Its unrelated abandoned `PublicPages.css` experiment was separately backed up and restored under the recorded product decision before Batch 7C. Batch 7C cleanup and local/remote SHA confirmation are recorded in its final report.
