> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# WOLVS Lab membership lifecycle

## Scope and source of truth

WOLVS Lab is a separately paid INR 4,999 monthly educational membership for a
current Academy student or Academy graduate. It does not include or purchase a
third-party evaluation, promise an evaluation pass or income, receive payout
share, access an account, or track provider credentials, trades, payouts, or
rewards. Public Apply remains enquiry-only and creates no membership or payment.

Access is derived only from a paid `MembershipPeriod` containing the current UTC
instant: `starts_at <= now < ends_at`. Enrollment represents the relationship;
it is not an entitlement source. Backend membership detail is the authoritative
projection consumed by unified admin.

## Consent prerequisite

An administrator must first publish a version of each Lab-only document through
the existing consent-template API:

- Lab Membership Agreement (`LAB_MEMBERSHIP_AGREEMENT`)
- Lab Risk & Third-Party Provider Acknowledgement (`LAB_RISK_ACKNOWLEDGEMENT`)

Use the existing private, checksummed PDF artifact workflow. Upload is pending
verification; only a verified record for the same Lab enrollment counts.
Rejected, superseded, Academy, and cross-product records do not count. A newer
published version does not retroactively require re-consent in this release.

## Billing and settlement

Billing orders are append-oriented financial instructions with a trusted
purpose, exact Decimal amount, INR currency, target period, creator, and state.
Only one pending initial order per Lab enrollment and one pending renewal for a
specific next period are allowed. Purpose never comes from descriptions or an
amount. Existing Academy payments are not migrated or reclassified.

The admin operating sequence is:

1. Confirm Academy eligibility and both verified Lab consents.
2. Create the initial order; the server snapshots INR 4,999.
3. Record a manual payment with an external reference, or create/retrieve its
   Razorpay link. Link amount is 499900 paise and notes contain the internal
   billing-order UUID.
4. Settlement locks the enrollment, order, subscription, and Payment as needed;
   validates exact amount/currency; marks Payment and order paid; and creates one
   period in a single transaction.
5. Refresh membership detail and confirm active access and the period boundary.

Duplicate manual submissions and valid duplicate webhooks cannot advance twice.
Cancelled or expired orders cannot settle through ordinary actions. If verified
provider payment truth is accepted but current eligibility/consent prevents
activation, the payment and paid order remain recorded with an actionable
reconciliation reason; webhook acknowledgement prevents endless retries.

## Periods, renewal, expiry, and cancellation

Periods last one calendar month with end-of-month clamping and are half-open.
There is no proration, partial-month price, grace period, free trial, or automatic
recurring charge. An early renewal begins at the current paid period end and
cannot shorten access. Only one future paid period is supported. After expiry,
renewal starts at settlement time and preserves the unpaid gap and old history.

Scheduling cancellation sets `cancel_at_period_end`, retains current paid
access, and cancels a safe unpaid pending renewal. It never deletes an already
paid future period, creates a refund, mutates a Payment, or calls a provider
refund API. It may be undone before the boundary if the subscription is not in a
conflicting terminal state.

Run expiry reconciliation periodically from deployment automation:

```powershell
python -m app.scripts.reconcile_lab_memberships
python -m app.scripts.reconcile_lab_memberships --apply
```

The first command reports intended transitions. The second applies idempotent
expiry/cancellation transitions and retries actionable paid-order activation.
No in-process timer, worker, queue, or scheduler is introduced.

## Reporting and unresolved decisions

Payment projections label Lab initial membership, Lab renewal, Academy course,
and legacy-unclassified purposes. Lab is not Academy or evaluation revenue.
Broader finance totals/invoice accounting remain a follow-up if reporting needs
purpose-led aggregation.

Tax/GST treatment, tax-invoice generation, receipt format, refund operations,
production reconciliation cadence, consent document text, retention, malware
scanning, storage, and separation-of-duties policy require legal/operational
approval. This release performs no GST calculation or invoice generation.
