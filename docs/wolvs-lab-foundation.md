# WOLVS Lab foundation (Batch 4A)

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

`GET /api/v1/students/{student_id}/lab-eligibility` is admin-authenticated and
derives eligibility only from persisted Academy enrollments. `ACTIVE` produces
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

## Deliberate Batch 4A boundary

Existing Academy consent documents are not Lab membership consent. Lab-specific
membership terms and risk acknowledgement require legal/product design before
production activation in Batch 4B or a dedicated consent extension. This does
not block eligibility evaluation or pending enrollment creation.

All generic Lab payment creation/status, Razorpay link/webhook, subscription,
and direct activation paths return a controlled conflict stating that Lab
billing and activation are not configured. Evaluation and Reward write paths
remain Academy-only. The admin UI shows Lab eligibility and permits only safe
pending creation; it shows no Lab payment action.

Batch 4B must design purpose-aware billing orders, INR 4,999 collection,
subscription activation and periods, renewal, expiry, cancellation, manual and
Razorpay settlement behavior, idempotent period advancement, and approved Lab
consent requirements. No part of those behaviors exists in Batch 4A.
