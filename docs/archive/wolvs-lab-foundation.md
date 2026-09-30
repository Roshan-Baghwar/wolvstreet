> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# WOLVS Lab foundation and membership lifecycle (Batches 4A-4B)

WOLVS Lab is an educational trader-development and payout-readiness service for
current WOLVS Academy students and Academy graduates. It is not a funded-account
provider, broker, investment adviser, portfolio manager, account manager, or
payment intermediary. Students independently select, purchase, identify with,
and operate any third-party account. WOLVS does not access credentials or KYC,
operate accounts, purchase evaluations, take a share of provider payouts, or
track Lab eligibility through payout milestones or rewards.

## Launch catalog policy

The sole supported launch configuration is `ProductType.LAB`, INR `4999.00`,
`MONTHLY`, no duration, and no cohort. The API enforces this fixed price because
the public price is an approved single launch tier; the idempotent development
seed creates or validates the same configuration. Product price and enrollment
fee snapshots use `Decimal`; the application convention makes Product prices
INR. There are no taxes, discounts, coupons, proration, or additional tiers.

## Eligibility and pending enrollment

> Phase 2 note: `student_id` here is the legacy Academy-domain identifier, not
> the WOLVSTREET identity (`UserAccount.id`). The Academy-based eligibility rule
> below is legacy behaviour; it is not encoded in, or implied by, the identity
> model. See [identity-product-participant-boundary.md](../identity-product-participant-boundary.md).

`GET /api/v1/students/{student_id}/lab-eligibility` is admin-authenticated and
derives eligibility only from persisted Academy enrollments and Academy terms. `ACTIVE` with a valid current term produces
`eligible_active_academy`; `COMPLETED` produces
`eligible_academy_graduate`. A pending Academy enrollment produces
`academy_enrollment_pending`; no qualifying Academy enrollment (including
Floor-only or withdrawn Academy history) produces
`academy_enrollment_required`; a missing Student produces the normal 404 and
the service reason `student_not_found`. A current pending/active Lab enrollment
produces `existing_lab_enrollment` and blocks another. Completed or withdrawn
Lab history does not block a later pending enrollment.

Lab creation locks the Student row, re-evaluates Academy eligibility, and
re-queries current Lab enrollment inside the same transaction before inserting
and committing once. This serializes application-created concurrent requests
on PostgreSQL. Direct database writes that bypass the application transaction
remain outside this guarantee; no product type was denormalized onto Enrollment.

New Lab enrollment always snapshots INR 4,999, has no cohort, and stays
`PENDING`. Online Apply creates only a Lead classified `lab`; it does not create
a Student, appointment, enrollment, payment, or subscription and does not
guarantee admission.

## Batch 4B lifecycle

Existing Academy consent documents are not Lab membership consent. A Lab
enrollment requires verified, versioned `Lab Membership Agreement` and `Lab
Risk & Third-Party Provider Acknowledgement` records. Templates are deliberately
published by an authenticated administrator; the application does not invent
legal text. Publishing a later version does not invalidate an already verified
membership consent.

Lab collection is purpose-aware. A server-created `BillingOrder` snapshots INR
4,999 and either `LAB_INITIAL_MEMBERSHIP` or `LAB_MEMBERSHIP_RENEWAL`; a Payment
can settle exactly one order. Controlled manual recording and Razorpay payment
links share the same transactional settlement service. Provider callbacks use
the trusted Payment-to-order relationship and server-generated order reference,
not webhook-supplied enrollment, subscription, amount, or purpose.

Paid entitlement is an immutable `MembershipPeriod` half-open interval
`[starts_at, ends_at)`. Initial settlement starts at server settlement time.
Early renewal begins at the current paid end; renewal after expiry begins at
settlement and never fills an unpaid gap. One calendar month uses clamped date
arithmetic (for example January 31 to February 28/29). Enrollment status alone
never grants access.

Cancellation is scheduled at the paid period end, retains current access, and
does not refund or reverse payment. Reconciliation is deterministic and
idempotent through the admin API or `python -m
app.scripts.reconcile_lab_memberships`; CLI operation is dry-run unless
`--apply` is supplied. Production scheduling remains a deployment operator
responsibility. There is no automatic charge, trial, grace period, coupon,
proration, automated refund, tax engine, or invoice generation. GST treatment
and legally compliant invoice/receipt requirements remain unresolved legal and
operational decisions.

See `docs/wolvs-lab-membership-lifecycle.md` for the operating procedure and
state model. Evaluation and Reward paths remain disconnected from Lab.
