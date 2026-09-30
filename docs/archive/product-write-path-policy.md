> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Product write-path policy

## Current operation matrix

| Product | Public lead | Enrollment | Billing | Access record |
|---|---|---|---|---|
| Academy | Allowed | Academy rules | One `ACADEMY_COURSE_FEE` BillingOrder | `AcademyEnrollmentTerm` |
| Lab | Allowed | Academy-student/graduate eligibility | Lab initial and renewal BillingOrders | Paid `MembershipPeriod` rows |
| WOLVS Floor | Expression of interest only | Not available | Not available | Not available |
| WOLVS Desk | Careers lead only | Not a customer product | Not available | Not available |

`app.core.product_operations` is the server-side source for commercial product
availability. Public Lead creation deliberately remains independent so planned
Floor interest and Desk careers submissions continue to work.

## Root causes closed by Batch 7A

The legacy generic lifecycle assumed that every monthly non-Lab product could
enroll, create a Payment and Subscription, and advance through a webhook. Floor
was the only such enum value, so the fallback accidentally made a planned public
product commercially operable.

Academy generic payment and link routes previously required a BillingOrder only
while Enrollment status was `PENDING`. A preserved or inconsistent `ACTIVE`
Academy row therefore escaped purpose-aware billing and could create an
unclassified Payment. The check now applies to every Academy status.

## Write-path ownership

| State | Supported writer | Compatibility behavior |
|---|---|---|
| Academy Enrollment | Authenticated enrollment route with Academy shape/cohort rules | Floor rejected; Lab retains eligibility rules |
| Academy BillingOrder/Payment | Academy billing routes and `academy_billing` service | Generic payment, status and link routes return 409 |
| Academy activation/completion/withdrawal | Academy settlement and lifecycle services | Generic Enrollment status route returns 409 |
| Lab Enrollment | Authenticated enrollment route after eligibility | Unchanged |
| Lab BillingOrder/Payment | Lab membership routes and service | Generic payment, status and link routes return 409 |
| Lab Subscription/MembershipPeriod | Lab settlement/reconciliation service | Generic subscription routes return 409 |
| Floor lifecycle | No supported writer | Existing rows are readable; every generic mutation returns 409 |
| Legacy Academy Payment classification | Explicit `reconcile_academy_billing` dry-run/apply | Ordinary requests never attach or classify history |
| Razorpay settlement | Signed webhook resolving a server-linked BillingOrder | Unlinked current-product Payment and product/purpose mismatch return 409 |

Consent verification calls the shared readiness projection, but only Academy's
authoritative lifecycle can activate Academy. Lab is activated only by a paid
membership period. Floor readiness returns `floor_activation_not_available` and
never mutates Enrollment.

Normal bootstrap/demo scripts create only Academy foundation data and the Lab
catalog product. The PostgreSQL verifier uses Academy BillingOrders. Synthetic
direct Floor rows are limited to preservation/rejection tests.

## Stable error codes

All known-but-unavailable operations return `409 Conflict` with a JSON `detail`
object containing `reason_code` and `message`.

| Code | Meaning |
|---|---|
| `floor_enrollment_not_available` | Floor enrollment/status mutation is unavailable |
| `floor_billing_not_available` | Floor order/payment/link/webhook settlement is unavailable |
| `floor_subscription_not_available` | Floor subscription creation/status/link is unavailable |
| `floor_activation_not_available` | Floor has no current access lifecycle |
| `academy_billing_order_required` | Use the trusted Academy course-fee BillingOrder |
| `academy_subscription_not_supported` | Academy uses an AcademyEnrollmentTerm |
| `academy_lifecycle_action_required` | Academy state belongs to settlement/completion/withdrawal services |
| `lab_billing_order_required` | Use Lab initial or renewal BillingOrder |
| `lab_membership_action_required` | Lab status/subscription belongs to paid-period services |
| `billing_order_purpose_product_mismatch` | Order purpose does not belong to enrollment product |
| `unsupported_product_operation` | Unknown/unconfigured commercial operation |

The frontend API client retains `reason_code` on `error.reasonCode`. The current
Academy and Lab workspaces use their narrow BillingOrder APIs; the generic
payment module is read-only. Historical Floor cards show records without action
controls.

## Database enforcement decision

Batch 7A adds no migration. Existing unlinked Academy Payments and representative
Floor rows must remain valid and readable. A static foreign-key/check constraint
cannot distinguish a preserved legacy row from a new direct write, while a
trigger that exempts reconciliation would require a new trusted database-session
classification mechanism. Fabricating a timestamp cutoff or relabeling history
would be unsafe.

Application enforcement is therefore placed at every route and authoritative
service boundary, with row locks and existing BillingOrder/Payment uniqueness
continuing to protect supported settlement. Direct database credentials remain
an operator trust boundary. Revisit a narrowly scoped trigger only after a
durable database-level provenance marker is designed for operational versus
legacy-reconciliation writes.

## Verification

From `backend`:

```powershell
python -m pytest -q -W error tests/test_product_write_lockdown.py
python -m pytest -q -W error tests/test_academy_billing.py tests/test_lab_membership_billing.py
python -m pytest -q -W error
python -m compileall -q app tests
python -m pip check
python -m alembic heads
```

From `frontend`:

```powershell
npm run lint
node --test tests/*.test.mjs
$env:VITE_API_BASE_URL='https://api.example.invalid/api/v1'; npm run build
```

For PostgreSQL 16, provision a disposable database with `alembic upgrade head`,
run `python -m app.scripts.verify_database_bootstrap` and the focused Lab and
Academy verifiers, then remove only the named disposable resources. No live
gateway request is part of verification.
