# WOLVSTREET — Phase 2 Engineering State

**Status:** Engineering checkpoint (not a product specification)
**Checkpoint baseline:** `dev` at `118513d` (merge of PR #93, local SMTP catcher), 2026-10-08, plus the Issue #94 browser contract surface and the Issue #98 frontend lifecycle (through PR #102, `3dd00f9`) recorded below, plus the Academy OQ-4 acknowledgement contract agreed in Issue #106 and its backend (Slices A–C, through PR #112, `8c48d4d`), and the frontend registration journey (Slice D-a, PR #115, `800b20f`; Slice D-b, PR #116, `aed3dd3`; Slice D complete; close-out PR #117, `d914694`), plus the Academy admin console, Milestones B-1 to B-3 (PR #118, `73fa25f`; PR #119, `5b85b76`; PR #120, `9f4905b`; PR #121, `8aea2cb`), frontend only, plus the post-smoke-test work of 2026-10-12: the documentation checkpoint (PR #122, `59ab8f4`), the F-1 registration-bridge fix (PR #123, `cec009a`), the FQ-20 reversal recorded (PR #124, `9dc1a16`) and the WOLVSTREET Access screen with standalone WOLVSTREET ID creation (PR #125, `71ac443`), frontend and documentation only, then the work of 2026-10-12 to 2026-10-14 recorded at the M-1 reconciliation (Issue #145; decisions in Issue #144): the checkpoint after Access (PR #126, `b4111ef`), the F-2 and F-3 fixes (PR #127, `46072c9`; PR #128, `f0eafd8`), the account layer D-1 and D-2 (PR #131, `c1887a2`; PR #133, `26ba6fb`), password change G-1 (PR #135, `18b148d`), password reset G-2A and G-2B (PR #137, `fe2e2c0`; PR #139, `145be75`) and ADMIN identity suspend and restore G-3A and G-3B (PR #141, `70a5067`; PR #143, `d97940c`). **Current `dev`: `d97940c`, 2026-10-14.** Previous checkpoint: `71ac443` (PR #125, 2026-10-12). Earlier checkpoints: `e23dc0f` (PR #82, D-53 recorded), `527eea4` (PR #45, Task 06), `051c52d` (Task 09), Task 10 (PR #49)
**Alembic head:** `c4e7a19b2d63` (password reset tokens and the `PASSWORD_RESET` security-email purpose, G-2A). Active lineage: `67d220efa493` (V2 foundation baseline) → `36509b07b02c` → `15cfe65f434a` → `3ae223a8368d` → `38eeed05f0b0` → `643cc0a017ba` → `d27a193d68ca` → `fbf22b5d1b4c` → `5c8e2a7d4f19` → `1a3c9ef407e6` → `91f916993193` → `c4e7a19b2d63` (§6.1, §7.2)

> **Where WOLVSTREET v2 stands (2026-10-06).** v2 is a clean architectural
> reset; legacy implementation and documentation are **not** compatibility
> requirements, and old tests or documents that encode retired semantics may
> be rewritten or removed. Layer 1 authentication is governed by decisions
> **D-01 to D-53** in the
> [Layer 1 Authentication & Identity Architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md).
> The identity, credential, session, browser-authentication and
> password-change substrate is **IMPLEMENTED V2**, and so is slice 1 of the
> V2 Pending Identity Lifecycle (2026-10-07: registration with consent,
> registration restart with its abuse controls, the request-level
> registration limit, the durable verification-email intent and
> credential-bound verification, D-53) and slice 2 (the security-email worker
> with send-time tokens and the provider abstraction, following the agreed
> delivery processing protocol P-1 to P-15; no vendor adapter yet, so no email
> is sent outside the tests) and slice 3 (verification-email resend on the
> same abuse controls, with the D-48 bounded overlap materialised at an
> issuance's first token-hash commit; no migration) and slice 4 (D-17
> pending cleanup, removing an expired pending identity with its
> pending-phase consent; no migration). The browser/backend authentication
> contract is settled and its surface implemented (Issue #94: consent-version
> discovery, the `/auth/verify` link, stable error codes; no migration). The
> **frontend Layer 1 lifecycle** on the application host is implemented
> (Issue #98 slices A, C, B and D0), and so are the D-18 Academy
> event-registration destination and end-to-end return-intent resumption
> (Issue #106 Slice D-b; §7.2, §10). The Academy OQ-4
> participation-acknowledgement contract is agreed (Issue #106, Academy spec
> §9.9) and **implemented**: backend Slices A–C (discovery, event coverage,
> acknowledgement evidence and registration enforcement) and frontend Slices
> D-a (availability, discovery, version-keyed wording) and D-b (the
> destination, the Register action, the acknowledgement). An unversioned
> development draft of its wording is in §9.9.9, not legally reviewed, so
> production publishes no version and registration stays closed there. Development and test work may use the draft through the approved
> draft mode (a `draft-` policy identifier, development and test only;
> Academy spec §9.9.3). A production policy version, publication
> and live registration wait for legal review and Roshan's approval. A vendor adapter remains; its
> selection is deliberately deferred. Password recovery is separate and comes later. No D-54
> exists; a new decision is recorded only if a genuine architectural ambiguity
> appears (§9 rule 13).
>
> **Academy admin console (2026-10-11).** An ADMIN-only console on the
> application host is implemented (Issue #106 Milestones B-1 to B-3, frontend
> only, over the existing admin API): the event list, create and edit, sessions
> and event-zone time entry, the publish/cancel/complete lifecycle, and a
> read-only registration roster (§4). It does not cover attendance, hosts,
> resources, registration actions or reports. Release readiness, not
> operator visibility, is now the constraint (§10).
>
> **Access and WOLVSTREET ID (2026-10-12).** FQ-20 is reversed (Roshan,
> Issue #106): one global WOLVSTREET ID can be created without an event or
> environment, and it grants no participation. The application host's Access
> screen (`/auth/sign-in`, `/auth/register`) is implemented (PR #125): the one
> application surface on the C3 ink plane, a Sign in / Create WOLVSTREET ID
> switch, the four environments introduced without any rollout or
> availability state, and "WOLVSTREET ID" as the user-facing term. The event
> bridge and an event intent on `/auth/register` offer account routes only for
> an event that can be registered for now (F-1, PR #123). **Account creation
> stays closed in production:** no Terms/Privacy version is configured, so
> `GET /auth/registration-terms` answers 503 and the form is disabled. It
> opens only after the launch workstreams in §10 (the Terms/Privacy pages and
> a working verification email). Production launch work is on hold for budget,
> domain and hosting; engineering continues (§10).

> **Clean-slate amendment (Task 09).** WOLVSTREET is **pre-production** and **V2
> is authoritative**. Obsolete legacy business architecture may be removed
> completely, `Student` is **not** retained as a historical anchor, legacy
> migration compatibility is **not** required, and a **clean V2 migration
> baseline** is the intended strategy. See
> [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md).
> Where the Task 08 inventory
> ([WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md))
> left options open, it is superseded by those decisions. Future Academy/Lab
> engineering is designed from the V2 specifications, not from legacy schema
> constraints.

> **Clean-slate reset completed (Task 10).** The legacy Academy and Lab
> business systems, `Student`, the Academy → Lab coupling, legacy
> billing/subscription/consent/evaluation/reward code, `Lead` and
> `AdmissionAppointment` have been **removed** from the backend, the database
> and the admin frontend. The active Alembic lineage was reset to a single V2
> foundation baseline containing only `UserAccount`/`UserRole`. See §6.

---

## 1. Document purpose

This is the current **Phase 2 engineering-state checkpoint**. It lets an
engineer, or a future conversation, understand where WOLVSTREET Phase 2 stands
without relying on chat history.

It summarises and points to the authoritative documents. It does not replace
them, and it makes no new product or architecture decisions. Where this
document and an authoritative document disagree, the authoritative document
wins (§11) and this document should be corrected.

Update this document at meaningful architectural milestones: when a task
changes the domain model, a boundary, the source-of-truth hierarchy, or the
planned sequence, or when an open decision (§8) is resolved.

---

## 2. Current Phase 2 status

The architectural / product-specification foundation (Tasks 01–10) is
complete. Since then:

- the **V2 Academy domain** has been implemented in Phase 3 (Tasks 01–09:
  models, services, API, attendance audit, reporting; §4.1–§4.3);
- the **Layer 1 authentication architecture** was recorded (D-01 to D-53) and
  its identity, credential, session, browser-authentication and
  password-change substrate implemented (§7.2);
- the public frontend was reset to the C3 foundation (§6.4);
- the **Academy admin console** was built on it (Issue #106 Milestones B-1
  to B-3, frontend only; §4).

**No V2 Lab domain has been implemented.** Existing identities can sign in
on the application host. Academy event registration is implemented end to
end but closed in production:
- no participation-policy version is published (the wording awaits legal
  review), so no event reports registration open and no Register action is
  shown;
- no verification email can be delivered outside development and test (no
  vendor adapter) (§7.2).

| Task | Title | Status | Commit | Merge |
|---|---|---|---|---|
| 01 | Reproducible Database & Migration Baseline | **COMPLETED** | `cb4c72c` chore: establish reproducible postgres migration baseline | Committed directly on `dev` (no PR merge commit in history) |
| 02 | Unified Identity & Authentication Foundation | **COMPLETED** | `2ab7a6d` feat(auth): establish unified identity and authorization | PR #41 → `ab6dafb` |
| 03 | Unified Identity → Product Participant Boundary | **COMPLETED** | `36fa7cc` feat(identity): establish product participant boundary | PR #42 → `ca6d8d4` |
| 04 | Authorization & Domain Access Boundaries | **COMPLETED** | `2972c56` feat(auth): establish authorization boundaries | PR #43 → `54117bf` |
| 05 | Academy Product Specification | **COMPLETED** | `1d20aef` docs(academy): define Academy product specification | PR #44 → `44c25ee` |
| 06 | Lab Product Specification | **COMPLETED** | `338e45e` docs(lab): define Lab product specification; `daa6e22` docs(lab): clarify membership and product decision boundaries | PR #45 → `527eea4` |

Task 01 also added `docs/WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md` to the
repository.

Follow-on documentation tasks:

| Task | Title | Status | Reference |
|---|---|---|---|
| — | Phase 2 Engineering State checkpoint (this document) | **COMPLETED** | `4af8998`, PR #46 → `bf7e6bf` |
| 08 | Pre-Production Legacy Retirement Inventory | **COMPLETED** | `174aeb2`, PR #47 → `051c52d` |
| 09 | Clean-Slate Decisions + Source-of-Truth Alignment | **COMPLETED** | `17b5fb5`, PR #48 → `68bf5ad`; [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) |

Engineering tasks after the specification foundation:

| Task | Title | Status | Reference |
|---|---|---|---|
| 10 | Clean-Slate Schema Reset (legacy retirement + fresh V2 migration baseline) | **COMPLETED** | PR #49 → `16382b2`; §6 |
| Phase 3, 01–08 | V2 Academy domain: foundation, event/session services, registration services, attendance and resources, API, test hygiene, attendance audit, operational reporting | **COMPLETED** | PRs #52–#59; §4.1–§4.3 |
| Phase 3, 09 | Identity public account acquisition (`POST /auth/register`, `POST /auth/verify-email`) | **COMPLETED**, since reworked by the Layer 1 identity foundation and replaced by pending-lifecycle slice 1 | PR #60; §7.2 |

Layer 1 authentication tasks (canonical record:
[Layer 1 architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §13.1):

| Task | Title | Status | Reference |
|---|---|---|---|
| — | Layer 1 authentication architecture, D-01 to D-22 (D-29 and D-35 to D-39 recorded with 03A, D-40 to D-46 with 03B) | **LOCKED** | PR #73 → `4ff3991` |
| — | Layer 1 identity database foundation (four identity states, `MEMBER` retired, `legal_consent`; revision `38eeed05f0b0`) | **IMPLEMENTED V2** | PR #74 → `35c6595` |
| — | Credentials foundation (Argon2id, password policy, breached-password check) | **IMPLEMENTED V2** | PR #75 → `2c7452b` |
| 03A | Server-side sessions (revision `643cc0a017ba`) | **IMPLEMENTED V2** | PR #76 → `af1fccb` |
| 03B | Browser authentication cutover (cookie sessions, login/logout/me, login throttle, Origin + Fetch Metadata; JWT, CORS and bcrypt removed) | **IMPLEMENTED V2** | PR #77 → `a9c88ac`; [record](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md) |
| — | Transactional security email decisions D-47 to D-51 | **LOCKED** (not implemented) | PR #79 → `c868bdd` |
| — | Security email intent and token custody, D-52 | **LOCKED** (not implemented) | PR #80 → `9be0a2a` |
| 03C | Authenticated password change | **IMPLEMENTED V2** | PR #81 → `da402fb`; [record](WOLVSTREET_Layer1_Phase03C_Password_Change.md) |
| — | Pending-registration credential binding, D-53 | **LOCKED** (not implemented) | PR #82 → `e23dc0f` |
| 04 | V2 Pending Identity Lifecycle, slice 1: registration + consent, restart, verification-email intent, credential-bound verification (revision `fbf22b5d1b4c`) | **IMPLEMENTED V2** | §7.2 |
| — | Security-email delivery processing protocol (P-1 to P-15), discussion only | **AGREED** | PR #85; [protocol](WOLVSTREET_Security_Email_Delivery_Processing_Protocol_Discussion.md) |
| 05 | V2 Pending Identity Lifecycle, slice 2: security-email worker, provider abstraction, send-time tokens (revision `5c8e2a7d4f19`); no vendor adapter | **IMPLEMENTED V2** | §7.2 |
| 06 | V2 Pending Identity Lifecycle, slice 3: verification-email resend (`POST /auth/resend-verification`) and D-48 bounded overlap (no migration) | **IMPLEMENTED V2** | §7.2 |
| 07 | V2 Pending Identity Lifecycle, slice 4: D-17 pending cleanup (`delete_expired_pending_identities`; consent removed with the abandoned identity per the ratified D-17/D-20 clarification; no migration, no scheduler) | **IMPLEMENTED V2** | §7.2 |
| 08 | Layer 1 maintenance entrypoint (`python -m app.scripts.maintenance`): runs D-17 pending, D-38 session and login-throttle cleanup unchanged, bounded, with per-part complete/incomplete/failed status and a non-zero exit unless all complete; no scheduler, no migration (Issue #90 task A) | **IMPLEMENTED V2** | §7.2 |
| 09 | Local SMTP catcher provider for development and test (`services/security_email_local_smtp.py`): a real `SecurityEmailProvider` with stage-based classification and an overall time bound, refused at startup outside its envelope (explicit opt-in, `ENVIRONMENT` explicitly development/test, loopback host); no vendor adapter (Issue #90 task B) | **IMPLEMENTED V2** | §7.2 |
| 10 | Browser/backend authentication contract surface (Issue #94): `GET /auth/registration-terms` (fail-closed consent-version discovery), verification link `APP_ORIGIN/auth/verify#token=…`, stable `{code, message}` error codes with identical generic answers, request-validation errors without `input`/`ctx`, frontend API client reads `detail.code`; D-18 intent representation documented (Layer 1 §10); no migration | **IMPLEMENTED V2** | §7.2 |
| 11 | Frontend Layer 1 lifecycle, slice A (Issue #98): session foundation on the application host: `AppLayout` and `appUrl()` (`VITE_APP_ORIGIN`), the four-state `/auth/me` session view (`resolving` / `authenticated` / `anonymous` / `unavailable`) with bounded focus revalidation, the protected-route boundary, `/auth/sign-in`, sign-out claimed only on its 204, the minimal Layer 1 home `/account`; API client exposes `retryAfter` and 422 `fields`; Playwright/Chromium browser suite against the real API (trial CI job, not yet required); no backend change | **IMPLEMENTED V2** | §7.2 |
| 12 | Frontend Layer 1 lifecycle, slice C (Issue #98): the D-18 return-intent module (`frontend/src/intent/returnIntent.js`): one versioned `localStorage` record `{v: 1, kind, params, created_at}`, closed registry (`academy.event.register`, strict slug), deliberate-entry-only writes with the parameters stripped from the address bar, a fixed 60-minute lifetime, clearing on consumption, an invalid or expired read, cancellation and a proven sign-out; storage failures safe. `academy.event.register` has no destination yet, so sign-in leads to the Layer 1 home and keeps the intent; the public Register CTA is unchanged; **end-to-end resumption is deferred** to the participant destination | **IMPLEMENTED V2** (module; resumption deferred) | §7.2, Layer 1 §10 |
| 13 | Frontend Layer 1 lifecycle, slice B (Issue #98). `/auth/register`: the form is shown only with a valid `academy.event.register` intent, with a fallback otherwise (FQ-20, decided in Issue #106: contextual account creation, a presentation gate, not a backend boundary; reversed 2026-10-12, see §7.2); consent versions are discovered at runtime, fail closed, and are sent back exactly. `/auth/check-email`: ungated; user-triggered resend with a generic answer; the address is kept in page memory only. `/auth/verify#token=…`: the token is read from the fragment and removed at once; token and candidate password are required (D-53); no session is created. Errors map from stable codes, with `Retry-After` countdowns and no automatic retries. Browser journeys run through the backend's worker and local SMTP catcher provider. No backend change. Registration is unreachable from the public product; there is no production email vendor (D-22) and no participant destination | **IMPLEMENTED V2** (frontend; release dependencies remain) | §7.2, §10 |
| 14 | Frontend Layer 1 lifecycle, slice D0 (Issue #98, PR #102): a verification link opened on an already-open `/auth/verify` page replaces its route-owned state before the fragment is stripped (smoke-test finding F1); no backend change | **IMPLEMENTED V2** | §7.2 |
| — | Academy OQ-4 participation-acknowledgement contract (Issue #106): explicit event coverage (`academy_event.participation_policy`, `NULL` = not registrable), participant-only acknowledgement with no admin bypass, append-only `academy_registration_acknowledgement` evidence, no forced re-acknowledgement in V1, immutable version-keyed wording with frontend-first rollout. Implemented as specified: discovery (`GET /academy/participation-policy`), event coverage (revision `1a3c9ef407e6`), acknowledgement evidence and registration enforcement (revision `91f916993193`), and the frontend availability, wording and registration journey; the slices are the rows below | **IMPLEMENTED V2** (backend Slices A–C, PRs #110–#112; frontend Slices D-a and D-b, PRs #115 and #116). Production stays closed: the wording is an unversioned development draft (Academy spec §9.9.9), not legally reviewed, and no version is published | [Academy spec §9.9](WOLVS_Academy_Product_Specification.md) |
| — | OQ-4 Backend Slice A (Issue #106, PR #110): `ACADEMY_PARTICIPATION_POLICY_VERSION` (empty = unpublished; blank or padded refused; `draft-` only with `ENVIRONMENT` explicitly development/test) and `GET /academy/participation-policy` (`no-store`; 503 `academy_registration_unavailable` or the exact version); no migration | **IMPLEMENTED V2** | Academy spec §9.9.3–§9.9.4 |
| — | OQ-4 Backend Slice B (Issue #106): nullable `academy_event.participation_policy` (revision `1a3c9ef407e6`, no backfill), online-only invariant (service, `422 academy_invalid_event_settings`, plus a CHECK), admin create/edit field and public/admin responses. **Known temporary gap:** registration behaviour and `registration_open` are unchanged, and the registration endpoint stays callable whatever the coverage. This is not a security boundary; the registration-enforcement slice must close it in both the endpoint and `registration_open` | **IMPLEMENTED V2** (metadata; its interim gap closed by Slice C) | Academy spec §9.9.2 |
| — | OQ-4 Slice C (Issue #106): `academy_registration_acknowledgement` (revision `91f916993193`; FK with no ON DELETE; reuses `academyparticipationpolicy`; append-only by application convention). Registration requires a published version, a covered online event and the exact version (503 `academy_registration_unavailable` / 409 `academy_event_not_registrable` / 409 `academy_policy_version_mismatch`). It records one acknowledgement with a created or re-activated registration in the same transaction; a duplicate adds none. `registration_open` shares the event-level predicate; a version mismatch is request-time only. The service refuses admin-assisted registration (409 `academy_participant_acknowledgement_required`). **The Slice B interim gap is closed.** Frontend form, CTA and D-18 not implemented | **IMPLEMENTED V2** (backend) | Academy spec §9.9.4–§9.9.8 |
| — | Slice D-a (Issue #106, PR #115): one availability rule for the event page and listings ("closed" only after the window, "not available" for an uncovered event, a date only with a published policy); `GET /academy/participation-policy` client and hook (no-store, fail-closed, no automatic retries); exact-version wording module whose one draft identifier `draft-academy-participation` exists only in development builds; a production-bundle check after `vite build` | **IMPLEMENTED V2** (frontend) | Academy spec §9.9.3 |
| — | Slice D-b (Issue #106, PR #116): the D-18 event-registration destination `/my-academy/register/:slug` with end-to-end resumption; the public Register action as an intent-bearing entry, shown only while registration is open; the anonymous bridge; live re-reads of the event, policy and the caller's registrations; an unticked acknowledgement tied to the exact rendered version; outcomes and refusals by status and code; the cross-device and expired-intent fallback; FQ-20 recorded as contextual account creation (a presentation gate, not a backend boundary; reversed 2026-10-12). Browser journeys run in the draft mode (`e2e/backend.py`). Production stays closed: no published version | **IMPLEMENTED V2** (frontend) | §7.2; Academy spec §9.9 |
| — | Milestone B-1, Academy admin console (Issue #106): ADMIN-only `/admin` under `AppLayout` (exact `admin` role from `/auth/me`; STAFF/MENTOR inherit nothing; a neutral state for any other account with no admin API call; `/account` links the console for admins; no return intent). Event list with a status filter, create a draft, read-only detail, edit of draft/published events (slug and timezone fixed once published; online-only coverage; only changed fields sent; the registration window is not sent). Timezone choices always include `Asia/Kolkata` and `UTC` and never rewrite a stored zone. Refusals by status and code; no automatic retry. Uses the existing admin API only; no backend change. The e2e harness seeds an ADMIN and a STAFF account | **IMPLEMENTED V2** (frontend) | Issue #106 B-1 contract |
| — | Milestone B-2a, Academy admin sessions and event-zone time (Issue #106): the event page lists every session with its times in its entry zone (its own timezone, else the event's); add, edit and reschedule (only while scheduled), cancel with a reason (never the event) and complete a session, each confirmed inline and sent once. Times are entered as wall-clock in the named IANA zone and converted with `temporal-polyfill@1.0.5` (pinned; `temporal-spec` Apache-2.0, `temporal-utils` MIT): a DST gap is refused, an overlap needs an explicit choice, the browser's zone never takes part. The registration window is editable in the event zone, sent only when changed, with an explicit `null` to clear. The console is a lazy chunk; the production build check fails if the public entry carries it or the polyfill. No event lifecycle actions (B-2b); no backend change | **IMPLEMENTED V2** (frontend) | Issue #106 B-2 contract |
| — | Milestone B-2b, Academy event lifecycle (Issue #106): Publish (draft, at least one scheduled session), Cancel with a public reason (published; cascades to scheduled sessions only; registrations unchanged; no notification) and Mark completed (published, no scheduled session), each confirmed inline with its consequences and sent once; a lost answer is stated as an unknown outcome with a reload. Actions follow the page's one sessions read and are withheld while it loads or after it fails. The publish panel states registration's prerequisites from the event and a live, informational snapshot of `GET /academy/participation-policy`, never claiming registration opens; an unknown stored zone is warned about, not blocked. Cancelled and completed events are read-only. No backend change | **IMPLEMENTED V2** (frontend) | Issue #106 B-2b contract |
| — | Milestone B-3, Academy registration roster (Issue #106): a read-only Registrations section on the admin event page, in every event status, from the existing `GET /academy/admin/events/{id}/registrations` (its own read; loading, failure, empty and populated are distinct, and a failed read never looks empty; Refresh re-reads only the roster). Grouped Confirmed, Waitlisted, Cancelled: confirmed and cancelled in the response's order, the waitlist sorted by `waitlisted_at` then id (the service's FIFO order), with no positions. Each row: name, email, the current status with that status's time only, first registration, a suspension marker and the current policy acknowledgement (or that none is recorded). Never an ID or `cancellation_reason`; no row controls. **V1 trade-off:** the endpoint is unpaginated and every row is rendered, with no client-side paging; larger rosters need server pagination, a separate backend task. The e2e harness seeds a roster ADMIN, four participants and three events through the real services. No backend change | **IMPLEMENTED V2** (frontend) | Issue #106 B-3 contract |
| — | F-1 fix (Issue #106, PR #123), from the 2026-10-11 browser smoke test: the anonymous event-registration bridge and an `academy.event.register` intent on `/auth/register` offer sign-in or account creation only while the live event could be confirmed (`canConfirm`: published, `registration_open`, a place or a waitlist), the same rule as the public Register action and the destination; otherwise the event's state, "This event isn't available", a neutral loading state or a retry, and that event's held intent is dropped. The destination and the server still decide at registration. No backend change | **IMPLEMENTED V2** (frontend) | Issue #106 F-1 |
| — | WOLVSTREET Access screen and standalone WOLVSTREET ID (Issue #106, PR #125; FQ-20 reversed, PR #124): `AccessLayout` around `/auth/sign-in` and `/auth/register` on the C3 ink plane (the only application surface there; header included), a two-link switch with `aria-current`, the four environments with their public descriptions and no rollout or availability state; `/auth/register` creates an ID with no intent (an event intent adds the event context and keeps the F-1 gate); an intent-less ID leads to `/account` after verification and sign-in, with nothing registered; "WOLVSTREET ID" in user-facing copy; the application header shows "Back to WOLVSTREET" on the Access screen (`siteUrl()`, build-time `VITE_SITE_ORIGIN`) and a Sign in link elsewhere for signed-out visitors; public `/access` explains the participation journey and the principle (one ID; each environment owns its participation rules) without rollout state. Production account creation stays fail-closed (no Terms/Privacy version). No backend change | **IMPLEMENTED V2** (frontend) | UX spec §12.4; C3 foundation |
| — | D-1, the account layer (Issue #130, PR #131, `c1887a2`): "Your WOLVSTREET" on `/account`, the thin signed-in home: who is signed in and where they can go, the four environments as peers without rollout status, the admin console linked for the admin role only; not an aggregated dashboard | **IMPLEMENTED V2** (frontend) | `frontend/src/pages/app/Account.jsx` |
| — | D-2, Your Academy events (Issue #132, PR #133, `26ba6fb`): the server's upcoming group of Academy registrations on `/account`, from `GET /academy/me/registrations`; no cancel, join, resources or history | **IMPLEMENTED V2** (frontend) | `frontend/src/pages/app/Account.jsx` |
| G-1 | Self-service password change page (Issue #134, PR #135, `18b148d`): `/account/password` on `POST /auth/change-password` (D-29) | **IMPLEMENTED V2** (frontend) | `frontend/src/pages/app/ChangePassword.jsx`; [frontend/README.md](../frontend/README.md) |
| G-2A | Password reset backend (Issue #136, PR #137, `fe2e2c0`): `POST /auth/password-reset/request` (always 202) and `POST /auth/password-reset/complete` (every session revoked, none created), reset tokens and the worker's `PASSWORD_RESET` purpose (revision `c4e7a19b2d63`) | **IMPLEMENTED V2** | [identity-and-authentication.md](identity-and-authentication.md) *Password reset* |
| G-2B | Password reset frontend (Issue #138, PR #139, `145be75`): `/auth/forgot` (request page, sign-in entry) and `/auth/reset` (the reset link's consumer), with browser journeys against the real API and mailbox | **IMPLEMENTED V2** (frontend) | `frontend/src/pages/app/ForgotPassword.jsx`, `ResetPassword.jsx` |
| G-3A | ADMIN identity suspend and restore API (Issue #140, PR #141, `70a5067`): lookup by exact address, read, suspend, restore under `/admin/identities` (§7.2 *Lifecycle services*) | **IMPLEMENTED V2** | `backend/app/api/routes/identity_admin.py` |
| G-3B | ADMIN identity console screen (Issue #142, PR #143, `d97940c`): `/admin/identities`, exact-address lookup, suspend and restore with confirmations | **IMPLEMENTED V2** (frontend) | `frontend/src/pages/admin/AdminIdentities.jsx` |
| — | Smoke-test defects F-2 (roster secondary lines rendered as uppercase micro-caps, so the case-sensitive policy identifier is shown in capitals) and F-3 (closing an admin confirmation panel without acting drops keyboard focus to the page instead of returning it to its trigger): both approved by the Council as small, separate fixes in Issue #106; F-2 fixed in PR #127 (`46072c9`), F-3 in PR #128 (`f0eafd8`), frontend only | **CLOSED** | Issue #106 smoke report; PRs #127, #128 |
| — | **Known backend gap** (recorded in B-2a, not fixed): `POST /academy/admin/sessions/{id}/complete` (`complete_session`, `backend/app/services/academy_events.py`) does not check the time, so a scheduled session can be marked completed before its scheduled end. The admin UI warns and requires an explicit confirmation; that is not a server guarantee. Decided in Issue #144 (option (ii)): the backend will refuse completion before the session's `starts_at`; once it has started, staff complete it manually; nothing completes by time (OQ-10 stays open) | **DECIDED, not implemented** (planned for A-2) | Issue #106 B-2 contract §4; Issue #144 |
| **Next** | Decided in Issue #144 (2026-10-14; §10): **Layer 1 first.** Desk stays on hold under the existing guardrail; Lab, Floor and Mind stay deferred. Academy has two separate exit gates: **Gate F**, feature-complete for the agreed initial scope (a1–a7 and the `complete_session` guard above), and **Gate L**, operational launch readiness (§10.1). Passing Gate F is not launch readiness. Order: this reconciliation (M-1, Issue #145), then A-1 (participant a1–a4), then A-2 (admin a5–a7 and the guard), each separately scoped and authorized. Deferred from both gates: hosts and tags, participant directory, Academy-level participant suspension, cross-event reporting and summary screens, extra event-list pages, OQ-6 completion display, CSV export and roster pagination, Academy profile, STAFF operations (OQ-16), notifications (OQ-5), auto-completion (OQ-10) and walk-in registration. Scope and acceptance criteria: Issue #144 | **IN PROGRESS** (M-1) | §10; Issue #144 |
| — | Transactional email vendor adapter | **DEFERRED** (vendor selection) | §7.2 |

---

## 3. Architecture decisions currently established

These are **locked** unless changed by an explicit architecture decision. Detail
lives in the documents referenced.

| Decision | Source |
|---|---|
| Layer 1 authentication and identity: decisions **D-01 to D-53** are authoritative (sessions, credentials, lifecycle, verification, security email, pending-registration credential binding). Decision numbers are not a progress counter; there is no D-54. | [Layer 1 architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §14 |
| `UserAccount` is the single canonical WOLVSTREET identity: one person → one identity → many environment relationships. There are no Academy, Lab, Floor or Mind accounts. | Layer 1 D-01; [identity-and-authentication.md](identity-and-authentication.md) |
| Identity lifecycle states are `PENDING_VERIFICATION`, `ACTIVE`, `SUSPENDED`, `DEACTIVATED`; only `ACTIVE` may authenticate. | Layer 1 D-11, D-17, D-19 |
| Platform roles (`UserRole`: `STAFF`, `MENTOR`, `ADMIN`) are global operator roles, non-hierarchical, separate from product participation, and imply no product membership. An ordinary identity holds **no** role. The generic `MEMBER` role is retired. `ADMIN` authorises administrative operations (the ADMIN-only API, `get_current_admin`, checked by the server on every call; the Academy admin console, §4, is shown only to the exact `admin` role and is never an authorisation boundary). | Layer 1 D-15, D-19; [authorization-boundaries.md](authorization-boundaries.md) |
| Identity ≠ product membership ≠ authorisation. | [authorization-boundaries.md](authorization-boundaries.md), [identity-product-participant-boundary.md](identity-product-participant-boundary.md) |
| Academy participation is owned by the Academy domain. | [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md) §12, §21 |
| Lab membership is owned by the Lab domain, keyed to `user_id`, and independent of Academy. | [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md) §4, §9, §24 |
| There is no generic `ProductMembership` table and no `require_product_membership()` dependency. | [identity-product-participant-boundary.md](identity-product-participant-boundary.md), [authorization-boundaries.md](authorization-boundaries.md) |
| No new generic or product-specific platform role is introduced; product relationships are domain records. | Academy spec §4.2; Lab spec §7 |
| Domain access is enforced by each domain's own access module layered after authentication and role checks (Academy: the V2 `app/core/academy_access.py`, Phase 3, over `AcademyParticipant`; Lab: future. The legacy `Student`-based module was retired in Task 10). No policy engine or permission tables. | [authorization-boundaries.md](authorization-boundaries.md) |
| Academy and Lab are separate products with separate data, lifecycles and rules. | Product Architecture v2 §3, §8, §38 |
| Academy → Lab is an optional progression, not a dependency, entitlement or mandatory funnel. | Product Architecture v2 §7, §28, §40 |
| WOLVSTREET is pre-production; V2 is authoritative. Obsolete legacy Academy/Lab structures are **retired completely**: not preserved as history, no compatibility layer, no legacy migration compatibility. Valid shared infrastructure is retained. | [Clean-Slate Decisions](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) D1–D6; Product Architecture v2 §42 |
| `Student` is not a historical anchor and retires; the future Academy participant is `UserAccount → Academy-owned participant`. | Clean-Slate D4 |
| The active Alembic lineage is a fresh V2 baseline (`67d220efa493`, Task 10); Git history preserves the old files. | Clean-Slate D3 |
| Tests verify behaviour and architectural guarantees, not implementation counts. | Clean-Slate D11 |
| v2 Lab is a paid professional trader-development platform. It is **not** a signal, brokerage, prop-firm, payout, managed-account, copy-trading, guaranteed-income, or P&L/lifestyle product. | Product Architecture v2 §8–§9, §41; Lab spec §2.2 |

---

## 4. Academy state

**Authoritative document:** [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md).
This section is a summary; the specification governs Academy product behaviour.

- **Product:** the free, open, digital-first educational layer of WOLVSTREET.
- **Conceptual model:** Participants → Events → Sessions → Registrations →
  Attendance → Resources.
- **Participant direction:** a new Academy-owned participant record keyed by
  `user_id`, created on first registration. The legacy `Student` is **retired
  completely** and is not linked to or read by the v2 participant (Clean-Slate
  D4; OQ-13 resolved). The exact schema is decided by the Academy domain-design
  task.
- **Events and sessions:** events (open sessions, workshops, weekend and
  intensive bootcamps) with one or more sessions stored as UTC instants plus an
  IANA timezone.
- **Registrations:** event-level, free, capacity-aware, with a manual waitlist
  and idempotent duplicates.
- **Attendance:** recorded per session per registration.
- **Resources:** scoped to an event or session, `PUBLIC` or `REGISTRANTS`.
- **Operations:** ADMIN-only in V1. Hosts are display metadata only.
  **An Academy admin console exists** (Issue #106 Milestones B-1 to B-3,
  2026-10-11; this supersedes the 2026-10-10 "no admin console" correction).
  It is frontend only, over the existing ADMIN-only API under
  `/academy/admin`, at `/admin` on the application host:
  - **B-1:** the event list with a status filter, create a draft, the
    read-only event page, and edit of draft and published events;
  - **B-2a:** sessions (add, edit, reschedule, cancel, complete) with
    wall-clock time entry in the event's IANA zone, and the registration
    window;
  - **B-2b:** the event lifecycle (publish, cancel with a public reason,
    complete);
  - **B-3:** a read-only registration roster on the event page.

  **Not in the console:** registration actions (cancel, promote),
  attendance, resources, hosts, reports and STAFF operations. Those remain
  API only, and none is scheduled. The roster endpoint is unpaginated, an
  accepted V1 trade-off.
- **Important exclusions:** payments or fees of any kind; LMS or course
  engine; certificates or exams; gamification; notifications infrastructure;
  anything that creates, gates or feeds Lab membership.
- **Unresolved questions that matter for upcoming work:** registration terms
  acknowledgement (OQ-4). Its direction was set in Issue #98, and its
  **contract was agreed in Issue #106** (Academy spec §9.9). That contract
  covers explicit event coverage, participant-only acknowledgement (so
  admin-assisted registration is unavailable in V1), append-only evidence,
  and immutable version-keyed wording with frontend-first rollout. The
  wording, drafted by Roshan as product owner, and its review are pending.
  It is **implemented end to end**: backend Slices A–C and frontend Slices
  D-a and D-b (Issue #106). No production policy version is configured,
  so production registration stays closed. Also open: notifications
  (OQ-5) and STAFF operations (OQ-16).
  Account acquisition (OQ-1) is resolved at the architectural/identity level
  (§4.4), but self-service launch still needs the V2 Pending Identity
  Lifecycle's remaining work (§7.2: a vendor adapter), a published
  participation-policy version and
  the legal pages (Layer 1 C-21). The participant model (OQ-13) and the
  legacy paid-course cut-over (OQ-17) are resolved by the Clean-Slate Decisions.

### 4.1 Academy API (Phase 3 Task 05)

The V1 Academy HTTP surface is mounted under `/api/v1/academy` (tag
`academy`), over the Phase 3 Tasks 01–04 models and services:

| Router | Prefix | Guard | Surface |
|---|---|---|---|
| `routes/academy_public.py` | `/academy` | none | published / cancelled / completed events by slug, their sessions, `PUBLISHED`+`PUBLIC` resources; participation-policy discovery (`GET /academy/participation-policy`, 503 while no version is published; OQ-4, Academy spec §9.9.4) |
| `routes/academy_participant.py` | `/academy/me` | `get_current_user` | register (requires `participation_policy_version`, the exact published version; responses carry the registration's `acknowledgement`; §9.9.4), own registrations (upcoming / past / cancelled), own registration detail, cancel own registration, own attendance, event resources by access, session join details |
| `routes/academy_admin.py` | `/academy/admin` | `get_current_admin` | events, sessions, registrations (list / inspect / register a user, refused with 409 `academy_participant_acknowledgement_required` since OQ-4 Slice C / cancel / promote), attendance (record-or-correct, list, read), resources (create / edit / publish / archive / restore / list), reports (§4.3) |

- **Domain access:** `app/core/academy_access.py` answers Academy-only
  questions over `AcademyParticipant` (public visibility, ownership,
  `REGISTRANTS` resources, join details). No roles, Lab or Floor.
- **Services own the rules.** Task 05 added the missing event/session
  create/edit services (§7.4, §8.2–§8.4, BR-17, BR-25) and read helpers
  (`list_*`, `capacity_state`, `is_registration_open`). Handlers commit on
  success and roll back on failure (`app/api/academy_support.py`).
- **Errors:** `{"detail": {"code", "message"}}`; 404 for missing or not-owned
  records, 409 for state conflicts (`academy_event_full` for a full event
  without a waitlist), 422 for invalid values.
- **Response schemas** (`app/schemas/academy.py`) are split by audience; public
  and participant schemas cannot carry `join_url`, `join_instructions`, notes,
  counts, attendee data or actor ids.
- **[assumption]** A user with no participant record gets empty "My Academy"
  lists (the first registration creates the record, §19); records addressed
  by id are 404.
- **[assumption]** "My events" grouping: *cancelled* = the registration or
  the event is cancelled; *past* = the event is completed or its last session
  has ended; *upcoming* = the rest.
- **[assumption]** `REGISTRANTS` resources: CONFIRMED registrants, plus
  registrants who attended (ATTENDED/PARTIAL) and later cancelled — the OQ-12
  recommended default. Join details: CONFIRMED registrants, non-cancelled
  sessions only.
- **[assumption]** A published event keeps its display timezone (§7.4 does not
  list it as editable); `waitlist_enabled` stays editable with capacity.
- **[deferred]** Academy audit trail for reschedules (§8.4); event unpublish / draft deletion (§18.1); participant
  directory and suspension (§18.4); cross-event reporting (§18.7); hosts and tags; IANA
  timezone validation. Self-service launch still needs the OQ-1 follow-ups
  (§4.4, §7.2: the V2 Pending Identity Lifecycle).
- Participant routes authenticate through the Layer 1 session
  (`get_current_user` → `current_session`, cookie on the application host);
  admin routes through `get_current_admin` (ADMIN role).

### 4.2 Attendance correction audit (Phase 3 Task 07)

- `academy_session_attendance_audit` (revision `15cfe65f434a`) closes BR-30:
  `record_attendance` stages one append-only row per correction that changes
  status, method or notes (actor, time, `CORRECTED`, before/after values), in
  the same transaction as the update. The first recording and no-op
  re-recordings are not audited (Academy spec §10.2).
- Academy-owned and attendance-only: no generic audit log, no triggers. There
  is no audit API yet; `list_attendance_audit` is the service-level read for a
  future admin history view.

### 4.3 Operational reporting (Phase 3 Task 08)

- `app/services/academy_reporting.py` derives the per-event part of Academy
  spec §18.7 from current rows (BR-31): no migration, index, counter or stored
  report. Read-only; nothing is staged on the session.
- Admin-only reads under `/academy/admin`: `GET /events/{id}/registration-summary`
  (total / confirmed / waitlisted / cancelled; `remaining_capacity =
  max(capacity - confirmed, 0)`, null with `is_full` false for unlimited
  capacity), `GET /sessions/{id}/attendance-summary` (attended / partial /
  absent / recorded / not recorded over the event's CONFIRMED registrations)
  and `GET /events/{id}/operational-summary` (event identity, the registration
  summary and every session's attendance summary, in a fixed number of queries).
- Attendance kept by a registration that is no longer CONFIRMED (§10.4) is
  history, not counted. A cancelled session is reported with its status.
- **[deferred]** Rates and ratios (derivable from the counts), cross-event /
  date-range reporting and the admin reports UI (§18.7).

### 4.4 Identity acquisition for product workflows (Academy OQ-1)

- WOLVSTREET provides system-wide identity acquisition for authenticated
  product workflows. Public website navigation remains institution-first:
  there is no global `Sign Up | Log In` button pair; the public header has the
  quiet "Access" link. Account creation is contextual to actions that require
  identity (Product Architecture v2 §48.1) **and**, since FQ-20 was reversed
  (Issue #106, 2026-10-12), also available on its own from the Access
  screen, where it creates one global WOLVSTREET ID and grants no
  participation. Academy
  event registration is the first consumer. The Portal's location is
  **[open]** in Product Architecture v2; Layer 1 D-02/D-14 lock
  `app.wolvstreet.com` for the authenticated application (adoption pending,
  Layer 1 C-03).
- An identity-domain capability, not an Academy one. Registration creates a
  `PENDING_VERIFICATION` `UserAccount` holding **no role** and no Academy
  participant, Lab member or other product record. Only an `ACTIVE`, verified
  identity can sign in.
- Registration, registration restart and credential-bound verification
  implement Layer 1 D-06, D-17, D-20 and D-53 with the D-51/D-52 intent
  boundary (pending-lifecycle slice 1, §7.2), asynchronous delivery (slice
  2), resend with the D-48 overlap (slice 3) and pending cleanup (slice 4);
  a vendor adapter is still to come.
- *(Historical: Phase 3 Task 09 first created ACTIVE, unverified accounts
  holding `MEMBER`. Revision `38eeed05f0b0` replaced that model: four identity
  states, `MEMBER` retired.)*
- Academy self-service and standalone ID creation are **not**
  production-ready until a verification-email provider and the legal pages
  land (§10).
  [identity-and-authentication.md](identity-and-authentication.md) describes
  the implementation.
- **Frontend principle (for a later task):** `Academy → Register for Event →
  Authentication`, `Lab → Apply → Authentication`, `Floor → Access →
  Authentication`, not `Homepage → Sign Up / Log In`. The authenticated
  application at `app.wolvstreet.com` (Layer 1 D-02, D-14) will become the
  persistent user environment.

---

## 5. Lab state

**Authoritative document:** [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md).
This section is a summary; the specification governs Lab product behaviour.

- **Independent paid product.** ₹4,999/month is a commercial hypothesis, not a
  domain rule. Price must not be hard-coded into domain rules or schema.
- **Membership:** one Lab member record per `UserAccount`. Status is
  `PENDING` / `ACTIVE` / `LAPSED` / `SUSPENDED` / `ENDED`, with a separate end
  reason. Access requires `ACTIVE` status **and** a current immutable
  entitlement period. Cancellation takes effect at the end of the period;
  termination is immediate; rejoining reuses the same record.
- **Starting development:**
  - onboarding, with minimal required fields and an explicit list of data never
    to collect;
  - one instructor-reviewed baseline diagnostic, with no composite score;
  - a development profile built from append-only capability assessments over
    eight capability areas with qualitative levels.
- **Content and work:**
  - one curriculum of modules and lessons, with no prerequisite locking;
  - formative text/number practice with auto-marking;
  - instructor-reviewed assignments with numbered, immutable submission
    attempts.
  - Lesson progress, practice attempts, assignment submissions and milestones
    stay separate records.
- **Journal:** private by default, shared per entry, with no admin access to
  content and no currency P&L fields.
- **Calendar, cohorts, instructors:**
  - a Lab-owned calendar, separate from Academy events;
  - optional cohorts with membership history;
  - instructors are users with the `MENTOR` role plus a Lab instructor
    assignment;
  - feedback keeps its revision history.
- **Milestones:** demonstrated capability, never certificates, badges or
  eligibility for another product.
- **Development loop:** Learn → Understand → Practice → Apply → Review →
  Demonstrate, aimed at increasing member independence.
- **V1 excludes** live market data, simulation, paper trading, brokerage
  integration or execution, AI coaching, gamification and leaderboards.
- **Future practice progression** (chart exercises, historical scenarios,
  decision exercises in V2; trade simulation, paper trading, process analytics
  and intelligent development in V3+) is explicitly future work.
- **Legacy coupling:** the Lab-to-Academy dependency (Lab spec §24.1, §32;
  Inventory §6) was **removed** with the whole legacy Lab in Task 10
  (Clean-Slate D6). No code path computes Lab eligibility from Academy data.
  The V2 Lab is built fresh from its specification.

---

## 6. Clean-slate reset state (Task 10)

*(This section records the Task 10 reset as executed. Later additive
revisions and the Layer 1 work are in §2 and §7.2.)*

The legacy business systems that were **settled for retirement** (Clean-Slate
D1–D10) have been deleted, not migrated or preserved. Git history is the only
record. The component-level map remains the
[Legacy Retirement Inventory](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md).

### 6.1 Database and migrations

- **Active lineage at Task 10:** one revision, `67d220efa493` (V2 foundation
  baseline). It creates `useraccount`, `userrole` and the `accountstatus` /
  `identityrole` enum types, in the shape Task 02 established. Nothing else.
  It remains the root; later revisions are additive (header, §7.2).
- **Retired:** the 20-revision legacy lineage (`f38950098cb3` → `b8d3e6f1a2c5`)
  and `alembic/bootstrap_e12a4b6c8d90.sql` were removed from the working tree.
  A database carrying a legacy revision is refused and must be recreated.
- **Removed database objects:** the 23 legacy tables (`student`, `cohort`,
  `enrollment`, `product`, `academyenrollmentterm`, `academylifecycleevent`,
  `academysession`, `attendance`, `subscription`, `billingorder`,
  `membershipperiod`, `payment`, `legalconsent`, `consenttemplateversion`,
  `consentartifact`, `consentauditevent`, `consentartifactsecurityevent`,
  `evaluationcycle`, `evaluationattempt`, `evaluationretrypayment`, `reward`,
  `lead`, `admissionappointment`), their 27 legacy enum types, the 11
  PostgreSQL triggers and their 10 functions, and every legacy CHECK constraint,
  partial unique index and `*_admin_id` foreign key. None is created by the new
  baseline.
- **Verified clean lifecycle:** empty database → `alembic upgrade head` → only
  `alembic_version`, `useraccount`, `userrole`, two enum types, zero triggers,
  zero functions; the schema matches the SQLModel metadata; the application
  starts; health, readiness, login, `/auth/me` and role checks work. The local
  development database was dropped and recreated this way.
- **CI:** the *Backend PostgreSQL migrations* job runs
  `tests/test_postgres_migrations.py`, which now validates the V2 foundation
  (single-baseline lineage, models ↔ schema, enum labels, no orphaned
  triggers/functions/views/sequences, idempotent upgrade, clean downgrade,
  refusal of pre-populated and legacy-lineage databases, application smoke).

### 6.2 Removed code

| Area | Removed |
|---|---|
| Legacy Academy | `Student`, `Cohort`, `Enrollment`, `Product`, `AcademyEnrollmentTerm`, `AcademyLifecycleEvent`, `AcademySession`, `Attendance`; course-fee billing (`academy_billing`, `course_payment`); per-enrollment consent; lifecycle, operations and product-write policy services; their routes and schemas |
| `Student` identity bridge | `student.user_id`, `services/academy_participants.py`, `scripts/reconcile_student_identities.py`, `core/academy_access.py` |
| Legacy Lab and Academy → Lab coupling | `services/lab_eligibility.py`, `services/lab_membership.py`, `core/lab_policy.py`, `routes/lab_memberships.py`, `schemas/lab*.py`, `GET /students/{id}/lab-eligibility`, Lab branches of enrollment/consent/activation, `MembershipPeriod`, `Subscription` |
| Billing / payments | `BillingOrder`, `Payment`, `payments`/`gateway`/`subscriptions`/`finance` routes, `POST /webhooks/razorpay`, `core/razorpay_client.py`, the `razorpay` package and `RAZORPAY_*` settings (Clean-Slate D10) |
| Evaluation / reward | `EvaluationCycle`, `EvaluationAttempt`, `EvaluationRetryPayment`, `Reward`, evaluation/reward/legacy-archive routes, `core/evaluation_policy.py`, `core/legacy_retirement.py` |
| Document security | `consent_storage`, `document_security`, `pdf_security`, `malware_scanner`, `consent_security_reconciliation`, the `pypdf` package, `CONSENT_*`/`CLAMAV_*` settings, and the staging/production consent-storage startup requirement (Clean-Slate D9; used only by the retired consent workflow) |
| CRM | `Lead` (typed by the retiring `ProductType` enum, with Student-conversion semantics) and `AdmissionAppointment` with their routes, services, schemas and tests (Clean-Slate D7/D8). **Legacy Lead: retired.** A future neutral enquiry/Lead capability is **open** (not designed, no schema) |
| Other | in-memory `/waitlist`, legacy admin dashboard/operations endpoints, 12 legacy reconciliation/verification/seed scripts, `verify_payment_locks`, `backend/pytest_results.txt` |
| Admin frontend | every legacy admin page, component and API module; the admin console was left as a neutral shell (Dashboard placeholder, single sidebar entry). *(Superseded: the September 2026 frontend reset removed that shell too. A new V2 Academy admin console was built in Issue #106 Milestones B-1 to B-3; see §4.)* |
| Public frontend | the enquiry form's submission to `POST /leads`; the enquiry sections now point to the WOLVSTREET mailbox as a **temporary contact fallback, not a V2 Lead implementation**. Public positioning copy is otherwise unchanged (see §6.4) |

### 6.3 Retained foundation

*(Snapshot at Task 10. Since superseded in part by the Layer 1 work, §7.2:
`IdentityRole` is now STAFF, MENTOR, ADMIN with `MEMBER` retired, and
`AccountStatus` has the four Layer 1 states (revision `38eeed05f0b0`);
`core/security.py`, JWT, `POST /auth/token` and CORS were removed in Phase
03B.)*

`UserAccount`, `UserRole`, `AccountStatus`, `IdentityRole` (MEMBER, STAFF,
MENTOR, ADMIN — unchanged at the time); `core/config.py` (deployment validation),
`core/deps.py`, `core/security.py`, `core/time.py`; `services/identity.py`;
`routes/auth.py`, `routes/health.py`; the `main.py` app factory, CORS,
trusted-host and safe-error middleware; Alembic `env.py`;
`scripts/bootstrap_database.py`, `scripts/create_admin.py`,
`scripts/verify_database_bootstrap.py`; the CI workflow; the admin/public
frontend shells, auth primitives and design system.

Mounted API (at Task 10): `/`, `/health`, `/ready`, `POST /auth/login`, `POST /auth/token`,
`GET /auth/me` (public registration and email verification were added later, §4.4). Backend tests cover identity, authentication, account status,
roles, authorisation layering and import boundaries, configuration, readiness,
safe errors, CORS, the UTC clock contract and the PostgreSQL migration lineage.
Count-based route assertions were replaced by structural guards (D11).

### 6.4 Intentionally not implemented / still outstanding

- **Not implemented at Task 10 (by design):** Academy V2 (participants, events, sessions,
  registrations, attendance, resources — since implemented in Phase 3, §4.1–§4.3), Lab V2 (members, billing, curriculum,
  practice, …), any payment provider, any enquiry/lead capture, any document
  upload pipeline, any admin screen for V2 domains (Academy admin screens since built, Issue #106 B-1 to B-3, §4).
- **Public content:** *(resolved by the September 2026 frontend reset.)* The
  legacy public pages, login and admin console were removed and replaced by the
  C3 frontend foundation, whose working copy follows v2 (free Academy, Lab by
  enquiry, Desk internal). Approved public copy still needs product and legal
  review (Lab LOQ-28).
- **Legacy documentation:** *(resolved 2026-09-30.)* Legacy docs describing
  deleted code were moved to [docs/archive/](archive/README.md), each marked
  RETIRED, and five with no historical value were removed.
- **Local untracked data:** git-ignored local files (`backend/storage/`,
  `backend/*.db`, `*.sqlite`) are legacy test artifacts and can be deleted
  locally; nothing depends on them.

## 7. Completed engineering foundation

### 7.1 Phase 2 Tasks 01–04

| Task | What was established |
|---|---|
| 01 | Alembic is the schema authority. An empty PostgreSQL database is built by `alembic upgrade head` alone. Bootstrap/verification scripts were updated. `tests/test_postgres_migrations.py` was added. The GitHub Actions workflow `.github/workflows/backend-tests.yml` was added with two jobs, SQLite pytest and PostgreSQL migrations, running on pushes to `dev`/`main` and on PRs targeting them. (The legacy root `f38950098cb3` it hardened was replaced by the V2 baseline in Task 10.) See [database-provisioning.md](database-provisioning.md). |
| 02 | Migration `a3f1c9e7b2d4` renamed `adminuser` → `useraccount` in place, replaced `is_active` with `status` (`ACTIVE`/`DISABLED`), lower-cased emails with a CHECK, and added `userrole` (ADMIN granted to pre-existing accounts). JWT (HS256, `sub` + `exp`) is issued via `/auth/login` and `/auth/token`, with `/auth/me`. Status and roles are re-read on every request. There is no public registration; accounts are provisioned by `create_admin` / `services/identity.py`. **LEGACY / RETIRED in part:** JWT, `/auth/token`, `ACTIVE`/`DISABLED` and `MEMBER` were replaced by the Layer 1 work (§7.2); the `useraccount`/`userrole` tables stand. See [identity-and-authentication.md](identity-and-authentication.md). |
| 03 | Established the rule that product participation is owned by each product domain and keyed by `user_id`, with no `ProductMembership`. Its `Student`-based mechanism (`student.user_id`, backfill, `academy_participants.py`, `reconcile_student_identities`) was retired in Task 10; the rule stands, and Phase 3 rebuilt it on the V2 `AcademyParticipant`. See [identity-product-participant-boundary.md](identity-product-participant-boundary.md). |
| 04 | Request layering: authentication → platform role → domain participation → resource rules. It added `require_any_role`, `require_role`, `get_current_admin` and a legacy Academy access module (retired in Task 10; the layering pattern stands). Tests cover 401/403 semantics, route-guard inventory and import boundaries (the identity layer imports no product module). No schema change. See [authorization-boundaries.md](authorization-boundaries.md). |

Known foundation debt (Task 04, updated in Task 10 and after Phase 03C):

- *(resolved in Phase 03A/03B: sessions are server-side and individually
  revocable; JWT was removed)*;
- STAFF operations must be opted into route by route;
- any future public write route (e.g. a V2 enquiry capture) needs rate
  limiting designed with it. Login, password change, registration and
  email verification are throttled (§7.2).

(The public `POST /leads` / `POST /waitlist` routes and the legacy `*_admin_id`
audit columns no longer exist.)

CI status of individual runs is not recorded in Git history and is not asserted
here. The workflow above is the required gate.

### 7.2 Layer 1 identity and authentication

**Authoritative:** [Layer 1 Authentication & Identity Architecture](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md)
(decisions D-01 to D-53; its §13.1 maps current vs target). The
implementation is described in
[identity-and-authentication.md](identity-and-authentication.md). This
subsection only summarises.

**IMPLEMENTED V2** (in code and tests on `dev`):

| Area | State | Decisions |
|---|---|---|
| Identity foundation | `UserAccount` (identity + `full_name` profile), four lifecycle states, `email_verified_at`, `legal_consent` table; revision `38eeed05f0b0` | D-01, D-11, D-13, D-19, D-20 |
| Roles | `UserRole` holds STAFF, MENTOR, ADMIN only; an ordinary identity holds none; `MEMBER` retired; ADMIN grant/removal revokes sessions under the identity row lock | D-15, D-19, D-36 |
| Credentials | Argon2id only (bcrypt removed); 12–128 characters, no composition rules; local blocklist and contextual checks; k-anonymity breached-password check, fail-open | D-08, D-21, D-42 |
| Sessions | Server-side `auth_session`, hashed tokens, 30-day idle / 90-day absolute (ADMIN 12-hour idle), throttled renewal, revocation, bounded cleanup functions, run by the maintenance entrypoint (no scheduler yet) | D-04, D-05, D-15, D-16, D-35 to D-39 |
| Browser authentication | `__Host-wolvstreet_session` cookie on the application host only; `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`; no JWT, bearer token or CORS | D-04, D-40, D-43 |
| Login throttling | Independent committed counters before Argon2id; per client IP + identifier and per client IP | D-41 |
| Request security | Origin + Fetch Metadata guard on unsafe requests, including login | D-44 |
| Pending login | Correct password on a pending identity → `403 email_verification_required`, no session | D-45 |
| Password change | `POST /auth/change-password`: current password verified, all sessions revoked, one new session for the changing browser, throttled per identity | D-10, D-29 |
| Session concurrency | `UserAccount` row as serialization anchor; session creation re-checks state and credential hash under `FOR SHARE`; no lock held during hashing; PostgreSQL race tests in CI | D-36, D-39 |
| Lifecycle services | `suspend_identity`, `deactivate_identity`, `restore_identity`. ADMIN-only API for suspend and restore (G-3A, Issue #140): `POST /admin/identities/lookup` (exact address), `GET /admin/identities/{id}`, `POST /admin/identities/{id}/suspend` and `/restore`; self-targets and identities holding ADMIN refused (409); the actor and its request session re-checked under its row lock, both rows locked in ascending id order; post-commit log line with ids and states only. Console screen `/admin/identities` (G-3B, Issue #142): exact-address lookup, suspend and restore with confirmations; no listing or partial search. No deactivation route, no durable audit trail | D-11, D-19; Issues #140, #142 |
| Registration (slice 1) | `POST /auth/register`: fields + accepted Terms/Privacy versions (must match the configured published versions); candidate password screened and Argon2id-hashed before one short transaction on the identity row; identity change + two `legal_consent` rows + one verification-email intent commit together; generic 202 for new, restarted and unchanged; no token, email or session | D-06, D-08, D-17, D-20, D-21, D-51, D-52.1 |
| Registration restart (slice 1) | Registration for a `PENDING_VERIFICATION` address replaces the candidate credential (`hashed_password`) and name, deletes unconsumed tokens, cancels unsent verification intents and commits a new intent, atomically; `created_at` (7-day pending deadline) unchanged; any other state is left unchanged. Gated first, under the identity lock, by the D-49 cooldown and the D-50/D-52.5 rolling budget of committed verification intents (all states count); a refused restart changes nothing. Registration requests are limited per client IP before any Argon2id work | D-17, D-49, D-50, D-52.2, D-52.5, D-53 |
| Verification-email intent (slice 1) | `security_email_intent` outbox rows (purpose, state PENDING/SENT/FAILED/CANCELLED, send deadline, attempt scheduling, failure class); at most one unsent per identity and purpose; no token, URL, body, recipient or credential; tokens now belong to an intent (`intent_id`); revision `fbf22b5d1b4c` | D-51, D-52.2, D-52.3, D-52.4, D-52.6 |
| Security-email worker (slice 2) | `services/security_email_worker.py`, per the agreed delivery protocol (P-1 to P-15). T1 runs under `UserAccount FOR UPDATE`, then the intent `FOR UPDATE`: it re-checks validity (pending state, D-20 consent, deadline, attempt limit), claims with `attempt_count + 1` (the fence) and a lease in `next_attempt_at`, inserts one send-time token digest bound to the intent, and commits. The provider is called only after a confirmed commit, with nothing open or locked. T2 is conditional on `PENDING`: `SENT` is unfenced, while retry/backoff and `FAILED` are fenced. No resurrection; a deadline with 0 attempts → `CANCELLED`, otherwise `FAILED/RETRIES_EXHAUSTED`. Crash recovery comes from lease expiry; a retry is a fresh token of the same issuance. Partial index `ix_security_email_intent_due`; revision `5c8e2a7d4f19`. PostgreSQL race tests cover the crash, fence, cancellation-in-flight and concurrent-worker cases | D-36, D-49, D-51, D-52.1 to D-52.4, D-52.6, D-53 |
| Provider abstraction (slice 2) | `services/security_email_delivery.py`: in-memory message; four outcomes (ACCEPTED, RETRYABLE, PERMANENT — including invalid configuration — and UNKNOWN); secret-free reason codes; idempotency not used. **No vendor adapter**: outside development and test, `python -m app.scripts.security_email_worker` refuses to start. Local SMTP catcher provider for development and test only (`services/security_email_local_smtp.py`, Issue #90 task B): explicit opt-in, `ENVIRONMENT` explicitly development/test, loopback host, refused at startup otherwise | D-22, D-51, D-52.4, D-52.7 |
| Credential-bound verification (slice 1) | `POST /auth/verify-email {token, password}`: attempt throttled per client IP first; Argon2id with nothing open; then `UserAccount` `FOR UPDATE`, state and credential re-checked, token re-checked and consumed, identity activated (only with recorded D-20 consent), other tokens and unsent intents invalidated; no session; PostgreSQL race tests for registration, restart and verification | D-18, D-36, D-39, D-41, D-53 |

| Verification-email resend (slice 3) | `POST /auth/resend-verification {email}`: unauthenticated, no password, no session; one generic 202 for every address and outcome; counted per client IP first (429 + `Retry-After`). Under the identity lock: no pending identity with recorded consent → nothing; an unsent intent that can still send (waiting, in backoff, or under a live lease even past its deadline) → merge, nothing changes; else the shared cooldown/budget gate decides, and an exhausted unsent intent (the worker's P-12 boundary) is finished as P-12 classifies it before the new intent (new issuance, one budget unit) is committed. PostgreSQL race tests against resend, T1, T2, verification and restart | D-48 to D-50, D-52, D-53 |
| D-48 bounded overlap (slice 3) | One verification intent = one issuance; it materialises in the worker T1 that commits its first token (`attempt_count` 0 → 1), and only that T1 caps the identity's other issuances' unconsumed tokens at `LEAST(expires_at, now + EMAIL_VERIFICATION_TOKEN_OVERLAP_SECONDS)` (600 s). Intent commit, provider acceptance and retries never shorten a token; a restart deletes them instead (D-53) | D-48, D-49, D-52.3, D-52.4, D-53 |
| Pending cleanup (slice 4) | `delete_expired_pending_identities` (`services/identity.py`): bounded pass, candidates oldest first as a hint, one transaction per identity: `UserAccount` `FOR UPDATE SKIP LOCKED`, `now` read after the lock, re-check `PENDING_VERIFICATION`, unverified and `now` ≥ `created_at` + 7 days; delete its `legal_consent` and `userrole` rows and the identity; intents, tokens and sessions cascade. Restart, resend and the worker never move `created_at`. A failing identity rolls back alone. Run by the maintenance entrypoint (`app/scripts/maintenance.py`, Issue #90 task A); no scheduler (correctness does not depend on invocation). No migration |
| Browser contract surface (Issue #94) | `GET /auth/registration-terms`: exactly the published Terms/Privacy versions, `no-store`, `503 registration_unavailable` while either is unpublished. Verification link `APP_ORIGIN/auth/verify#token=…` (a frontend route; `/auth/reset` reserved). Every deliberate error is `{"detail": {"code", "message"}}` (`app/core/api_errors.py`): `verification_failed`, `invalid_credentials`, `authentication_required`, `forbidden`, `internal_error`, the input-only 422 codes and the existing codes; generic answers byte-identical across causes. Request-validation 422s keep FastAPI's list without `input`/`ctx`. The frontend client reads `detail.code`. No migration | D-07, D-18, D-20, D-45 |

**LOCKED, NOT YET IMPLEMENTED** (remaining work of the pending lifecycle):

- **publication of the Academy participation policy.** The D-18
  event-registration destination and end-to-end resumption are implemented
  (Issue #106 Slice D-b; [identity-and-authentication.md](identity-and-authentication.md),
  *Frontend lifecycle*), but production publishes no version until the
  §9.9.9 wording is legally reviewed and approved, so registration stays
  closed there;
- a **provider adapter** for the transactional email vendor (D-22; vendor
  selection deliberately deferred). Until it exists **no verification email
  is sent** outside development and test (Layer 1 C-20), although the
  worker, the abstraction and send-time tokens are implemented (slice 2).
  The operational provider-configuration breaker and alerting are deferred
  with it.

**LOCKED TARGET.** The pending-registration lifecycle is governed by D-06
(registration fields), D-17 (pending ownership, 7-day cleanup), D-20 (legal
consent) and D-47 to D-53, with D-53 as the latest locked clarification
(Layer 1 §5.2, §6.1, §6.2, §6.8–§6.10). Exact API schemas, database schema,
lock ordering, email provider, templates, worker implementation and throttle
numbers remain implementation detail unless a decision already constrains
them.

**V2 Pending Identity Lifecycle.** Every item below is already constrained
by a locked decision; the Slice column records which slice implemented it:

| Item | Constrained by | Slice |
|---|---|---|
| Registration (fields, password policy, generic responses, consent record) | D-06, D-08, D-17, D-20, D-21 | **Done (1)** |
| Candidate credential binding on the pending identity | D-53 | **Done (1)** |
| Registration restart (atomic replacement, proof invalidation, new intent, no lifetime extension) | D-17, D-52.2, D-53 | **Done (1)** |
| Restart abuse controls (cooldown, committed-intent budget, request-level limit) | D-49, D-50, D-52.5, D-53 | **Done (1)** |
| Verification-email intent (durable, committed with identity state) | D-51, D-52.1, D-52.2, D-52.6 | **Done (1)** |
| Email proof (link token in the URL fragment, hashed, single-use, 30-minute lifetime, bounded overlap) | D-07, D-18, D-48, D-49, D-52.3, D-53 | Token model reshaped (1); **send-time generation done (2)**; **overlap done (3)** |
| Credential-proven activation (token + current candidate credential, under the identity anchor, no session) | D-18, D-36, D-39, D-41, D-53 | **Done (1)** |
| Resend endpoint and flow (not restart; reuses the implemented cooldown and committed-intent budget) | D-48, D-49, D-50, D-52.5, D-53 | **Done (3)** |
| Pending cleanup after 7 days (pending-phase consent removed with the identity) | D-17, D-20 (clarified), D-52.6, D-53 | **Done (4)** |
| Asynchronous security-email delivery (worker, provider abstraction) | D-22, D-47, D-51, D-52 | **Done (2)**, except a vendor adapter (outbox table done in 1) |

The email vendor is not locked (D-22). Public registration also needs the
Terms and Privacy pages (Layer 1 C-21, launch blocker).

**DEFERRED / SEPARATE** (not part of the next seam):

- ~~**Password recovery (reset).**~~ **Done**: the backend (G-2A, PR #137)
  and the `/auth/forgot` and `/auth/reset` pages (G-2B, PR #139), on the
  D-51/D-52 email substrate (D-10, Layer 1 §6.5). Outside development and
  test no reset email is delivered until a vendor adapter exists (D-22).
- **MFA, passkeys, social/federated login, magic-link and email-OTP login,
  username and phone** — DEFERRED (Layer 1 §12.1).
- **Layer 2+ identity redesign** — out of scope; Layer 1 is the identity.
- **Infrastructure for sophistication alone** — no Redis, Kafka, RabbitMQ or
  event bus; the outbox is PostgreSQL-backed (D-04, D-51, Layer 1 §12.1).
- A deactivation route, admin-on-admin lifecycle actions, session-management
  UI and email change are not part of the next seam. ADMIN suspend and
  restore exist (*Lifecycle services* above; G-3A and G-3B in §2).
- **Open follow-ups, no decision implied** (recorded from the Issue #144
  audit):
  - no durable identity audit trail: an ADMIN suspend or restore writes an
    application log line only (`backend/app/api/routes/identity_admin.py`,
    module docstring);
  - no MFA for ADMIN (MFA is deferred, Layer 1 §12.1);
  - no sign-out-everywhere endpoint: the `SIGN_OUT_ALL` revocation reason
    exists (`backend/app/models/enums.py`) but no route uses it.
- **Recorded design, not an open item:** the breached-password check fails
  open by design (`backend/app/services/credentials/breach.py`). If the
  provider cannot be reached, the local password policy still applies and the
  password is accepted, so during a provider outage a password that appears
  in breach lists is not screened.

**Frontend.** The frontend authentication lifecycle (registration,
verification page, sign-in, account screens) follows the backend lifecycle
semantics and must not become their source of truth. The browser contract it
builds on is settled (Issue #94): routes and hosts in Layer 1 §6.2 and §3.2,
the D-18 intent representation in Layer 1 §10, consent discovery and the
error codes in [identity-and-authentication.md](identity-and-authentication.md).
It is the current seam (§10), in slices agreed in Issue #98 (A → C → B).
Slice A is implemented: sign-in, `/auth/me`, sign-out and the protected-route
boundary on the application host, and the public Access page now offers
sign-in to existing identities while stating that event registration, and so
account creation, is not yet open (FQ-20 was then open; Issue #106 decided
it). Slice C is implemented: the D-18 intent module, wired to deliberate
entry, sign-in and sign-out (its destination came with Issue #106 Slice D-b).
Slice B is implemented:
- registration gated on a valid intent, with runtime consent discovery;
- check-email, with resend only when the person asks;
- verification with the token and the password, creating no session.

Slice D0 is implemented (PR #102). It is a fix for the smoke-test finding
F1: a verification link opened in a tab already on `/auth/verify` replaces
that page's state instead of being dropped.

Issue #106 Slices D-a and D-b complete the journey: the event page's
Register action (shown only while registration is open) enters the
destination `/my-academy/register/:slug`, which bridges anonymous visitors to
sign-in or account creation and registers only on an explicit acknowledgement
of the exact published version. The F-1 fix (PR #123) offers that bridge,
and an event intent on `/auth/register`, only for an event that can be
registered for now.

FQ-20 was first decided as no standalone signup (contextual account
creation, a presentation gate, not a backend boundary) and then **reversed on
2026-10-12** (Issue #106): one global WOLVSTREET ID may be created without an
event or environment. It is **implemented** (PR #125): the Access screen
pairs Sign in with Create WOLVSTREET ID, `/auth/register` works with no
intent, and an intent-less ID leads to `/account` after verification and
sign-in, with nothing registered. No backend change was needed.

Production remains closed in two separate ways:
- **Event registration:** no participation-policy version is published
  until the §9.9.9 wording is legally reviewed and Roshan approves it.
- **Account creation:** no Terms/Privacy version is configured, so
  registration-terms discovery answers 503 and the form is disabled. D-20
  requires the Terms/Privacy pages, which do not exist yet, and there is no
  production email provider (D-22). The versions are enabled only after
  verification email passes end-to-end acceptance (§10).

---

## 8. Current unresolved decisions

### 8.1 Locked architecture decisions

See §3. These are not open.

### 8.2 Working product assumptions / recommendations

The Academy and Lab specifications tag their working directions
`[assumption]`. Their open-question tables give a **recommended default** for
each question. These are current working directions to keep engineering
unblocked. They are **not** settled business rules, and implementation must not
hard-code them as if they were decided (Lab spec §31; Academy spec §26.2).

### 8.3 Unresolved human/product decisions affecting upcoming engineering

| Decision | Reference |
|---|---|
| Account acquisition: resolved at the identity level (§4.4); the lifecycle is constrained by Layer 1 D-06, D-17, D-20, D-47 to D-53 and only its implementation remains (§7.2). Self-serve Lab admission remains open | Academy OQ-1; Lab LOQ-8 |
| Location of the authenticated WOLVSTREET Portal: open in Product Architecture v2; Layer 1 D-02/D-14 lock `app.wolvstreet.com` for the authenticated application, adoption into v2 pending | Product Architecture v2 §48.1 [open]; Layer 1 C-03 |
| Lab billing, tax/GST, payment, renewal and refund model | Lab LOQ-1 |
| Lab admission / joining model | Lab LOQ-8 |
| Lab agreement / terms mechanism and text | Lab LOQ-2 |
| Lab instructor/mentor operating model (staffing, review cadence) | Lab LOQ-11 |
| Whether V2 needs enquiry/lead capture, and its shape (the legacy `Lead` and `AdmissionAppointment` were retired in Task 10) | Clean-Slate D7, D8 |
| Whether V2 needs document uploads (the legacy pipeline was retired in Task 10) | Clean-Slate D9; Academy OQ-11; Lab LOQ-2/LOQ-16 |
| Payment provider selection (after the V2 billing model; the legacy Razorpay integration was retired in Task 10) | Clean-Slate D10; Lab LOQ-1 |
| Relationship of future Floor, Mind and Intelligence to Lab | Lab LOQ-24, LOQ-25, LOQ-26 |
| STAFF (non-admin) operations for Academy and Lab | Academy OQ-16; Lab LOQ-20 |
| Academy operator path beyond the console: the console covers events, sessions, the lifecycle and a read-only roster (§4). Whether attendance, resources, registration actions or reports need a UI before launch is undecided | Issue #106; Academy spec §18 |
| Notifications capability (security email is **not** this: it is part of the Layer 1 identity security subsystem, D-47) | Academy OQ-5; Lab §33 D8 |
| Transactional email provider (D-22): **no paid commitment** for now (Roshan, 2026-10-12). Only a vendor-neutral comparison of no-cost options is permitted (free-tier limits, sender/domain requirements, deliverability, data handling, whether production verification email is allowed), with no account, secret, configuration or integration; any choice comes back to Issue #106. The local SMTP catcher stays development/test-only | Issue #106; Layer 1 D-22 |
| Terms of Service and Privacy Policy: **decided** that they live on public-site routes; the text is Roshan's, pending legal review. Not decided: the text itself, and its publication. Versions are not enabled in production before the pages exist and verification email passes end-to-end acceptance | Layer 1 D-20, C-21; Issue #106 |
| Academy OQ-4 wording: the drafting boundaries and the open product-owner review items are recorded in Academy spec §9.9.9; the text, legal review and publication are Roshan's | Academy spec §9.9.9 |
| Create WOLVSTREET ID before launch: **decided** to stay fail-closed in production (no separate hide/show mechanism) unless the public site goes live before account creation, which would be a separate release-UX decision | Issue #106 |
| Password recovery (D-10): **decided** to be a public-launch requirement; it does not block development or a staging milestone | Layer 1 D-10; Issue #106 |
| Domain, hosting and launch budget: with Roshan. Deployment acceptance and the `dev` → `main` release are on hold until they exist | Issue #106 |

This document does not answer these questions.

**Resolved by the Clean-Slate Decisions (Task 09)**, and no longer open:

- the Academy participant vs historical `Student` question (Academy OQ-13);
- the freeze of the legacy paid Academy course (OQ-17);
- the migration of existing Lab members (Lab LOQ-27);
- the migration of legacy subscription/billing structures.

In each case the legacy structures are retired and nothing is migrated.

**Executed by the clean-slate reset (Task 10):** migration reset execution
(baseline contents, CI sequencing, dev database recreation — Clean-Slate D3
§13); retirement of `AdmissionAppointment` (D8), the document-security pipeline
(D9) and the Razorpay integration (D10). The legacy `Lead` implementation was
retired rather than kept as a CRM shell (D7); whether V2 needs a neutral
enquiry model remains open.

---

## 9. Engineering rules for upcoming work

1. **Architecture before implementation.** The order is product architecture →
   domain architecture → technical architecture → implementation (v2 §42, §46).
2. **Product specifications before domain implementation.**
3. **Small, scoped tasks** with explicit files/domains, acceptance criteria and
   tests; no speculative architecture (v2 §47).
4. **One task branch per task** (`task/*` from the latest `dev`). Roshan pushes,
   opens PRs, reviews, merges and deletes branches.
5. **No unrelated refactors** inside a task.
6. **No generic abstractions merely for symmetry.** No `ProductMembership`, no
   generic progress table, no policy engine.
7. **Do not reintroduce Academy → Lab coupling.** Also, do not extend the
   existing legacy coupling.
8. **Preserve domain ownership.** Each product owns its participation records,
   keyed by `user_id`. Identity code never imports product modules.
9. **Legacy code is not authoritative.** V2 wins every conflict. Obsolete
   legacy business code is retired, not reused or kept for compatibility. Valid
   shared infrastructure is retained (Clean-Slate D1, D2).
10. **Migrations.** The active lineage was reset **once**, to the V2 baseline
    `67d220efa493`, in the pre-production clean-slate reset (Clean-Slate D3,
    Task 10). From that baseline on, migrations are additive and reviewed and
    applied revisions are not edited. No legacy (pre-production) rows were
    preserved.
11. **Tests and CI remain mandatory.** Tests verify behaviour and architectural
    guarantees, not implementation counts. Legacy tests are removed with the
    behaviour they pin (Clean-Slate D11).
12. **Documentation identifies open decisions** instead of silently inventing
    them.
13. **Locked decisions are not reopened by implementation.** Layer 1 work
    implements D-01 to D-53 as recorded. Decision numbers are not a progress
    counter: a new decision (D-54) is recorded only when implementation
    exposes a genuine architectural ambiguity that the locked decisions
    cannot resolve, and the work stops to raise it rather than inventing it.
14. **Legacy is not a compatibility constraint.** Old tests or documents that
    encode retired semantics (for example `MEMBER` onboarding, JWT, ACTIVE
    unverified accounts) are rewritten or removed, not preserved.

---

## 10. Planned next sequence

This is a **working engineering sequence**. It is not a locked roadmap and may
change after product/architecture review, especially as the open decisions in
§8.3 are resolved.

0. ~~Clean-slate implementation~~ — **done in Task 10** (§6).
1. ~~Academy domain model, persistence and implementation slices~~ — **done in
   Phase 3** (§4.1–§4.3).
2. ~~Layer 1 identity, credential, session, browser-authentication and
   password-change substrate~~ — **done** (§7.2).
3. **Next — V2 Pending Identity Lifecycle** (§7.2). ~~Slice 1: registration,
   candidate credential binding, registration restart, verification intent,
   credential-proven activation, restart abuse controls~~ — **done**.
   ~~Slice 2: security-email worker, provider abstraction, send-time
   tokens~~ — **done** (no vendor adapter). ~~Slice 3: resend (on the same
   abuse control) with D-48 overlap~~ — **done**. ~~Slice 4: pending
   cleanup~~ — **done**. ~~Browser/backend contract surface (Issue #94)~~ —
   **done**. Remaining: a vendor adapter (D-22, D-47 to D-53), its vendor
   selection deliberately deferred.
4. **Next — frontend Layer 1 lifecycle** on the application host, following
   the settled browser contract (Issue #94) in the Issue #98 slices:
   ~~A: sign-in, `/auth/me` state, sign-out, protected routes~~ — **done**.
   ~~C: the D-18 intent module~~ — **done** (end-to-end resumption deferred
   to the participant destination). ~~B: registration with consent
   discovery, check-email/resend and verification~~ — **done** (frontend).
   ~~D0: the same-tab verification-link fix~~ — **done** (PR #102).
   ~~D: the event-registration destination with end-to-end D-18
   resumption~~ — **done** (Issue #106 Slices D-a, D-b). A production
   policy version and live enablement wait for legal review and approval.
   Release dependencies remain (launch track (b) below):
   - the email vendor adapter;
   - the Terms/Privacy pages;
   - deployment acceptance.
   ~~Agreed release sequence (Issue #106, 2026-10-11): checkpoint, smoke
   test, defect fixes~~ — **done** (PR #122; the smoke report in Issue #106;
   F-1 in PR #123; F-2 and F-3 in PRs #127 and #128). The `dev` → `main`
   review moved to the launch track below.
   ~~Access screen and standalone WOLVSTREET ID~~ — **done** (PR #125).
5. ~~Password recovery (D-10), on the same security-email substrate~~ —
   **done** (G-2A, PR #137; G-2B, PR #139). Real delivery still needs the
   vendor adapter (launch gate below).
6. Lab domain model & persistence design (from the Lab spec, including the V2
   billing design; no legacy migration), then Lab implementation slices.
7. Experience / frontend integration (participant and member workspaces,
   admin screens). ~~Academy admin console: events, sessions, the
   lifecycle and the read-only roster~~ — **done** (Issue #106 Milestones
   B-1 to B-3, §4).
8. Applied practice capabilities.
9. Later: simulation / trading infrastructure.

**Direction from 2026-10-14 (decided in Issue #144, the canonical record).**
Production launch is still blocked by budget, domain, hosting and legal
review, which are Roshan's. That does not stop engineering, and engineering
does not weaken the launch gates. The 2026-10-12 tracks (Issue #106) are done
on the engineering side: the checkpoint (PR #126), the F-2 and F-3 fixes
(PRs #127, #128), the `/account` layer (D-1, D-2) and, from the launch track,
password recovery (G-2A, G-2B).

- **Layer 1 first.** Desk stays on hold under the existing guardrail; Lab,
  Floor and Mind stay deferred.
- **Academy has two separate exit gates:**
  - **Gate F**, feature-complete for the agreed initial scope: participant
    a1–a4 (cancel, event view with join details, registrant resources,
    registration and attendance history), admin a5–a7 (attendance,
    registration cancel and promote, resources, as UI) and the
    `complete_session` guard (option (ii)). Acceptance criteria are in
    Issue #144.
  - **Gate L**, operational launch readiness, on hold until its inputs
    exist:
    1. the email provider (D-22): no paid commitment; then the adapter;
    2. the Terms/Privacy pages on public-site routes, with Roshan's legally
       reviewed text;
    3. the OQ-4 wording: legal review and Roshan's approval, then the
       frontend knows the version before the backend publishes it;
    4. deployment acceptance on the real staging topology (§10.1);
    5. a `dev` → `main` release-readiness review. It plans the release and
       doesn't authorise the merge; green CI alone never starts it.

  Passing Gate F is not launch readiness.
- **Order:** this reconciliation (M-1, Issue #145), then A-1 (a1–a4), then
  A-2 (a5–a7 and the guard). Each is separately scoped and authorized.
- **Deferred from both gates:** hosts and tags, the participant directory,
  Academy-level participant suspension, cross-event reporting and summary
  screens, extra event-list pages, OQ-6 completion display, CSV export and
  roster pagination, the Academy profile, STAFF operations (OQ-16),
  notifications (OQ-5), auto-completion (OQ-10) and walk-in registration.
- **Known contradiction, unresolved:** Academy spec §10.4 has staff register
  a walk-in before marking attendance, but §9.9.6 allows no admin bypass of
  the participant's acknowledgement, and admin-add returns
  `409 academy_participant_acknowledgement_required`. No bypass is proposed;
  it needs a separate resolution (Issue #144).

**Ordering rules:**
- Terms/Privacy versions are enabled in production only after verification
  email has passed end-to-end acceptance, so no one can create an ID that
  cannot be verified.
- An OQ-4 policy version is published only after legal review, Roshan's
  approval and a frontend that knows that exact version.

### 10.1 Launch readiness checklist (on hold)

Recorded now so that the launch can be planned; **it is not deployment
acceptance.** A check passes only when it runs on the real staging topology.

| Area | Check |
|---|---|
| Topology | The two hosts: the public site and the application host (`app.wolvstreet.com`, Layer 1 D-02/D-14), each over HTTPS |
| Origins | Backend `APP_ORIGIN` (HTTPS, required in staging/production); frontend build-time `VITE_APP_ORIGIN` (public → application links) and `VITE_SITE_ORIGIN` (the Access screen's "Back to WOLVSTREET"); trusted hosts and proxies restricted |
| Session | The `__Host-` session cookie set and sent over HTTPS on the application host; Origin and Fetch Metadata checks pass for real cross-host navigation |
| Verification | The emailed link `APP_ORIGIN/auth/verify#token=…` opens and verifies on the real host; real delivery through the production provider (D-22) |
| Publication order | Terms/Privacy pages live, then their versions enabled (after verification passes); OQ-4 version only after legal review, approval and a frontend that knows it |
| Data and workers | PostgreSQL (`postgresql+psycopg`), migrations at head; the security-email worker and the maintenance entrypoint running on a schedule |
| CI | Backend checks, frontend checks and the browser suite green on the release candidate; the browser suite as a required gate |
| Operations | Rollback plan, secrets ownership, who operates the workers and who answers incidents |

---

## 11. Source-of-truth hierarchy

> **Canonical implementation boundary.** WOLVSTREET's current implementation
> is based on the **v2 backend** and the **C3 frontend foundation**. Legacy v1
> architecture is historical and superseded. New engineering work must not
> derive requirements from retired v1 architecture unless a specific
> historical reference is required. Retired documents are in
> [docs/archive/](archive/README.md) and are never a source of truth.
>
> Order of authority when sources disagree: (1) locked v2 architecture and
> decisions, (2) current v2 design documents, (3) current v2 implementation,
> (4) legacy implementation, (5) legacy documentation. Where the current
> implementation differs from a locked decision, the document says so
> (CURRENT vs TARGET) instead of treating the code as the target.

| Source | Authority for |
|---|---|
| [WOLVSTREET_VISION.md](WOLVSTREET_VISION.md), [WOLVSTREET_ARCHITECTURE.md](WOLVSTREET_ARCHITECTURE.md), [strategy/](strategy/WOLVSTREET_GLOBAL_STRATEGY.md), [desk/](desk/WOLVSTREET_DESK_VISION.md), [intelligence/](intelligence/WOLVS_INTELLIGENCE_VISION.md) | Foundational direction (added 2026-09-30). Sets purpose, institutional architecture, strategy, roadmap, Desk and Intelligence. Creates no implementation scope by itself: only Current / Near-term capabilities adopted into Product Architecture v2 or a product specification drive engineering (Vision §12). |
| [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) | Ecosystem and product-architecture source of truth (v2.1). Changes to product direction happen here first. |
| [WOLVS_Academy_Product_Specification.md](WOLVS_Academy_Product_Specification.md) | Academy product source of truth |
| [WOLVS_Lab_Product_Specification.md](WOLVS_Lab_Product_Specification.md) | Lab product source of truth |
| [WOLVSTREET_Layer1_Authentication_Identity_Architecture.md](WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) | Layer 1 authentication and identity architecture: locked decisions D-01 to D-53; §13.1 maps current vs target. Phase records: [03B](WOLVSTREET_Layer1_Phase03B_Browser_Authentication_Cutover.md), [03C](WOLVSTREET_Layer1_Phase03C_Password_Change.md) |
| [WOLVSTREET_PreProduction_Clean_Slate_Decisions.md](WOLVSTREET_PreProduction_Clean_Slate_Decisions.md) | Clean-slate / legacy-retirement decisions (D1–D11); these override preservation language anywhere else |
| [WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md](archive/WOLVSTREET_PreProduction_Legacy_Retirement_Inventory.md) | Component-level retirement map (superseded by the decisions where they differ) |
| [WOLVSTREET_Long_Term_Ecosystem_Vision.md](archive/WOLVSTREET_Long_Term_Ecosystem_Vision.md) | **Superseded** by the foundational set (2026-09-30); historical record only |
| `WOLVSTREET_Phase2_Engineering_State.md` (this document) | Current engineering checkpoint and status |
| Technical notes (`identity-and-authentication.md`, `identity-product-participant-boundary.md`, `authorization-boundaries.md`, `database-provisioning.md`, …) | How the completed foundation is implemented |
| Git history | Implementation history |
| Chat / conversation | Reasoning and temporary working context. **Not** the durable source of truth; anything decided in conversation must be written into the documents above to count. |

---

*End of Phase 2 engineering-state checkpoint.*
