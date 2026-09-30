> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# WOLVS Academy Admin V1 business acceptance

Date: 4 September 2026. Branch: `feature/admin-system-audit`, starting commit `7170c8f`.

## READY TO MERGE INTO DEV

The course, independent paid milestones, multiple Rewards, continued attendance,
sticky early eligibility, explicit completion and historical protections passed.
Two frontend defects discovered during acceptance were repaired and verified.
One non-blocking mobile keyboard defect remains: Escape does not dismiss the
navigation drawer. Its Close button and navigation links work. This is not a
production deployment authorization; deployment prerequisites remain separate.

No commit, push or merge was performed. No real money moved.

## Requested 50-point report

| # | Item | Classification and evidence |
| --- | --- | --- |
| 1 | Executive verdict | **READY TO MERGE INTO DEV.** No remaining release-blocking business defect found; one non-blocking keyboard issue disclosed below. |
| 2 | Environment used | **PASS.** Actual local PostgreSQL, FastAPI at `127.0.0.1:8001`, React/Vite at `localhost:5175`, browser automation with desktop/tablet/mobile viewports. Separate database `wolvs_acceptance_00479f6f7cb5455d`, separate private consent directory, synthetic Admin `v1-acceptance@example.com`. Gateway API credentials were empty; only a disposable webhook signing secret was used. Services were stopped after acceptance. |
| 3 | Initial database state/check | **PASS.** Captured every original table's row count and SHA-256 of sorted row JSON before setup. All 16 original table fingerprints matched before and after cleanup. Original counts are recorded below. The isolated database was bootstrapped to the current baseline. |
| 4 | Lead intake (A) | **PASS.** Public Lead API created a website-style intake; browser Leads search found it, drawer showed original message, New changed to Contacted. Converted was absent from ordinary status options. |
| 5 | Lead conversion (B) | **PASS.** Explicit browser confirmation created Student and Converted Lead without auto-enrollment. Student registry/detail navigation worked. Duplicate conversion and reversal were rejected with 409. |
| 6 | Product (C) | **PASS.** Browser created one-time Academy product, duration 3 months, price ₹30,000. Monthly Academy was not offered; invalid monthly/missing-duration API payloads returned 422. |
| 7 | Cohort (D) | **PASS.** July 1–October 1 continuing cohort and May 1–August 1 ended cohort provided opened milestones and course-end eligibility. Browser creation/summary/registry worked. Planned capacity 1 was informational; multiple enrollments were supported. |
| 8 | Enrollment (E) | **PASS.** Browser enrollment began Pending with ₹30,000 fee snapshot and correct Product/Cohort. Central registry showed all five fixtures and subsequent statuses. After Product retirement, new-enrollment selector offered no Academy product, Create was disabled, and API enrollment was rejected; historical enrollment still resolved. |
| 9 | Required consents (F) | **PASS WITH ACCEPTED V1 LIMITATION.** Three synthetic PDFs uploaded in browser; summary changed to Complete; replacement was unavailable and duplicate type returned 409. Authenticated document GET returned exact PDF bytes with private/no-store headers; unauthenticated GET returned 401. View opened a blob document tab. **Verification limit:** automation could not inspect that blob viewer's rendered page because the tool blocked blob navigation; no claim is made that the PDF rendering was visually inspected. |
| 10 | Course payment (G) | **PASS.** Browser manual Pending → Paid with reference activated enrollment; refresh preserved backend truth; no second collection control remained. Duplicate collection, replayed manual Paid and a deliberately injected second ordinary row's Paid transition were rejected. Finance showed the ₹30,000 course payment. The extra Pending row was a deliberate conflict fixture, not an application-created duplicate. |
| 11 | Gateway consent warning (H) | **PASS WITH ACCEPTED V1 LIMITATION.** A simulated existing gateway-link row received a correctly signed paid webhook before consents. Paid/consent warning persisted; replay returned already processed without another payment; repeat collection was blocked. Student workspace and Finance visibly displayed the warning. External Razorpay delivery/settlement was not exercised; no live keys or money were used. |
| 12 | Session (I) | **PASS.** Browser created the September 4, 10:00–11:00 Academy session; correct cohort, date, timing, status and registry/detail links appeared. Dashboard and Operations reflected it after navigation. |
| 13 | Attendance (J) | **PASS after fix.** Browser recorded Present at 10:05 India time, stored as `2026-09-04T04:35:00` UTC. Notes-only correction preserved that instant. Student history showed three Present records and 100% attendance. Acceptance exposed history displaying 04:35 as local time; the shared UTC parser now displays 10:05 correctly, verified in browser and regression coverage. |
| 14 | Cancelled session (K) | **PASS.** Browser cancellation confirmation explained read-only attendance; mutation controls disappeared. Stale create/correction returned 409. Reopening worked. Final cancellation excluded that session from today's operational totals while preserving its attendance history. |
| 15 | Evaluations registry (L) | **PASS.** Active Academy fixtures appeared with Student/Product/Cohort, status, opportunity, payment and completion information. Search/Apply/Reset worked. Manage Evaluation reached canonical lifecycle; desktop sidebar carried `aria-current="page"` for Evaluations. Floor catalog product was not offered as an Academy evaluation filter. |
| 16 | Month 1 fee (M) | **PASS.** Browser created separate ₹15,000 INR Pending evaluation fee and marked it Paid with reference. Duplicate milestone fee returned 409. Ordinary course-payment rows remained separate. |
| 17 | PRE (N) | **PASS.** Browser created, started and passed PRE. Duplicate PRE was rejected; premature FINAL returned 400. Evaluation confirmation supported Escape and keyboard confirmation. |
| 18 | FINAL (O) | **PASS.** After PRE passed, browser created, started and passed FINAL. Cycle result Passed enabled its Reward; enrollment stayed Active. |
| 19 | Reward #1 (P) | **PASS.** Browser created ₹50,000 student / ₹10,000 retained Reward; Finance showed Awaiting Receipt and linked back to lifecycle. Negative API amount returned 422; duplicate Reward returned 409. Disbursement confirmation explicitly recorded operational state without electronic transfer. Timestamps appeared; duplicate disbursement was blocked. Separate fixture proved an existing receipt timestamp was preserved. |
| 20 | Continue after success (Q) | **PASS.** After Reward #1 was Disbursed, primary remained Active and browser saved Present attendance in another session. Student history retained the note “Attending after successful Month 1 and Reward.” |
| 21 | Month 2 after success (R) | **PASS.** Browser created and paid its own ₹15,000 fee, started a new cycle with fresh PRE, then failed PRE. Month 1 remained Passed/Disbursed; Month 3 retained its independent October 1 opening. |
| 22 | Sticky early eligibility | **PASS.** Browser showed Active and Early Completion Available simultaneously after Month 2 failure. API lifecycle retained `early_completion_eligible=true`; after explicit completion it still preserved Month 1 success and Month 2 failure. |
| 23 | Skipped opportunity (S) | **PASS.** Separate Active enrollment used Month 2 directly through live API. Browser showed Month 1 “Earlier unused milestone,” Month 2 Paid with fresh PRE Not started, and no Retry terminology. Later used this fixture for a stale-result conflict check. |
| 24 | Multiple Rewards (T) | **PASS.** Separate enrollment completed three independent PRE/FINAL cycles through live API, each with its own fee and Reward. Browser lifecycle placed each Reward under its correct opportunity; Finance showed three separate entries for that Student. Two were Disbursed and the third Awaiting Receipt. Receipt from September 3 at 08:00 UTC survived a conflicting disbursement payload. |
| 25 | Explicit early completion (U) | **PASS.** On mobile, browser explained continued full-course attendance, unchanged full fee, no refund/proration/credit. Keyboard confirmation explained preserved history/no automatic Floor. Primary became Completed only after confirmation. Student, central Enrollments, Evaluations and Finance retained the completed records. No new lifecycle or consent actions remained. |
| 26 | Normal completion without success (V) | **PASS.** Ended-course fixture had no evaluation cycle or Reward, Early not eligible and Normal eligible. Browser Complete Academy succeeded; lifecycle became historical Completed without evaluation participation. |
| 27 | Completion after success/course end (W) | **PASS.** Ended-course fixture with three successes and early eligibility displayed one Complete Academy action, not competing Early and Normal buttons. Confirmation produced Completed. |
| 28 | Inactive lifecycle protections (X) | **PASS.** Completed enrollment rejected new evaluation fee/cycle (400), fee status, phase creation/status, Reward creation/disbursement and consent upload (409). Repeated completion and generic status reopen/complete bypass returned 409. Historical reads succeeded. The third, still-undisbursed Reward on the completed multiple-success fixture could not be disbursed by a stale request. |
| 29 | Dashboard (Y) | **PASS WITH ACCEPTED V1 LIMITATION.** Browser reconciled 5 Students, 0 active Leads after conversion, 2 Active enrollments, 5 Paid ordinary payments, 0 subscriptions and ₹2,40,000 revenue including 6 Paid evaluation fees. Open-attempt count matched the then-open PRE. Recent activity and operational notifications linked to relevant workspaces; notification navigation was exercised. Updates occur on navigation/refresh, not WebSockets. |
| 30 | Finance (Z) | **PASS.** Overview reconciled ₹1,50,000 course receipts + ₹90,000 evaluation fees, 5 Paid course rows, 1 deliberate Pending conflict row, 3 Disbursed Rewards and 0 subscriptions. Payments explicitly excluded evaluation fees. Rewards displayed four separate entries across two Students and working lifecycle links. Search/Reset worked; API receipt filter for September 3 returned exactly one Reward. UTC inclusive-day semantics were stated visibly; billing dates use India-local days. |
| 31 | Operations | **PASS.** Browser stated IST as-of time. After completing all three roster attendance entries and cancelling the separate cancellation session, Operations showed 2 sessions today, 1 Attendance Due, 1 Attendance Complete, and 1 date-active cohort. Cancelled session was excluded. Direct session navigation and correction controls remained usable. |
| 32 | Registry state coverage | **PASS.** Actual fixtures exposed unused/available, Pending fee, Paid fee, PRE progress, failure, success, Reward states and Completed historical records. A final mobile-created fee appeared as Pending in registry. Later failure did not change the primary's sticky lifecycle eligibility; completed registry correctly prioritized historical completion. |
| 33 | Direct URLs | **PASS.** Authenticated direct navigation loaded Student, Session, lifecycle, Evaluations and Rewards. Unauthenticated valid lifecycle URL redirected to Login, then returned to that same lifecycle after login. `/admin/does-not-exist` rendered Admin Page not found with Return to Dashboard. |
| 34 | Auth/session | **PASS after fix.** Login, profile keyboard access, Logout and protected-route redirect worked. Invalid/expired tokens returned 401. Temporarily deactivating only the disposable Admin tested browser invalid-session handling. Initial direct refresh omitted the expiry explanation; `/auth/me` now participates in matching-session expiry handling. Repeated browser check displayed “Your session expired. Please sign in again.” Login endpoints remain excluded and stale responses cannot clear a newer token. |
| 35 | Responsive | **PASS WITH ACCEPTED V1 LIMITATION.** Populated Student workspace, Session, Payments, Rewards, Evaluations and lifecycle were checked at desktop 1440×1000, tablet 768×1024 and mobile 390×844. Tablet/mobile screenshots and DOM checks found no page-level horizontal overflow (753/768 and 375/390 document/viewport widths). Mobile Finance/Evaluations became cards; keyboard focus reached their actions. Tablet wide registry tables scroll inside their panels. Viewport override was reset. |
| 36 | Keyboard | **FAIL — NON-BLOCKING.** Representative conversion, payment, session, evaluation, Reward and completion paths were keyboard exercised across the run. Dialog Escape/focus return and visible focus worked; Profile Escape/Logout worked. Hidden mobile sidebar controls were absent from the accessible navigation, and closing/navigating hid it. **Remaining defect:** pressing Escape inside the open mobile sidebar does not dismiss it or return focus to the menu opener. Its keyboard-accessible Close button and links provide a working exit. No business mutation is blocked. |
| 37 | API failures | **PASS.** Stopped only acceptance backend while navigating Finance Payments: useful connection error + Retry, no false empty state or infinite spinner. Restart + Retry restored six payment records. With PRE Pass confirmation open, API recorded Failed; stale browser confirmation was rejected, displayed the conflict message and refreshed to Failed. Invalid-session browser recovery passed after the fix. |
| 38 | Duplicate/concurrency | **PASS.** Live API rejected duplicate conversion, consent type, session/enrollment attendance, opportunity fee/cycle, phase and Reward. A deliberately injected second course obligation could not become Paid; webhook replay was idempotent. Full backend regression suite rechecked conflict protections. Actual PostgreSQL lock/concurrency verification from production readiness remains the separate concurrent-thread evidence; this simulation's duplicates were sequential/API-assisted. |
| 39 | Historical visibility | **PASS.** Shrinking the used three-month Product to one month returned 409; moving dates of a participating cohort returned 409. Retiring Product preserved lifecycle cycles/Rewards and central registry displayed Retired. Completed Student retained consent/payment/attendance history. |
| 40 | Floor isolation | **PASS.** Created only a Floor catalog fixture. Total enrollments remained five and every one referenced the Academy product after all success/completion paths. Floor was excluded from Academy enrollment choices/evaluation candidates. No Floor operation or auto-enrollment was introduced. |
| 41 | Cleanup | **PASS.** Stopped acceptance API/Vite; dropped only the guarded disposable database, verified absence, removed 12 stored synthetic consent PDFs plus source PDF. Original full-table fingerprints matched afterward. Ignored local evidence/scripts contain synthetic IDs and summaries, not a live fixture database. |
| 42 | Fixes made | **PASS.** (1) Student history parses offset-free API timestamps as UTC through the existing attendance helper; tests cover naive UTC, Z and explicit offset equivalence. (2) API session-expiry handling includes profile validation while excluding login/token endpoints; regression tests preserve matching-token/newer-session safeguards. No backend/schema/business model changes, features, redesign or Floor implementation. |
| 43 | Full backend tests | **PASS.** Final `pytest -q`: 268 passed. Known deprecation warnings remain; no failing test. |
| 44 | Frontend verification | **PASS.** Final `npm run lint`, `npm run build`, and `node --test tests/*.test.mjs` passed; 5 Node tests. Build used explicit non-live HTTPS API fixture `https://api.example.invalid/api/v1`. Initial Windows sandbox build/Node spawn EPERM was resolved by authorized worker execution. |
| 45 | Migration | **PASS.** Isolated and original PostgreSQL each reported `e12a4b6c8d90 (head)` for current and heads; one head. No migration added. |
| 46 | Diff check | **PASS.** `git diff --check` found no whitespace errors. Git emitted Windows LF/CRLF conversion notices only. |
| 47 | Git status | Five modified frontend source/test files plus this new report; branch remains `feature/admin-system-audit`. No commit, push or merge. Starting tree was clean. |
| 48 | Remaining V1 limitations | Single-instance private file storage; localStorage auth; manual payment reconciliation; basic logs; no real-time updates, recurring Academy or Floor. Tool-limited PDF visual inspection and simulated external gateway scope are disclosed separately above. Mobile sidebar Escape issue is a non-blocking defect, not silently treated as an accepted product limitation. |
| 49 | Production MUST-CONFIGURE | Real production environment/JWT/Admin secrets; PostgreSQL access and UTC convention; persistent private consent volume; paired encrypted DB/file backups and restore drill; HTTPS/domain/CORS/host/proxy/SPA fallback; auth rate limiting; monitoring/log rotation; supervised API/static frontend; genuine gateway configuration and delivery/reconciliation smoke check if enabled. See production-readiness runbook. |
| 50 | Final verdict | **READY TO MERGE INTO DEV.** Core locked Academy business and release-protection rules passed, two found defects are fixed and checked, fixtures cleaned and original data preserved. One non-blocking mobile drawer keyboard issue remains. Production deployment and actual merge were not performed. |

## Original database counts

| Table | Before = after |
| --- | ---: |
| academysession | 10 |
| adminuser | 1 |
| alembic_version | 1 |
| attendance | 8 |
| cohort | 4 |
| enrollment | 6 |
| evaluationattempt | 2 |
| evaluationcycle | 1 |
| evaluationretrypayment | 1 |
| lead | 1 |
| legalconsent | 13 |
| payment | 7 |
| product | 3 |
| reward | 0 |
| student | 5 |
| subscription | 0 |

Comparison included every row's sorted JSON SHA-256, not just counts. Test setup
changed only the database name in the development connection URL; the original
database was read for fingerprints, never used for acceptance mutations.

## Synthetic evidence identifiers (database now removed)

| Record | ID |
| --- | --- |
| Lead | `946c8ced-293a-45eb-9378-dd6a3be19eb9` |
| Primary Student | `13ff7605-9cb9-4d82-b89e-d37cf3d2bb92` |
| Academy Product | `805694c2-c10a-4e1c-bade-25e648827aa3` |
| Continuing Cohort | `cecca9e4-daab-43ea-8e80-5d33b596de17` |
| Ended Cohort | `ddc79718-2ab8-4886-bbcf-5ca036e5ec64` |
| Primary Enrollment | `59c0ff62-c6ad-43ba-a925-903855c7bf05` |
| Ordinary Paid Payment | `3fcc54b9-77b1-458f-8034-fff8bd148e28` |
| Attendance Session | `7eb95ed9-0f3e-48e5-b017-a360aca3d8f3` |
| Primary Attendance | `374e5358-10e1-41a4-9161-9fcbf8c67dfd` |
| Continue-after-success Session | `a10c714a-5d51-42ef-a173-aaa08b9a819b` |
| Cancelled Session | `00deaca3-2dd8-4bcc-9382-c61ea0ea6ed1` |
| Primary Month 1 fee | `042d9892-cd71-45b6-b8a7-3c16b8942286` |
| Primary Month 1 cycle | `e8abb230-1b78-4815-bfc2-595d47b88a05` |
| Primary Reward #1 | `24c99fd0-80a7-4a91-ae80-5cc82161c09e` |
| Primary Month 2 cycle | `73336992-1165-432a-8343-3609e4cb989d` |
| Skipped Enrollment | `580c033b-e46b-45b1-bc40-6a05b4780264` |
| Multiple-success Enrollment | `3f6af31d-2ba9-45e1-bfb5-5b75a1298357` |
| Multiple Reward 1 | `6d0e050a-5b88-441e-9d77-fe3934f91627` |
| Multiple Reward 2 | `a172b8fd-d72d-4fa3-af02-65ddff75d9a4` |
| Multiple Reward 3 | `d36bfead-df93-4a0a-a40b-8fa2e71f4fd2` |
| No-evaluation normal Enrollment | `eef2f844-8334-4072-b370-674f54b1e348` |
| Gateway-warning Enrollment | `d1762912-3e14-47f4-b56e-a9613fa02b85` |

The primary browser journey was performed against the live local services.
Secondary milestones and exceptional conflicts were API-assisted; direct database
fixture changes were limited to the pre-existing gateway-link simulation, the
deliberate conflicting course-payment row, an existing Reward receipt timestamp,
and temporary disposable-Admin invalidation. These are setup mechanisms, not
claimed Admin UI features. Harness errors from guessed enum/status values were
corrected without changing product behavior.

Deployment requirements and previously completed PostgreSQL concurrency evidence:
[Production readiness](academy-v1-production-readiness.md).
