> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](../README.md)
> and [the current documentation hierarchy](../../WOLVSTREET_VISION.md#12-documentation-hierarchy).

> Follow-up: Evaluation & Completion Lifecycle Frontend V1, the guarded completion endpoint, and the batched registry are now implemented. See [the frontend V1 review report](evaluation-lifecycle-frontend-v1.md) for current scope, verification and limitations. Deferred/frontend-free statements below describe the earlier backend-only delivery. Lifecycle detail now includes Student context (at most 8 data SELECTs rather than 7); the registry uses 5 grouped data SELECTs.

# Academy evaluation lifecycle V1

Implementation on `feature/evaluation-lifecycle-v1`. Backend only.

1. **Business model.** Each Academy course month supplies an optional, separately paid evaluation opportunity. Skipping a month is valid. Participation sequence and milestone number are independent. Any finished cycle, whether passed or failed, may be followed by a paid later milestone, up to the product's course duration. This supersedes section 31 of the original business request.

2. **Issues found.** First cycles previously required no fee; later cycles required a failed source and retry payment. Neither cycles nor payments identified course milestones. Reward disbursement overwrote an existing receipt timestamp. Product already supplies `duration_months`; Cohort supplies start/end dates. Course payments already snapshot the full enrollment fee.

3. **Model changes.** Nullable `opportunity_number` on `EvaluationCycle` and `EvaluationRetryPayment`; nullable payment `retry_of_cycle_id`. Existing names, foreign keys, records and reward associations remain. The payment class/table name is deliberately retained for compatibility with Finance and Dashboard.

4. **Migration.** `e12a4b6c8d90_evaluation_opportunities.py`, parent `9f2c4b7a1d30`, adds columns and unique indexes and relaxes payment source nullability. PostgreSQL needs no table recreation. Downgrade refuses when payments without legacy retry sources exist, rather than deleting or inventing source records. Otherwise downgrade removes milestone metadata, not payment/cycle rows.

5. **Legacy data.** No speculative backfill. Existing milestone fields remain NULL. Lifecycle cycles expose `is_legacy: true`; legacy payments appear separately. Old retry links remain intact. Full historical PRE/FINAL passes and reward disbursements still contribute to eligibility. An unfinished historical cycle blocks concurrent new participation; a failed historical cycle can be followed through an explicit milestone endpoint. Unknown historical milestone associations require an explicit administrative data decision outside this change.

6. **Opportunities.** Derived on reads, with no unused-opportunity rows. Numbers 1 through `duration_months` identify course months. Cycle numbers remain chronological participation sequence. For example, the first participation can have `cycle_number=1`, `opportunity_number=2`.

7. **Dates.** Milestone N opens at original `cohort.start_date + N calendar months`, inclusively on the Academy local date (`Asia/Kolkata`, shared existing utility). The helper clamps to the destination month's last day: January 31 becomes February 28/29; Month 2 is March 31, not March 28. No global cohort-date changes.

8. **Duration.** Use positive `Product.duration_months` directly. Missing/nonpositive duration yields `unknown_duration` and no startable opportunities. No daily/weekly conversions. Product/cohort edits currently change the derived schedule; schedule versioning/snapshots are deferred.

9. **Academy scope.** Only `ProductType.ACADEMY` may create milestone payments/cycles. Historical non-Academy cycles remain readable. Without a cohort, return `missing_cohort`, no milestone schedule, and unknown normal eligibility; never substitute `enrolled_at`.

10. **Fee.** `app/core/evaluation_policy.py` centralizes the INR 15,000 default. Each payment snapshots amount/currency. Future product-configurable pricing can replace this policy lookup without changing old payments. No course fee, tax, discount, invoice or gateway redesign.

11. **Payment gate.** Both payment creation and cycle creation recheck active enrollment, Academy scope, reliable timing, range, milestone date and lifecycle availability. Starting a cycle requires the same enrollment/milestone payment to be Paid, including first participation and participation after a skipped month. Missing/pending/failed payment produces HTTP 402.

12. **Payment APIs.** `POST /api/v1/enrollments/{id}/evaluation-opportunities/{number}/payment` records a pending manual payment. `PATCH /api/v1/evaluation-payments/{id}/status` records status and preserves the existing statuses. Paid is non-reversible; `paid_at` is not replaced on repeated Paid updates. The historical Refunded enum remains accepted for non-paid historical states; no refund execution exists.

13. **Cycle API.** `POST /api/v1/enrollments/{id}/evaluation-opportunities/{number}/cycle` creates the next sequence identity after payment. Enrollment plus milestone determines its payment relationship; the lifecycle response returns both. No failed source is required. No second cycle for a used milestone. New cycles start with no attempts and must begin at PRE.

14. **Retry compatibility.** Old routes remain and mutation routes are marked deprecated. The old cycle POST accepts explicit `opportunity_number`; a known failed source can infer its next month. Missing/ambiguous month information is rejected, never inferred from sequence. Old retry-payment POST wraps payment creation for the next month after a known failed milestone; NULL historical milestones require the explicit endpoint. The old payment-status PATCH shares the new handler. Existing cycle/attempt reads remain.

15. **Phases.** Existing PRE/FINAL routes and response behavior remain. FINAL requires PRE passed in the same cycle. Completed attempt results remain immutable. Creating duplicate phases is rejected.

16. **Failure.** Either failed phase closes the cycle permanently. A later, available, independently paid milestone starts at PRE. Earlier milestones cannot be revisited after participation in a later one. Unused milestones remain open after their opening date; V1 adds no expiry date. Active enrollment is still required after course end.

17. **Success.** PRE plus FINAL passed qualifies that individual cycle for its own explicit Reward. Prior success or reward completion never blocks unused later milestones when their dates arrive and enrollment remains Active. Every later participation requires a fresh milestone payment and a fresh cycle starting at PRE. Multiple successful cycles and disbursed Rewards in one enrollment are valid. No automatic reward, completion, financial adjustment or Floor enrollment.

18. **Reward.** Explicit creation and the existing one-reward-per-qualifying-cycle constraint remain. Lifecycle reads expose none/awaiting_receipt/ready_to_disburse/disbursed and the reward amounts/timestamps.

19. **Disbursement.** Existing `received_at` always wins, even if a request supplies a different timestamp. If absent, use the supplied receipt timestamp or the disbursement time, preserving existing implicit-receipt behavior. Conditional update with `paid_to_student_at IS NULL` rejects repeated/concurrent disbursement; `COALESCE` preserves receipt atomically. No bank/payment integration.

20. **Early eligibility.** Shared `is_eligible_for_early_completion(session, enrollment_id)` and lifecycle read derive true only for Academy with a same-cycle PRE+FINAL pass and reward `paid_to_student_at` populated. No stored mutable boolean. Reward creation alone is insufficient. Eligibility remains true after it is earned, including during later evaluations or after a later failure, because the earlier qualifying cycle/reward remains in history.

21. **Normal eligibility.** Today on/after cohort end is eligible regardless of evaluation participation/failure. If end is absent but start and duration are reliable, use calendar-month end. Without reliable timing return null, not a guessed date. Non-Academy normal completion is not defined here.

22. **Enrollment status.** Eligibility and current Completed status are separate fields. No status mutations in evaluation/reward logic. Existing generic admin status mutation remains unchanged. A dedicated eligibility-gated completion action is deferred (option B) and must precede wiring a safe lifecycle completion button.

23. **Course finances.** Enrollment fee and ordinary admission/course payments are untouched. Regression verifies fee, amount, paid timestamp and Paid status survive evaluation and reward completion. No refunds, credits, proration or automatic adjustments.

24. **Continued attendance.** Reward-complete, early-eligible students remain Active and appear in Academy session rosters. Explicit completion removes them under existing roster rules. Attendance code is unchanged; integration regression covers both states.

25. **Opportunity read.** Each opportunity returns number, opening date, availability, used flag, state, payment and cycle. Nested cycle includes attempts, result and reward. States distinguish available, not_yet_available, used, cycle_in_progress, inactive and earlier_milestone. `is_available` means participation is allowed by lifecycle/timing, not that payment is already Paid.

26. **Lifecycle endpoint.** Admin-only `GET /api/v1/enrollments/{id}/evaluation-lifecycle` uses explicit Pydantic schemas for enrollment status, product, cohort, start/end timing, unknown timing reason, early/normal eligibility, completed, evaluation_complete, opportunities, cycles and legacy payments. The retained `evaluation_complete` boolean only summarizes whether any historical cycle passed; it does not mean all milestones are complete and never gates participation. No opportunity uses an `evaluation_complete` availability state. It does not label evaluation success as completed training.

27. **Central registry.** Deferred. Building a paginated one-row-per-enrollment registry efficiently needs a separate batch query implementation; calling the single-enrollment service for every registry row would create N+1 queries. The lifecycle endpoint is the foundation for the next step.

28. **Constraints/concurrency.** Unique database indexes protect one payment and one cycle per enrollment/milestone while allowing any number of legacy NULL milestones. Reward's existing cycle uniqueness remains. PostgreSQL enrollment row locks serialize participation creation, preventing concurrent cycles at different milestones and sequence races. Cycle row locks serialize phase creation with existing duplicate-phase checks; no new all-history phase uniqueness constraint is imposed on potentially duplicated legacy data. Attempt/payment result writes lock their rows. Integrity conflicts in evaluation mutations map to 409. SQLite test uniqueness is verified; PostgreSQL concurrency behavior has not been live-tested. Direct SQL writers must obey phase rules; SQLite does not provide PostgreSQL row-lock semantics.

29. **Query efficiency.** A lifecycle read loads context plus enrollment-scoped cycles, attempts, rewards and payments in a constant number of queries (at most seven), then builds maps in memory. No queries per milestone/cycle. Milestone indexes also serve enrollment lookups. No global scheduler or per-future-month materialization.

30. **Focused tests.** Correction-focused run: **41 passed** across opportunity and evaluation/reward modules. The prior broader focused run had **91 passed** across these modules plus Finance, Dashboard summary/operations and Academy operations. Existing phase/reward tests now explicitly pay the first opportunity and use a fixed cohort/business date. New tests cover paid/pending/failed/missing fee, duplicate payment/cycle database protection, skips, both failure phases and fresh PRE, all three opening dates, month-end/leap/year rollover, ended cohort, missing cohort/duration, Floor rejection, legacy reads, early/normal eligibility, receipt preservation, repeated disbursement, continued roster access, immutable course finances, Finance/Dashboard new-payment revenue, authentication and cycle-date recheck. Added correction regressions cover three separately paid milestones with three independent Rewards, fresh PRE gating at each milestone, and early eligibility retained after a later failure.

31. **Full backend suite.** After the business-rule correction, `pytest -q`: **195 passed** (including the two new multi-milestone regressions). Initial sandbox run had 181 passes plus consent-document temporary-directory permission failures. Required rerun outside the sandbox passed all tests. Existing dependency/datetime deprecation warnings remain.

32. **Alembic head.** Before: `9f2c4b7a1d30 (head)`. After: `e12a4b6c8d90 (head)`. One head in each case.

33. **Migration verification.** Local PostgreSQL became available and `alembic upgrade head` successfully applied `e12a4b6c8d90` from `9f2c4b7a1d30`. Actual PostgreSQL columns, unique indexes and foreign keys were inspected. Existing enrollment/payment/product row counts and checksums were unchanged. Live API scenarios A–J passed against this migrated database, with verification records rolled back afterward. Downgrade and simultaneous-client race tests have not been performed. See the dated verification report below.

34. **Diff check.** `git diff --check` passed. No frontend files were changed.

35. **Finance.** Existing Finance tests passed. Retaining the evaluation payment table keeps paid evaluation fees included in revenue; explicit new-payment revenue regression passed. Existing reward registry behavior remains.

36. **Dashboard.** Existing summary/operations tests passed. New milestone payments remain included in revenue through the existing table. Evaluation/reward counts and UI were not redesigned.

37. **Operations/Attendance.** Full backend suite includes Academy operations, attendance, enrollment management, consent/admission payments and subscriptions. These passed without changes to their business logic.

38. **Deferred concerns.** Safe completion-specific mutation, central registry, reviewed legacy milestone mapping, product-configurable fee, schedule snapshots, and production concurrency integration tests. No frontend, Floor lifecycle, gateway, refunds, notification, audit-log or assignment work was introduced.

39. **Next frontend step.** With migration now applied, build an Academy lifecycle workspace using this read endpoint and opportunity payment/cycle mutations, followed by existing phase/reward actions. Show evaluation outcome, early eligibility, normal eligibility and enrollment status distinctly. Add the dedicated backend completion guard before offering optional completion; keep continuing attendance a valid choice. Add a batch registry endpoint if a central evaluation list is part of that scope.


# PostgreSQL migration and live verification — 2026-09-04

1. **Connectivity:** Configured local PostgreSQL was reachable using the existing backend environment. No credential, Docker or application configuration changes.
2. **Revision before:** `alembic current` returned `9f2c4b7a1d30`. `heads` returned one head; verbose history confirmed the linear chain.
3. **New migration:** `e12a4b6c8d90`, parent `9f2c4b7a1d30`.
4. **Upgrade:** `alembic upgrade head` succeeded against PostgreSQL with transactional DDL. No migration repair or regeneration was needed.
5. **Revision after:** Both `current` and `heads` returned `e12a4b6c8d90 (head)`; exactly one head.
6. **Schema:** Actual PostgreSQL metadata confirms nullable INTEGER `opportunity_number` columns on cycle/payment with no server defaults, and nullable UUID payment `retry_of_cycle_id`. `uq_cycle_opportunity` and `uq_payment_opportunity` are unique indexes over `(enrollment_id, opportunity_number)`; PostgreSQL enforces uniqueness for non-NULL milestones while allowing legacy NULLs. Enrollment/retry foreign keys remain; attempt-to-cycle and reward-to-cycle foreign keys remain. `ix_reward_evaluation_cycle_id` remains unique per cycle, not per enrollment. No database phase uniqueness was added: duplicate-phase validation and same-cycle creation serialization are application-enforced with PostgreSQL row locks. Paid-before-cycle, timing, Academy scope and status rules are application-enforced. Fee/status/currency/creation defaults are supplied by the ORM, not new server defaults. There is no direct payment-to-cycle foreign key; their enrollment/milestone keys identify the relationship.
7. **Legacy compatibility:** The real database contained zero cycles, attempts, retry payments and rewards before upgrade. Therefore no claim of migrating existing legacy evaluation rows is made; legacy compatibility is covered by the test suite. Foreign-key orphan queries returned zero. The existing six enrollments, seven ordinary payments and three products retained identical full-row checksums before migration, after migration and after live verification.
8. **Focused suite:** **93 passed, 710 warnings in 31.68s.** Selection: `test_evaluation_opportunities.py`, `test_evaluations.py`, `test_finance.py`, `test_dashboard_summary.py`, `test_dashboard_operations.py`, `test_academy_operations.py`. No failures; warnings include pre-existing deprecations and the sandbox's pytest cache restriction.
9. **Full suite:** **195 passed, 1451 warnings in 109.93s (0:01:49)** from `pytest -q`. No tests excluded. Run outside the sandbox to avoid the previously diagnosed Windows consent-document temporary-directory restriction; no consent-document failures occurred. The regular project suite explicitly uses isolated SQLite databases; it is not presented as PostgreSQL coverage. Separate live API verification used the migrated PostgreSQL database.
10. **A — skip:** Month 2 payment/cycle succeeded without Month 1 participation. Cycle sequence was 1, explicit milestone was 2. Month 1 remained visible and unused, without a payment. FINAL was rejected until a fresh PRE.
11. **B — failure:** Paid Month 1 PRE failed and remained closed. Month 2 rejected the old fee, required a separate Paid payment, then created a fresh cycle/PRE.
12. **C — prior success:** Month 1 PRE/FINAL passed and Reward disbursed. Early eligibility became true, normal eligibility remained false and status remained Active. Month 2 was available on its date and accepted a fresh payment/cycle.
13. **D — sticky eligibility:** The same student's Month 2 PRE failed. Month 1 qualification still made early eligibility true.
14. **E — multiple Rewards:** One Academy enrollment completed Months 1, 2 and 3 with three separate Paid payments, three independent successful cycles and three distinct disbursed Rewards. A duplicate Reward per cycle was rejected with 409.
15. **F — first payment gate:** First-ever cycle returned 402 with no payment, with Pending and with Failed. Paid unlocked it.
16. **G — calendar dates:** A January 31 start returned February 28, March 31 and April 30. February 27 rejected participation; February 28 admitted Month 1; March 31 and April 30 opened the corresponding milestones inclusively. Leap-year and year-rollover cases also pass in focused tests.
17. **H — Academy-only:** Academy scenarios succeeded; a Floor enrollment's milestone payment and cycle requests both returned 400. No Floor behavior added.
18. **I — attendance:** After successful Month 1 and disbursed Reward, the still-Active enrollment appeared in the existing Academy session roster endpoint.
19. **J — finances:** Across verification enrollments, product price, enrollment fee and ordinary payment amount remained INR 100,000, ordinary status remained Paid and its original timestamp remained unchanged. Existing real course data also retained its checksums. No refunds/proration occurred.
20. **Normal eligibility:** Skipped, failed and passed examples returned false on April 29, true on April 30 and May 1, while remaining Active.
21. **Three dimensions:** Explicitly observed `early_completion_eligible=true`, `normal_completion_eligible=false`, `completed=false`, `status=active` after Month 1 success and reward completion.
22. **Disbursement:** An existing February 15 receipt timestamp survived payout unchanged; absent receipt was populated implicitly. Repeated disbursement returned 409. Finance reward registry returned `disbursed` for the verified reward.
23. **Lifecycle shape:** The real API returned enrollment/product/cohort context, start/end timing, separate completion fields, explicit milestone numbers/dates, payment detail, cycle identity/sequence, attempts, result and reward state. Example after three completed opportunities appears below.
24. **Opportunity representation:** Derived, not materialized. Unused earlier/future opportunities stayed visible with no payment/cycle. Only participation created records. Date changes altered availability without creating future rows.
25. **Queries:** Instrumented one three-cycle enrollment read: exactly **7 SELECTs**, grouped by enrollment, with in-memory mapping rather than per-cycle/per-opportunity reads. Admin authentication was overridden in this verification harness and is not included in this count. No central registry endpoint exists.
26. **Diff check:** `git diff --check` passed; final staged/unstaged checks are also performed before delivery.
27. **Git status:** Branch remains `feature/evaluation-lifecycle-v1`. Existing implementation changes are retained. Intended new migration/backend files and this architecture report are added to the index for tracking; no commit, push or merge. No frontend changes, database dump, verification script, storage artifact, secret or Docker-generated file is introduced.
28. **Fixes during verification:** No backend or migration fixes were necessary. Only this architecture/verification report was updated. API verification used deterministic dates, seeded fictional records and actual route handlers against PostgreSQL. Requests committed savepoints inside an outer transaction; that transaction was rolled back, and empty evaluation tables/original course-data checksums were reconfirmed. Admin authorization was overridden for these business-flow checks; authentication remains covered by the regular suite.
29. **Limitations:** No live legacy migration evidence because none existed. No downgrade of the development DB and no concurrent-client stress testing. Existing generic admin completion mutation remains; an eligibility-gated completion endpoint and efficient central registry remain deferred. Full-suite deprecation warnings are unrelated to this change.
30. **Readiness:** Migration and live business behavior are verified. Backend is ready for the opportunity/payment/evaluation/reward lifecycle frontend. Add a dedicated eligibility-gated completion action before enabling an optional completion button; add a batch registry endpoint if the frontend scope includes a central list. No frontend implementation in this task.

Representative live lifecycle projection (UUIDs and full nested details omitted):

```json
{
  "status": "active",
  "early_completion_eligible": true,
  "normal_completion_eligible": true,
  "completed": false,
  "opportunities": [
    {"opportunity_number": 1, "available_from": "2026-02-28", "state": "used", "payment_status": "paid", "cycle_number": 1, "result": "passed", "reward_state": "disbursed"},
    {"opportunity_number": 2, "available_from": "2026-03-31", "state": "used", "payment_status": "paid", "cycle_number": 2, "result": "passed", "reward_state": "disbursed"},
    {"opportunity_number": 3, "available_from": "2026-04-30", "state": "used", "payment_status": "paid", "cycle_number": 3, "result": "passed", "reward_state": "disbursed"}
  ]
}
```
