> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Academy enrollment lifecycle

## Operating policy

WOLVS Academy is a three-calendar-month educational programme paid in full upfront. It is not a subscription, funded-account service, evaluation programme, payout programme, or guarantee of competence, certification, income, pass, or reward. Administrative course completion means only that the enrolled course term concluded.

Activation requires the existing verified Academy consent set, one qualifying fully paid course payment, a supported active one-time Academy product configured for three months, and a valid course term. Payment and consent truth remain durable if timing prevents activation. No refund is created when a student withdraws.

## Authoritative term

`AcademyEnrollmentTerm` is one-to-one with an Academy enrollment. PostgreSQL validates the Academy product relationship and the database unique constraint prevents duplicate terms. Scheduled dates are snapshots: later Product or Cohort edits do not rewrite them.

- Cohort-backed: the cohort start and end are snapshotted at activation. Activation before the start does not start access early. Activation during the cohort preserves its original end. Activation at or after its end is blocked with `academy_cohort_term_expired`.
- Cohortless: the activation instant is the start and three calendar months later is the end. Calendar arithmetic clamps month ends, including January 31 to April 30 and November 30 to February 28/29.
- Completion is permitted at the exact scheduled-end boundary. It requires Active status and an authoritative term.

Lifecycle events are append-only on PostgreSQL and record term creation, activation, completion, withdrawal, and deterministic legacy reconciliation. Actor IDs and timestamps are derived by the server. No update/delete API exists.

## Withdrawal and completion

Use `POST /api/v1/enrollments/{id}/complete` only when the lifecycle projection reports `completion_due`. Repeated completion is idempotent. EvaluationCycle, Reward, attendance, provider activity, and trading performance have no effect.

Use `POST /api/v1/enrollments/{id}/withdraw` with a required 1–500 character operational reason. Pending or Active enrollments may be withdrawn. Completed and Withdrawn are terminal. Withdrawal preserves payment, consent, attendance, session, and term history and does not trigger a refund or replacement enrollment.

The generic enrollment status endpoint cannot bypass Academy completion or withdrawal rules.

## Reconciliation

The authenticated `POST /api/v1/admin/academy-lifecycle/reconcile` endpoint and operator command classify records deterministically. Both default to report-only; API `apply=true` or CLI `--apply` persists safe changes.

```powershell
python -m app.scripts.reconcile_academy_lifecycle
python -m app.scripts.reconcile_academy_lifecycle --apply --limit 200
```

Reliable cohort dates may create a snapshot. A reliable paid timestamp may anchor a cohortless three-month term. Ambiguous records remain unchanged and are reported as `legacy_academy_term_reconciliation_required`. Historical Completed status is preserved; an exact activation or completion timestamp is not invented when evidence is absent. Production scheduling of this command is a deployment responsibility; this batch adds no timer, queue, cron service, or automatic scheduler.

An authenticated admin may resolve an ambiguous Active or Completed record through `POST /api/v1/enrollments/{id}/academy-lifecycle/reconcile-term`. The operation requires verified start/end timestamps and a bounded reason, enforces an exact three-calendar-month cohortless term, derives the actor server-side, and writes one append-only `LEGACY_TERM_RECONCILED` event. Repeating the same dates is idempotent; an existing different term is never overwritten.

## Admin operation

The unified student enrollment workspace shows term source, scheduled dates, actual activation when known, remaining time, blockers, completion/withdrawal details, and only valid actions. Dashboard lifecycle counts are separate from financial totals. Lab management remains separate.

An Active Academy enrollment qualifies for Lab only while it has a valid current term. A Completed Academy enrollment remains graduate-eligible. Pending, Withdrawn, expired-but-unreconciled Active, and ambiguous Active records do not qualify.

## Deferred decisions

Attendance thresholds, certificates, automated production scheduling, Academy BillingOrder classification, and consolidated Finance reporting remain unresolved. Billing and Finance reconciliation belongs to Batch 6B. Tax/GST, invoices, refunds, student dashboards, notifications, provider accounts, trading performance, evaluations, payouts, and rewards are outside this lifecycle.
