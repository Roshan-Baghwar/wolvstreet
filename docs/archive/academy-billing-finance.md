> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Academy billing and shared Finance

Academy course fees are one-time obligations represented by a `BillingOrder` whose purpose is `academy_course_fee`. The order snapshots the enrollment fee and INR currency; its purpose, amount, currency, enrollment relationship, and paid state are protected financial identity. Academy orders never carry a subscription or service period and never create Lab periods, evaluations, rewards, payouts, or provider-account records.

## Operating procedure

1. Create the pending Academy enrollment and complete all current, published Academy consent documents. Only verified submissions—or records explicitly marked as compatible legacy consent—count.
2. In the unified student workspace, create the course-fee order. The server derives its purpose, amount, currency, enrollment, and administrator identity.
3. Either record a verified offline receipt/reference or create/retrieve the Razorpay link. Settlement time is server/provider derived.
4. Settlement locks the order and enrollment, marks one Payment and its order paid once, and invokes the Batch 6A activation service. If activation is temporarily blocked, paid financial truth remains durable and the order exposes a reconciliation reason.

Razorpay notes contain server-generated payment and billing-order UUIDs. A signed webhook must match the stored link, payment, order, amount, currency, enrollment, and order purpose. Duplicate valid delivery returns success without repeating activation.

## Historical reconciliation

Run `python -m app.scripts.reconcile_academy_billing` for a dry-run. Use `--apply` only after reviewing the report. The process links exactly one unlinked Academy enrollment payment only when its amount, currency, status, and any current order relationship are unambiguous. It does not change historical amounts, references, status, or timestamps. Ambiguous rows remain unclassified with a stable reason. Re-running apply is idempotent. Retired evaluation payments are reported as excluded and are never converted.

## Finance definitions

Finance categories are `academy_course_fee`, `lab_initial_membership`, `lab_membership_renewal`, `legacy_evaluation`, `legacy_unclassified`, and `other_unclassified`. Settled collection totals sum Payment rows once using `paid_at`; they never sum paid BillingOrders as a second source. Pending orders are shown separately. Legacy evaluation payments remain historically visible but are excluded from Academy and Lab totals.

“Gross collections” is an operational label only. It is not recognized revenue, profit, taxable income, or proof of cash-in-bank. Tax/GST treatment, compliant invoice generation, refunds, chargebacks, gateway fees, and accounting recognition remain production/legal decisions outside this batch.

## Deployment

Apply Alembic revision `7b2d4f6a8c03` after `6a1c3e5f7b92`. The migration adds the Academy purpose, product/purpose and immutable-finance guards, a current-order uniqueness index, and preserves all existing rows. Its downgrade refuses while Academy orders or system-created reconciliation rows exist because silently deleting financial classification is unsafe.
