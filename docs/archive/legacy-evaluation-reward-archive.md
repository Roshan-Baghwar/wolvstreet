> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Legacy evaluation and reward archive

## Batch 5A operating policy

`EvaluationCycle`, its PRE/FINAL attempts, `EvaluationRetryPayment`, and `Reward` are retired historical structures. WOLVSTREET does not create student evaluations, charge evaluation or retry fees, track provider passes or payouts, create rewards, retain payout shares, or use these records for Academy early completion. WOLVS Lab and any future WOLVS Desk compensation are separate domains.

The former write routes remain registered only to return a stable authenticated retirement response. They return HTTP `410 Gone` with one of:

- `legacy_evaluation_domain_retired`
- `legacy_reward_domain_retired`
- `legacy_evaluation_payment_retired`

There is no redirect into Lab and no production bypass flag.

## Archive access

Authenticated administrators have bounded, deterministic, read-only access at:

- `GET /api/v1/admin/legacy/evaluation-cycles`
- `GET /api/v1/admin/legacy/evaluation-cycles/{id}`
- `GET /api/v1/admin/legacy/rewards`
- `GET /api/v1/admin/legacy/rewards/{id}`
- `GET /api/v1/admin/legacy/evaluation-payments`

Responses state `legacy: true` and `read_only: true`. Lists support student/enrollment/status filters and pagination; cycle lists also support creation-date bounds. Provider account names, account sizes, private notes, credentials, and document storage paths are not exposed. The prior authenticated read routes remain deprecated compatibility aliases.

## Database freeze

Alembic revision `5c7d9e2a4b61` adds narrowly scoped PostgreSQL `BEFORE INSERT OR UPDATE OR DELETE` triggers to `evaluationcycle` and `reward`. The named trigger functions raise SQLSTATE `55000`. They also prevent a parent cascade from silently deleting these archive rows. The migration changes no legacy table, column, enum, index, foreign key, or row. Its downgrade removes only the two triggers and functions.

SQLite cannot provide production-equivalent PostgreSQL trigger behavior in this migration and relies on the route/service guards plus tests. Historical fixtures are inserted only into isolated pre-freeze/disposable databases or SQLite test databases.

## Financial truth and reconciliation

New evaluation fees, retry fees, manual settlements, and payment links are permanently blocked. A signature-verified Razorpay callback for an existing pre-retirement `EvaluationRetryPayment` may mark that exact pending record paid once after trusted amount, currency, link, and payment-reference checks. The response carries `legacy_reconciliation_required`; it never creates or advances an evaluation, reward, subscription, Lab period, Academy activation, or Academy completion. Duplicate valid delivery succeeds idempotently. Accounting and any refund decision require manual review; no refund is automated.

Current Dashboard and Finance revenue uses current generic `Payment` records and excludes legacy evaluation collections. Compatibility evaluation/reward metric fields return zero. Genuine historical evaluation collections and reward values remain available in the Legacy Archive rather than being classified as Lab or Academy revenue.

## Academy and operational isolation

Legacy evaluation/reward history never grants Academy completion. The explicit Academy completion action now checks only the authoritative snapshotted course-term end; historical completed enrollments are not reopened or recalculated. Academy consent/payment activation creates the term when requirements are satisfied, and active-status Lab eligibility additionally requires a valid current Academy term. Completed Academy history remains graduate-eligible.

Normal seed and bootstrap code creates no legacy activity. The frozen `bootstrap_e12a4b6c8d90.sql` snapshot remains unchanged as a historical reference; empty databases are now provisioned by `alembic upgrade head` alone.

## Operator and retention notes

The admin UI labels the former evaluation and reward routes as the Legacy Archive and provides no create, pass/fail, retry, payment, receipt, disbursement, completion, or delete control. Public educational discussion of independently selected third-party evaluations remains; claims about an active WOLVS reward programme were removed.

Batch 5B must not physically remove anything until legal retention, accounting reconciliation, export requirements, deletion approval, and backup/restoration policy are settled. Existing historical payment settlements marked `legacy_reconciliation_required` need manual accounting/refund review.
