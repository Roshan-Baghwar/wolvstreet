# Academy Admin V1 release-blocking repair report

Branch: `feature/admin-system-audit`. No commit, push or merge performed.
Scope: F1–F11 plus E3/E4; no Floor implementation, monthly Academy workflow,
or unrelated P2/P3 work.

1. **Files changed.** 44 files; complete inventory below. Historical Alembic revisions,
   model tables and existing development data were not rewritten.
2. **F1 course-payment integrity.** Manual creation, gateway creation, manual
   status changes and verified webhooks share an enrollment-level PostgreSQL
   lock. Another Paid ordinary Academy row closes collection. A second row
   cannot become Paid. Evaluation fees remain independent. Same-row manual
   Paid retains 409 idempotency; duplicate webhooks return `already_processed`.
3. **Pending/link semantics.** Reuse Pending manual rows; explicitly mark an
   uncollected manual attempt Failed before switching methods. One unresolved
   gateway attempt blocks additional gateway/manual collection. Recover known
   link IDs through Razorpay; expired/cancelled links become Failed. Preserve
   known IDs when a response omits its URL. Local missing-credential failure is
   Failed because no request was sent; ambiguous network failures remain Pending
   for operator reconciliation. Failed/Refunded history is never deleted. Details
   and the exceptional reconciliation boundary are in
   `docs/academy-v1-payment-operations.md`.
4. **Payment refresh.** Every payment mutation refreshes backend payment and
   enrollment state. Refresh Payments is available for external gateway activity.
   It clears links and stale success messages; Paid data hides collection actions.
   Failed refreshes leave collection disabled until state is known. No polling.
5. **E4 truthfulness.** Payment history displays `consent_warning`. Active
   enrollment alone never declares the course fee Paid. Historical cards do not
   invite collection or consent completion.
6. **F2 Leads.** Generic Converted PATCH returns 409. Converted is absent from
   ordinary editing but preserved for display/filtering. Real conversion owns
   Student creation and conversion state; converted Leads cannot be reverted.
7. **F3 datetime.** UTC timestamps are rendered in browser-local time, then
   converted once on save. Unchanged time preserves seconds/milliseconds. Cancel
   and reopen use the same conversion. Absent/Excused clear check-in values.
8. **F4 history.** Persisted milestone numbers outside the derived schedule are
   included as Historical, without fabricated dates or mutation controls. Their
   payment, cycle, PRE, FINAL and Reward remain readable. Non-milestone legacy
   history remains separate and readable.
9. **Timing edits.** Duration cannot remove a milestone with an existing cycle
   or evaluation payment. Unused future duration changes remain possible.
   Cohort date changes are rejected once evaluation participation exists;
   existing session-bound protections remain. Both edit UIs explain timing impact.
10. **F5 catalog constraints.** New Academy products require One-time billing
    and a positive duration. Backend updates enforce the invariant while permitting
    conservative legacy rename/retirement; unsupported legacy products remain
    readable and cannot accept new enrollments. Floor Monthly catalog records
    remain representable. No subscription workflow was implemented.
11. **F6 inactive lifecycle.** Payment, cycle, PRE/FINAL and Reward mutations
    require Active Academy enrollment. Parent locks serialize these with status
    changes/completion. Pending/Completed/Withdrawn history remains readable.
12. **Completion bypass.** Generic Academy status PATCH cannot complete an
    enrollment or reopen/change a Completed enrollment. Guarded `/complete` is
    canonical and existing legitimate status operations remain available.
13. **F7 attendance.** Attendance create/update locks the session and rejects
    Cancelled state with 409. Stale-editor create/correction requests are tested.
    Session cancellation shares the lock; creation also checks enrollment under lock.
14. **Cancellation confirmation.** An inline confirmation explains that entry
    and correction become unavailable while cancelled. Keep Session cancels the
    change. Cancellation/reopening remains reversible.
15. **F8 Reward amounts.** Decimal Pydantic fields reject either negative amount
    with 422. Zero/nonnegative amounts remain valid. Frontend minimums remain.
16. **E3 consents.** Completed/Withdrawn Academy enrollments cannot accept new
    URL consents or uploads. Existing documents remain authenticated/readable.
    Pending admission consent collection remains allowed.
17. **F10 accessibility.** Tablet links retain group-qualified accessible names.
    Closed mobile sidebar is inert and aria-hidden; keyboard navigation skips it.
18. **F9 API configuration.** `VITE_API_BASE_URL` supports deployment configuration
    with the local `http://localhost:8000/api/v1` fallback. `.env.example` and
    build-time/CORS instructions are provided; no production domain or secrets added.
19. **F11 strategy.** Frozen explicit SQL baseline plus transactional empty-only
    bootstrap/stamp at `e12a4b6c8d90`. Historical migrations are unchanged. The
    bootstrap refuses populated schemas and checks the single expected head.
    `create_admin` assumes provisioned schema and no longer calls `create_all`.
20. **Existing DB verification.** `alembic current`, `alembic upgrade head` and
    `alembic heads` passed at `e12a4b6c8d90`, exactly one head. Existing column
    inventory was unchanged; no application records were seeded/deleted there.
21. **Fresh PostgreSQL verification.** Empty template0 database bootstrap,
    upgrade/current/heads and Alembic model comparison passed. 16 tables including
    version metadata; zero model schema differences and zero existing/fresh column
    inventory differences. Populated bootstrap refusal passed. Generated temporary
    databases were removed; the final run used
    `wolvs_bootstrap_test_3cbb4f8718d0458e`.
22. **Admin creation.** Real `create_admin.main()` successfully created a test
    admin after fresh provisioning; password verification and active status passed.
    The account disappeared with its disposable database.
23. **Focused tests.** 29 repair cases, two historical document retrieval cases,
    updated existing contract tests, one Node datetime test covering the required
    status/time combinations, and PostgreSQL concurrency integration checks.
    Concurrent manual creation reused one Pending row; competing Paid mutations
    yielded 200/409 and exactly one Paid row.
24. **Full backend.** Final `pytest -q -p no:cacheprovider --tb=short`: **230 passed**
    in 167.77 seconds, exit 0. Cache was disabled because the existing cache is
    inaccessible. Consent tests required an unsandboxed rerun to access temporary
    files. Dependency/legacy UTC deprecation warnings remain outside this pass.
25. **Frontend lint.** `npm run lint` passed, exit 0.
26. **Frontend build.** `npm run build` passed, exit 0. Final generated bundle:
    403.21 kB JS / 110.04 kB gzip, 118.31 kB CSS / 17.93 kB gzip.
27. **Browser acceptance.** Isolated in-memory backend and mocked gateway;
    no live Razorpay money movement or development-data mutation. Verified:
    ordinary Lead dropdown excludes Converted; real conversion succeeds; Active
    without Paid is collectible; recovered link survives page reload; signed mock
    gateway receipt plus Refresh hides stale links/actions; consent warning visible;
    unchanged notes-only attendance preserves `2026-02-01T04:00:27` while displaying
    09:30 IST; explicit 10:15 IST saves `04:45:00` UTC with Late; cancellation
    confirmation/freeze/reopen; One-time-only Academy form with required minimum 1;
    historical Opportunity 3 with PRE/FINAL/payment/Reward under duration 1;
    completed lifecycle and missing-consent card read-only; both negative Reward
    inputs fail browser range validation; tablet accessible names; closed mobile
    sidebar inert and skipped by Tab. Local fallback login rendered and backend
    health returned 200; authenticated mutation checks used the isolated API URL.
    Test tabs, viewport override and temporary servers were cleaned up.
28. **Diff check.** `git diff --check` passed. New-file whitespace was checked
    separately because ordinary diff does not include untracked files.
29. **Git status.** Intended edits/new files remain unstaged on
    `feature/admin-system-audit`. No commit/push/merge. The pre-existing inaccessible
    root `.pytest_cache` warning remains; temporary consent-test directories from
    this pass were removed.
30. **Remaining P2/P3.** Deferred as requested: Finance cancellation/races,
    dashboard metrics, receipt-only Rewards, generic modal/404 work, notification
    refresh, registry scalability, dead CSS/unused exports, global datetime work,
    frontend framework, subscription redesign and Floor operations.
31. **Audit corrections.** No requested finding was disproved. F4 was a projection
    visibility defect, not deletion of stored history. The gateway already stores
    a link ID, which is sufficient to retrieve its URL; URL persistence was not
    necessary. These distinctions informed the repairs.
32. **UX-polish readiness.** Ready for the scoped Academy Admin V1 UX-polish pass.
    Ambiguous existing gateway attempts still require controlled reconciliation;
    this pass deliberately does not add a reconciliation product or live gateway
    settlement test. This is not a production deployment sign-off.

## Complete changed-file inventory

Inventory is generated from the final working tree and includes this report.

- `backend/alembic/bootstrap_e12a4b6c8d90.sql`
- `backend/app/api/routes/academy_operations.py`
- `backend/app/api/routes/cohorts.py`
- `backend/app/api/routes/consents.py`
- `backend/app/api/routes/enrollments.py`
- `backend/app/api/routes/evaluation_workspace.py`
- `backend/app/api/routes/evaluations.py`
- `backend/app/api/routes/gateway.py`
- `backend/app/api/routes/leads.py`
- `backend/app/api/routes/payments.py`
- `backend/app/api/routes/products.py`
- `backend/app/api/routes/rewards.py`
- `backend/app/api/routes/webhooks.py`
- `backend/app/core/razorpay_client.py`
- `backend/app/schemas/evaluation_lifecycle.py`
- `backend/app/schemas/product.py`
- `backend/app/schemas/reward.py`
- `backend/app/scripts/bootstrap_database.py`
- `backend/app/scripts/create_admin.py`
- `backend/app/scripts/verify_database_bootstrap.py`
- `backend/app/services/course_payment.py`
- `backend/app/services/enrollment_guards.py`
- `backend/app/services/evaluation_lifecycle.py`
- `backend/tests/test_academy_operations.py`
- `backend/tests/test_consent_documents.py`
- `backend/tests/test_evaluation_opportunities.py`
- `backend/tests/test_leads.py`
- `backend/tests/test_products.py`
- `backend/tests/test_release_repairs.py`
- `backend/tests/test_subscriptions.py`
- `docs/academy-database-provisioning.md`
- `docs/academy-v1-payment-operations.md`
- `docs/academy-v1-release-repair-report.md`
- `frontend/.env.example`
- `frontend/src/api/client.js`
- `frontend/src/components/Operations/SessionWorkspace.jsx`
- `frontend/src/components/Operations/attendanceDateTime.js`
- `frontend/src/components/Sidebar/Sidebar.jsx`
- `frontend/src/components/Students/StudentEnrollmentWorkspace.jsx`
- `frontend/src/pages/admin/Cohorts.jsx`
- `frontend/src/pages/admin/EvaluationLifecycle.jsx`
- `frontend/src/pages/admin/Leads.jsx`
- `frontend/src/pages/admin/Products.jsx`
- `frontend/tests/attendanceDateTime.test.mjs`
