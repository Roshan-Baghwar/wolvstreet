# Academy Admin V1 UX polish report

Branch: `feature/admin-system-audit`. No commit, push or merge.

The existing visual language and backend business models are preserved. Inspection
used the checkpointed release-repair report, current source, and the E1–E15 findings
provided in the request. A separate System-wide Admin Audit document was not present
in the repository's documentation inventory.

1. **Files changed:** complete inventory below. The only backend production change
   is the destination of session/attendance activity links; no business rules changed.
2. **Auth expiry:** an authenticated non-auth API 401 clears the matching stored
   token and signals AuthContext to clear the admin. Login displays “Your session
   expired. Please sign in again.” Auth endpoints are excluded; stale responses
   cannot invalidate a replacement token. Bootstrap validation also checks its token.
3. **Login destination:** ProtectedRoute's saved location is now consumed. Known
   Admin routes, including Session detail and Evaluation Lifecycle, are allowed;
   external, malformed, traversal and unknown destinations fall back to Dashboard.
   Query/fragment context is preserved. Focused Node tests cover these boundaries.
4. **Admin 404:** authenticated unknown Admin routes show Page not found and Return
   to Dashboard inside the existing layout. Resource detail routes retain their
   contextual loading/not-found behavior.
5. **Error/empty/stale states:** Products, Cohorts, cohort sessions, Session roster,
   Finance Payments/Subscriptions/Rewards and Finance overview suppress results on
   load failure. Finance pagination is hidden during loading/error. Products,
   Cohorts and roster have Retry. Roster load errors are separate from mutation
   errors. Existing Students, Enrollments, Operations and Evaluations already had
   exclusive registry states. Supporting-filter errors do not hide Evaluations or
   Sessions. Old Finance data remains internal but is not displayed as fresh.
6. **Header:** removed the unsupported health claim and green status dot; uses
   neutral Academy Admin. Operational notifications/activity refresh on pathname
   navigation and explicit Retry. A sequence guard prevents stale refresh results.
   No polling, WebSockets or new notification infrastructure.
7. **Dashboard:** labels now specify Enrollment Payments, Open Evaluation Attempts,
   UTC month boundaries, and evaluation-fee inclusion in revenue/exclusion from
   payment counts. Session scheduling and attendance activity link directly to the
   session. Existing student/enrollment/consent/payment links retain Student context.
8. **Modal accessibility:** small shared native-dialog wrapper added to Students,
   Leads, Products and Cohorts. Native modality prevents background interaction;
   focus cycles through available controls, Escape closes when safe, and focus
   returns to the opener. Existing accessible titles and visible form labels remain.
   Evaluation Lifecycle retains its existing native dialog. Global visible focus
   styling added. This is a small wrapper, not a design-system rewrite.
9. **Mutation dismissal:** Product and Student close/cancel guards retained under
   native modality. Cohort create/edit and Session creation now propagate busy state
   to the surrounding panel, blocking backdrop/Escape/close and competing operations.
   Lead conversion/status remain mutually exclusive. Session status and attendance
   saves cannot compete through the UI. Existing payment/lifecycle mutation guards
   remain. Backend duplicate safeguards are unchanged.
10. **Product retirement:** changing Active to Inactive through Edit requires the
    same native confirmation wording as the card action: historical enrollments
    remain and the product leaves new Academy enrollment choices. Retirement is
    never described as deletion. Edit is disabled during card lifecycle mutation.
11. **Overlapping requests:** Finance Payments, Subscriptions, Rewards and Sessions
    use latest-request sequence guards for success, error and completion updates,
    including initial loads and unmount cleanup. Evaluations retains AbortController.
    Browser fault injection checked a slow older failure superseded by Reset.
12. **Copy Payment Link:** clipboard writes are awaited. Success uses the existing
    accessible status area; failure uses the alert area and points to the still
    available Open Payment Link. Clipboard permission failure was reviewed in code;
    a populated gateway link was not exercised in this browser run.
13. **Capacity:** Planned capacity and explicit informational wording replace hard
    limit implications. Missing summaries show unavailable rather than perpetual
    loading. Failed summary refresh removes the old summary instead of retaining
    it silently. Enrollment behavior is unchanged.
14. **Dates:** intentionally retained the existing deterministic UTC Finance day
    filters and month calculations. Payments/Rewards display UTC times and explain
    inclusive UTC calendar days. Subscriptions distinguish UTC payment times from
    India-local billing dates/due filters. Dashboard and Finance month wording agree.
    No boundary conversion helper, timestamp migration or backend date change was
    introduced. India-local financial filtering remains a possible future product
    choice, not an implicit behavior in this release.
15. **Student sections:** Overview & Enrollments and Attendance expose selected
    state through `aria-pressed`, keeping straightforward button keyboard behavior.
16. **Payment reference:** visible wrapping Payment reference label replaces
    placeholder-only identification. Existing optional reference guidance remains.
17. **Profile:** disclosure button opens with Enter/Space, moves focus to Logout,
    closes with Escape and restores focus to the avatar. Removed menu roles because
    this simple disclosure does not implement arrow-key menu behavior. Opening the
    profile closes notifications.
18. **Finance responsiveness:** pagination wraps with available width; long
    identities/references wrap. Table wrappers contain offscreen accessibility text,
    fixing page-wide tablet overflow in Evaluations and Enrollments. Table scrolling
    and mobile cards remain intact; important typography was not reduced.
19. **Evaluation sidebar:** the canonical enrollment evaluation URL now selects
    Operations → Evaluations visually and through `aria-current="page"`, without
    selecting Enrollments or changing the route.
20. **Rewards navigation:** desktop/mobile Finance Reward rows link to their
    canonical enrollment Evaluation Lifecycle. Finance remains read-only.
21. **Evaluation registry:** added Refunded payment filter and visible supporting
    product-load failure feedback. Derived in-memory filters remain unchanged.
22. **Historical/status wording:** preserved existing Active, Completed, Withdrawn
    and Historical lifecycle wording. Cancelled sessions explicitly show read-only
    attendance summaries and hide attendance mutation controls; reopening restores
    those controls. No model/status migration.
23. **Success feedback:** reused existing status areas and refreshed records.
    Browser checked Student creation, Lead conversion, attendance save and Product
    update feedback, plus persistence of the Cohort edit. Clipboard feedback is new.
    Existing enrollment, consent, payment, evaluation fee, PRE/FINAL, Reward and
    completion success/refresh paths were retained rather than adding toast spam.
24. **Errors:** preserved meaningful backend detail. Network failures now say
    “Unable to reach Academy. Check your connection and try again.” Abort errors
    retain their cancellation semantics. No duplicated business-error dictionary.
25. **Responsive browser results:** all 16 requested pages were loaded at 390, 768,
    1024, 1280 and 1440px using disposable records. Two page-wide overflow defects at
    768px were fixed and rechecked. Final measured page width did not exceed the
    viewport. Mobile Product dialog and desktop lifecycle screenshots were inspected.
    Finance fixtures were sparse; this is functional breakpoint acceptance, not
    exhaustive long-data/pixel-perfect certification.
26. **Keyboard results:** verified Product dialog Tab/Shift+Tab containment, Escape,
    focus restoration; profile Enter/Escape/focus; Student creation; Lead conversion;
    attendance save/cancel/reopen; evaluation action reachability and sidebar context.
    Delayed Product and Cohort saves kept their dialogs open and close controls
    disabled. Admin 404 and return navigation were exercised. Native retirement
    confirmation stalled the browser automation; its completion was not claimed.
    Native date entry in the Cohort creation automation did not commit reliably;
    Cohort editing was exercised instead. These are explicit acceptance limitations.
27. **Backend tests:** full `pytest -q`: **230 passed**, 188.50s. Initial sandboxed
    attempt had temporary consent-file permission failures; the access-enabled full
    rerun passed. Existing dependency/UTC deprecation warnings remain. After adding
    session destination assertions, focused dashboard operations: **7 passed**.
28. **Frontend lint:** `npm run lint` passed with no reported findings.
29. **Frontend build:** `npm run build` passed. Final bundle: 409.48 kB JS / 111.84 kB
    gzip; 118.94 kB CSS / 18.06 kB gzip. Vite required subprocess access outside the
    sandbox. Node checks: auth expiry (1), return destination (2), existing attendance
    datetime (1) all passed, without introducing a frontend testing framework.
30. **Diff check:** `git diff --check` passed; new-file trailing whitespace checked.
31. **Git status:** intended source/tests/report edits remain uncommitted on
    `feature/admin-system-audit`. Disposable servers, database and fault controls
    are removed after acceptance. The pre-existing inaccessible root pytest cache
    is left untouched.
32. **Deferred P2:** no requested implementation finding intentionally left open.
    UTC financial semantics were chosen explicitly as the smallest safe approach.
    Browser coverage limits are listed above; no live gateway settlement, complete
    WCAG certification or exhaustive mutation matrix is claimed. Requested P3/Floor,
    subscription, receipt-only Reward, export, monitoring and architecture work stays
    deferred.
33. **Regression checks:** full backend tests cover Lead conversion, Student and
    enrollment creation, consent upload/retrieval, Academy course payment and gateway
    state, cohorts/sessions, attendance, evaluation fees, PRE/FINAL, Rewards, early/
    normal completion, Finance, Operations and auth. Focused browser checks supplement
    that suite as described above. Controlled 401 returned to Login with the expiry
    message, successful login returned to Payments, and deliberate logout showed no
    expiry warning. Simulated Finance 503 showed neither empty results nor stale
    pagination; Retry recovered. No business-rule regression was found. Tablet
    accessibility-text overflow and visible cancelled attendance controls were fixed.
34. **Readiness:** ready for Production Readiness review with the documented browser
    acceptance limitations. This is not deployment approval. No push or merge was
    performed, including no `dev → main` merge.

## Changed-file inventory

- `backend/app/api/routes/admin.py`
- `backend/tests/test_dashboard_operations.py`
- `docs/academy-v1-ux-polish-report.md`
- `frontend/src/api/client.js`
- `frontend/src/app/App.jsx`
- `frontend/src/auth/AuthContext.jsx`
- `frontend/src/auth/returnDestination.js`
- `frontend/src/components/Header/Header.jsx`
- `frontend/src/components/Layout/AdminLayout.jsx`
- `frontend/src/components/Modal.jsx`
- `frontend/src/components/Operations/SessionWorkspace.jsx`
- `frontend/src/components/Sidebar/Sidebar.jsx`
- `frontend/src/components/Students/StudentEnrollmentWorkspace.jsx`
- `frontend/src/index.css`
- `frontend/src/pages/admin/Cohorts.jsx`
- `frontend/src/pages/admin/Dashboard.jsx`
- `frontend/src/pages/admin/Enrollments.css`
- `frontend/src/pages/admin/Evaluations.jsx`
- `frontend/src/pages/admin/Finance.css`
- `frontend/src/pages/admin/FinanceOverview.jsx`
- `frontend/src/pages/admin/FinancePayments.jsx`
- `frontend/src/pages/admin/FinanceRewards.jsx`
- `frontend/src/pages/admin/FinanceSubscriptions.jsx`
- `frontend/src/pages/admin/Leads.jsx`
- `frontend/src/pages/admin/Products.jsx`
- `frontend/src/pages/admin/Sessions.jsx`
- `frontend/src/pages/admin/StudentDetails.jsx`
- `frontend/src/pages/admin/Students.jsx`
- `frontend/src/pages/auth/Login.jsx`
- `frontend/tests/authExpiry.test.mjs`
- `frontend/tests/returnDestination.test.mjs`
