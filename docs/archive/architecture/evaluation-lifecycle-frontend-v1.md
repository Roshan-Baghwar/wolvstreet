> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](../README.md)
> and [the current documentation hierarchy](../../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Evaluation & Completion Lifecycle Frontend V1

Review report, 2026-09-04. Branch: `feature/evaluation-lifecycle-v1`. No commit, push or merge performed.

1. **Completion endpoint:** Added authenticated `POST /api/v1/enrollments/{enrollment_id}/complete` in `backend/app/api/routes/evaluation_workspace.py`. It locks the enrollment, changes only status, and returns `{ mode, lifecycle }`. No migration or stored completion-mode field was added.

2. **Eligibility:** Requires an existing Active Academy enrollment and shared lifecycle early or normal eligibility. Missing enrollment returns 404; non-Academy returns 400; ineligible, inactive and already completed return 409. Normal takes precedence when both eligibility flags are true. No automatic completion after evaluation success or Reward disbursement.

3. **Registry API:** Added authenticated `GET /api/v1/admin/evaluations`, Academy-only, one summary per enrollment, with joined student/product/cohort context, fees, opportunity counts, current/next opportunity, phase, latest result, payment/Reward summaries and separate completion flags. Five grouped data SELECTs for a nonempty candidate set; one for an empty set. Authentication queries are additional. Detail and registry share the same pure lifecycle derivation; no frontend detail-request loop or per-enrollment SQL loop.

4. **Registry frontend:** `/admin/evaluations` provides an operational enrollment registry. Desktop uses a semantic table, mobile uses cards. Each row links to the canonical workspace; mutations are not duplicated in the registry.

5. **Filters/pagination:** Student name/email/phone search, enrollment status, evaluation state, evaluation payment state, current availability, early eligibility and Academy product. API also accepts cohort. URL query parameters preserve applied filters across refresh/Back. Uses `limit=25`, offset and total, ordered by enrollment date descending and ID. Derived filters run before pagination, so totals and membership are correct. Payment summary prioritizes pending, failed, paid, refunded; Reward summary prioritizes unfinished work over completed history.

6. **Navigation:** Restored Evaluations after Sessions under the existing Operations sidebar group. Dashboard metrics and Operations metrics were not redesigned.

7. **Lifecycle route:** `/admin/enrollments/:enrollmentId/evaluation` is the canonical Academy evaluation/completion workspace. It links to Evaluations, Student details & attendance, and Finance Rewards.

8. **Student Details:** Academy enrollment cards now link to Manage Evaluation. No additional lifecycle requests are made for each student enrollment card. Browser navigation from Student Details to lifecycle and back was checked.

9. **Header/context:** Student name/email, Academy product, cohort, enrollment status, course dates, full enrollment fee, early eligibility and normal eligibility are shown separately. Lifecycle detail now includes Student and fee context; it requires at most eight data SELECTs, independent of milestone/cycle count.

10. **Timeline:** Renders every backend opportunity with its explicit milestone number, opening date, availability, Evaluation Fee, cycle, PRE, FINAL, result and cycle-specific Reward. Cycle sequence is never used to infer milestone identity. Legacy cycles/payments have a separate history section.

11. **Future opportunities:** Show `Opens <date>` and no payment/cycle action. A future date takes display precedence over another cycle being in progress. Inactive/completed enrollment remains the stronger gate, with an explanation. Opportunities remain visible.

12. **Skipped opportunities:** Month 2 can be paid and started without Month 1. Browser check confirmed cycle sequence 1 attached to opportunity 2, with Month 1 unused and no fee. Existing backend forward-milestone rules remain authoritative.

13. **Evaluation payments:** Create Evaluation Fee creates Pending and refreshes. The specific opportunity's Paid fee unlocks Start Evaluation. Amount/currency, status, paid timestamp and reference are displayed separately from Academy course payments.

14. **Payment confirmation:** Mark Evaluation Fee Paid names student, opportunity, amount/currency and irreversible Paid state; optional reference is supported. No refund/reversal controls were introduced.

15. **Cycle creation:** Start Evaluation calls the explicit milestone API and refreshes to PRE required. Every participation has its own fee and cycle. No cycle is created merely by creating a payment.

16. **PRE:** Optional provider and neutral Account Size input at creation. Start PRE precedes Pass/Fail controls. Terminal results require confirmation with phase, current state, requested result and optional notes. Stored notes/account/timestamps remain visible.

17. **FINAL:** Offered only after this cycle's PRE passes. Create, Start and confirmed Pass/Fail mirror PRE. Passing FINAL unlocks explicit Reward creation, not enrollment completion.

18. **Failure:** Failed opportunity stays closed with history visible. FINAL is unavailable after PRE failure. Nothing automatically creates or pays a later opportunity. Existing backend tests cover PRE and FINAL failure.

19. **Prior success/later participation:** Browser verified Month 1 passed plus disbursed Reward, enrollment still Active, Month 2 separately paid and fresh PRE cycle available. No global evaluation-success gate disables later milestones.

20. **Multiple successful opportunities:** Browser completed Month 1 and Month 2 independently in one Active enrollment. Backend regression also covers all three milestones and rejects FINAL before the new cycle's PRE passes.

21. **Multiple Rewards:** Each successful cycle displays its own Reward under its opportunity. Browser verified two separate disbursed Rewards in one enrollment. Earlier successful cycles are retained when later cycles fail.

22. **Reward creation:** Confirmed form shows INR student/retained amounts, defaults student amount to the existing INR 50,000 default and requires retained amount. Copy explicitly says creating the record does not transfer money.

23. **Disbursement:** Record Reward as Disbursed confirms student/opportunity, both amounts, receipt state and possible early-eligibility effect. Uses the existing hardened endpoint without supplying/replacing receipt time; existing receipt is preserved and absent receipt follows existing implicit-recording semantics. This records operational state, not an electronic transfer. Finance link and terminology are retained.

24. **Sticky early eligibility:** UI reads the backend flag. Browser verified Month 1 passed/disbursed followed by Month 2 PRE failed: early eligibility remained available. Completion regression covers this same history.

25. **Early completion UI:** Prominent nonmodal Early Completion Available section, continued attendance/later opportunities explanation, no Continue mutation, and confirmed Complete Academy Early. Browser checked leaving Active after qualification, then explicit completion.

26. **Normal completion UI:** Complete Academy uses the same guarded endpoint and does not require evaluation success. A single normal action is preferred when both flags are true. Browser verified an ended course with zero evaluation participation completed successfully.

27. **Completed state:** Displays Academy Completed and preserves payment/cycle/attempt/Reward history. All lifecycle mutation controls disappear, including for future opportunities. Browser verified early and normal completion; stale second-tab completion refreshed into this state.

28. **Course fee messaging:** Evaluation fees are separate. Full Academy price remains unchanged whether already paid or still owed. Early exit is optional and creates no refund, proration or credit. Completion confirmation states no automatic Floor enrollment. Backend tests compare ordinary payments/product/evaluation histories before and after completion and verify unchanged enrollment fee and enrollment count.

29. **Academy-only:** API registry excludes Floor. Completion rejects Floor. Direct non-Academy lifecycle URLs render a not-applicable state without Academy controls. Backend scope checks pass; no Floor lifecycle was added.

30. **Errors/conflicts:** Backend messages are surfaced; shared client now also reads structured validation messages. 400/402/409 mutations close stale confirmations and reload authoritative lifecycle state; other uncertain failures require a reload before more actions. Synchronous pending guard and disabled buttons prevent local double submission. Browser used two tabs with stale completion dialogs: first succeeded; second displayed `Academy enrollment is already completed.`, refreshed, and preserved both Rewards. A stopped local API produced a readable error and Try again control.

31. **Loading/empty states:** Registry loading, API error/retry, no-enrollment and filtered-empty states; lifecycle loading, missing enrollment, API error/retry, unsupported product, unknown schedule, future opportunities and completed history. Browser verified filtered-empty and API outage behavior. Backend source remains authoritative after each successful mutation and on registry re-entry.

32. **Responsive:** Registry table/cards follow existing Finance breakpoints. Lifecycle stacks opportunity sections and PRE/FINAL on small screens; forms/dialogs wrap and scroll. Browser visually inspected 390 x 844 mobile header, filters and completion dialog; no horizontal document overflow was observed. Desktop registry/workspace were also inspected. Temporary viewport override was reset.

33. **Accessibility:** Semantic headings, labeled opportunity articles, scoped table headers, explicit text statuses, labels, visible focus, at least 42px action height and live success/error regions. Native modal dialog supplies focus trapping; Escape cancels when idle, focus restores to its trigger when still present. Keyboard Escape and Enter were exercised. This is not a comprehensive screen-reader or device audit.

34. **Focused backend tests:** Final `pytest tests/test_evaluation_opportunities.py tests/test_evaluations.py -q`: **46 passed, 348 warnings, 21.97s**. Added completion authorization/missing/Academy/eligibility/duplicate and financial/history preservation cases, early/normal/both modes, sticky eligibility after failure, registry filtering/pagination and five-query regression. Existing lifecycle and Reward tests passed.

35. **Full backend tests:** **200 passed, 1468 warnings, 141.92s**. Includes Dashboard, Finance, Students/auth, enrollment management, admissions/course payments, operations/attendance, subscriptions and consent documents. Existing dependency/datetime deprecation warnings remain. Suite uses isolated SQLite; PostgreSQL browser verification is separate. Windows temporary-directory access required running the suite outside the restrictive sandbox. The final display-priority adjustment was additionally covered by the final focused run.

36. **Frontend lint:** Final `npm run lint` passed. No new frontend testing framework was introduced.

37. **Frontend build:** Final `npm run build` passed, 1,864 modules; CSS 118.31 kB and JS 398.96 kB before gzip. Vite required sandbox escalation for child-process creation. No deployment was performed.

38. **Diff checks:** Working-tree and staged `git diff --check` passed. New untracked files are checked separately with `git diff --no-index --check`. Existing line-ending conversion notices are not whitespace errors.

39. **Git state:** Branch remains `feature/evaluation-lifecycle-v1`. Preserved the six earlier staged additions (migration, policy, lifecycle schema/service, opportunities tests, backend report), including their newer unstaged edits. Existing backend evaluation/reward/model/schema/test modifications remain. This delivery additionally changes main router registration, frontend shared API errors, routes, sidebar and Student Details integration. New files: `backend/app/api/routes/evaluation_workspace.py`, `frontend/src/api/evaluations.js`, `frontend/src/pages/admin/{Evaluations.jsx,EvaluationLifecycle.jsx,Evaluations.css,evaluationFormat.js}`, and this report. These new files remain untracked pending review; include them and all unstaged edits in any later feature commit. Nothing unrelated was staged. No commit, push or merge.

40. **Limitations and verification boundaries:** Registry has bounded query count but batches all SQL-filtered candidate histories before derived filtering/pagination; it is not database-paginated at large enrollment volumes. Summary payment/Reward states prioritize pending work, with full per-opportunity truth in detail. Completion mode is returned at mutation time, not persisted as a historical audit field. Existing permissive generic enrollment status endpoint is unchanged; this UI uses only the guarded endpoint. No new audit system, gateway transfer, legacy data mapping, schedule snapshot or product-specific fee configuration. No simultaneous PostgreSQL concurrency stress test, migration downgrade or comprehensive assistive-technology audit. Browser tests used actual API/auth and PostgreSQL inside rollback transactions with serialized requests, so the two-tab test verifies stale-state handling, not simultaneous-write locking. Initial synthetic `.invalid` email data failed existing Student response validation; regenerated fixtures used valid example.com addresses for integration checks. Temporary fixture/server/script were removed, and the synthetic admin was logged out.

41. **Exact live checklist before merge:** Use disposable staging records and the applied `e12a4b6c8d90` schema. Run the checklist below with your normal admin account. These are review checks, not permission to mutate real student finances.

## Pre-merge live checklist

- [ ] Prepare Active Academy enrollment A with three milestones, Months 1 and 2 currently available, Month 3 future, full ordinary course fee/payment recorded. Prepare enrollment B with Month 2 available but Month 1 unused, and C with course end reached and no evaluations. Use a separate Floor enrollment for scope checks.
- [ ] Open Operations > Evaluations; confirm one row per Academy enrollment and no Floor row. Search by name/email/phone; apply status, state, payment, availability, early eligibility and product filters. With more than 25 candidates, verify total, stable Next/Previous pages, Back and direct refresh. Search for a nonexistent student and reset.
- [ ] Open A from registry and from Student Details. Confirm same canonical URL, context/fee, all three milestones, Month 3 opening date and absence of future actions. Confirm ordinary Academy payment remains separate.
- [ ] On A Month 1: create fee -> Pending; inspect/cancel Paid confirmation; reopen and confirm with reference -> Paid. Start Evaluation -> fresh PRE required. Create PRE with optional provider/Account Size, Start PRE, confirm Pass with notes. Create FINAL, Start FINAL, confirm Pass. Verify A remains Active throughout.
- [ ] Create Month 1 Reward with reviewed student/retained amounts; confirm that this does not transfer money. Record disbursement after reviewing receipt behavior. Verify separate early/normal eligibility and the nonblocking early section. Leave A Active and confirm it remains in its existing Academy attendance roster.
- [ ] On A Month 2, verify a fresh fee is required despite Month 1 success/Reward. Pay and start a fresh PRE cycle; fail PRE. Verify Month 1 history and Early Completion Available remain, with no FINAL action on failed Month 2.
- [ ] On B, skip Month 1 and pay/start Month 2 directly. Confirm explicit opportunity 2 and cycle 1, with Month 1 still unused. Complete PRE/FINAL and Reward. On a further disposable enrollment, pass and disburse Months 1 and 2 separately; confirm two Rewards under their own opportunities and continued Active status. Repeat Month 3 when its date arrives.
- [ ] Open eligible A in two tabs; open Complete Academy Early in both. Cancel once with Escape and test keyboard navigation. Complete in one tab, then submit the stale second dialog: expect understandable 409, refresh and no duplicate state change. Confirm Completed, preserved history, no future lifecycle controls, unchanged course fee/payments and no new Floor enrollment. Confirm attendance history remains accessible.
- [ ] On C, use Complete Academy without evaluation success. If both early and normal flags are true on another record, confirm there is only one Complete Academy action and response mode is normal.
- [ ] In a disposable API/test client, attempt missing/ineligible/non-Academy/duplicate completion and duplicate payment/cycle/Reward actions. Expect validation/conflict details; never bypass using the generic enrollment status endpoint during lifecycle acceptance testing.
- [ ] Open nonexistent and Floor lifecycle URLs, a missing-schedule Academy enrollment, a future-only enrollment and a Completed enrollment. Confirm explanatory states and appropriate absence of mutations.
- [ ] Interrupt/restart only the disposable test API while registry/workspace is open. Verify error, Try again, state refresh and no accidental second mutation. Inspect mobile cards, opportunity sections and confirmation dialogs at 390px and desktop width; test Tab, Shift+Tab, Enter and Escape.
- [ ] Open Dashboard, Finance Rewards, Students/Enrollments, Operations, Sessions and attendance. Confirm counts/course-payment behavior remain consistent. Re-run backend suite, frontend lint/build and staged/unstaged/new-file diff checks on the exact reviewed tree.

## Executed browser scenarios and cleanup evidence

All seven requested business scenarios were exercised through the frontend with actual local PostgreSQL/API calls: first paid opportunity through disbursement; later fresh paid opportunity after success; sticky eligibility after later failure; skipped first opportunity; two independent successful cycles/Rewards; explicit early exit; normal completion with no evaluation. Additional checks covered direct refresh, Back, filtered-empty registry, two-tab stale completion, API outage/retry control, mobile layouts/dialog, keyboard cancellation and adjacent Finance/Student/Attendance/Sessions/Operations navigation. Dashboard loaded successfully during both verification sessions.

Verification used synthetic admin/student records in an outer PostgreSQL transaction, with API commits confined to savepoints. All verification transactions rolled back. Final database checks:

| Table | Final count | Full-row checksum |
| --- | ---: | --- |
| enrollment | 6 | `41288f906045bc769c43a46f0dc35a0f` |
| payment | 7 | `51b36199f60b767049927ce36f3ee16f` |
| product | 3 | `a871bd778818b5a69d968f8872141357` |

These match the original pre-verification values. Cycle, evaluation payment, attempt and Reward tables each contain zero rows, as before verification. Synthetic admin/student counts are zero. Revision remains `e12a4b6c8d90`. Temporary API/Vite processes are stopped and `.verify_lifecycle_ui.py` is removed. No real payout or student completion was persisted.
