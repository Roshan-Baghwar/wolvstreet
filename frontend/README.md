# WOLVSTREET frontend

The WOLVSTREET website: React 19, Vite and React Router, plain CSS, one self-hosted typeface (Archivo). It is built on **C3 — WOLVSTREET Experimental**, recovered from the approved visual DNA preview. Conventions are in [docs/frontend/02-c3-frontend-foundation.md](../docs/frontend/02-c3-frontend-foundation.md).

In September 2026 the frontend was reset. The previous public pages, login and admin console were removed, not migrated; a new Academy admin console is being rebuilt in slices from Milestone B-1 (Issue #106). The backend is unchanged. Later tasks rebuild each page on this foundation.

## Structure

```text
src/
  main.jsx               entry: foundation styles, then the app
  app/App.jsx            route table
  layouts/SiteLayout     skip link, header, main, footer; wordmark grid variables; reveals
  layouts/AppLayout      the application host's shell: operational header, the session view, noindex
  pages/                 Home, Academy, AcademyEvent, EnvironmentPage (Lab, Floor, Mind, Desk), About, Access, NotFound
  components/
    brand/               Wordmark and its measured letter geometry
    navigation/          SiteHeader, SiteFooter; AppHeader (identity and Sign out)
    actions/             ButtonLink, TextLink, AppTextLink and AppButtonLink (into the application host)
    home/                homepage sections: opening, structure (WO·LV·ST·RE·ET), Academy open door, principles, Desk
    academy/             the linked Academy calendar, the event page's date and registration-state rules,
                         the event context strip and the registration destination's decisions
    page/                PageIntro, Facts (the C3 environment plane)
  content/site.js        navigation, environments and working copy
  content/home.js        homepage working copy
  content/academy.js     Academy working copy
  content/academyParticipationPolicy.js  the participation-policy wording by exact version (draft: development builds only)
  pages/app/             SignIn, Register, CheckEmail, Verify, Account (the minimal Layer 1 home),
                         EventRegistration (the Academy event-registration destination),
                         ForgotPassword and ResetPassword (password reset, G-2B)
  components/forms/      Field, Consent, FormMessage (application-host forms)
  session/               the session view: sessionModel (states, sign-out outcomes, revalidation),
                         SessionProvider, useSession, RequireSession, signInErrors, passwordChangeErrors
  intent/                the D-18 return intent: returnIntent (the one module that reads and writes it), useIntentEntry
  session/destinations.js  where sign-in leads: an intent's mapped destination, else the Layer 1 home
  app/appUrl.js          links between hosts (VITE_APP_ORIGIN, VITE_SITE_ORIGIN)
  hooks/                 useReveal, useDocumentTitle, useUpcomingEvents, usePublicEvent, useCountdown,
                         useParticipationPolicy, useMyRegistrations
  styles/                fonts, tokens, base, motion
  api/client.js          the single backend seam (same-origin /api/v1)
  api/academy.js         public Academy events (GET /academy/events, GET /academy/events/{slug}),
                         GET /academy/participation-policy, GET and POST /academy/me/registrations
  api/auth.js            GET /auth/me, POST /auth/login, POST /auth/logout, GET /auth/registration-terms,
                         POST /auth/register, POST /auth/resend-verification, POST /auth/verify-email,
                         POST /auth/change-password, POST /auth/password-reset/request,
                         POST /auth/password-reset/complete
  api/identityAdmin.js   the ADMIN identity lifecycle under /admin/identities (G-3A): lookup, read,
                         suspend, restore
tests/                   node:test: SSR rendering, foundation rules, API client, Academy events and pages,
                         the session contract and the application routes
e2e/                     Playwright (Chromium): browser journeys against the real API (e2e/backend.py)
scripts/check-production-bundle.mjs  run by `npm run build`: fails if draft policy wording reached the bundle
```

## Routes

Public site (`SiteLayout`): `/`, `/academy`, `/academy/events/:slug`, `/lab`, `/floor`, `/mind`, `/desk`, `/about`, `/access`; any other path renders Not found. Lab, Floor, Mind and Desk are environment planes generated from `content/site.js`; Academy has its own pages.

The Academy pages read only the public Academy API and show only fields of its public schemas. Event times are stated in the event's (or session's) own timezone, always named. Registration availability follows one rule for the event page and the listings (Issue #106 F1): "Registration closed" only once the window has ended, "Registration not available" for an event the participation policy does not cover, an opening date only when policy discovery says a version is published, otherwise a neutral "Registration not yet open". While the backend reports registration open, the event page's Register / Join waitlist action is an intent-bearing entry to the registration destination on the application host (Issue #106 Slice D-b).

Application host (`AppLayout`, `app.wolvstreet.com`, Issue #98 slice A):

| Route | Behaviour |
|---|---|
| `/auth/sign-in` | Neutral while `/auth/me` is first in flight; signed in → `signedInDestination()` (after the entry hook has written any intent in the address); anonymous or unavailable → the form. Sign-in is `POST /auth/login` (204, the cookie is set), then `/auth/me`. |
| `/account` | Protected. The minimal Layer 1 home: the identity `/auth/me` returned, and a way to Academy events for someone whose registration was not resumed (another device, an expired intent). |
| `/account/password` | Protected (Issue #134, G-1). Changes the password through `POST /auth/change-password` (D-29), linked as **Change password** from `/account`. Success is claimed only on the 204: every other session is revoked, this browser gets a new cookie and stays signed in, and the page shows "Password changed" with focus on its heading and a link back to Your WOLVSTREET. A wrong current password clears only that field; a policy refusal shows the server's reason on the new-password field; a 429 waits for a stated `Retry-After` (none or an unreadable one never disables the form); a 401 re-reads the session and lets the protected route respond. A lost answer (no response, any 5xx) is reported as **unconfirmed**, never as success or "nothing changed", because the change may have committed; it is never retried. Neither password is React state, stored, logged or put in the address. |
| `/my-academy/register/:slug` | The Academy event-registration destination (Issue #106 Slice D-b), where `academy.event.register` resumes. Anonymous: the bridge (Sign in / Create a WOLVSTREET account, both intent-bearing entries for the event; Cancel clears the intent). Signed in: the event, the published participation policy and the caller's registrations are read again. An event that is cancelled, past, full without a waitlist, closed or not available is shown as that, with no form; an existing registration is shown as such. Otherwise the wording for exactly the discovered version (Academy spec §9.9; an unknown version shows nothing) and an unticked acknowledgement; **Confirm registration** or **Join waitlist** sends `POST /academy/me/registrations` with that exact version. The tick belongs to the version it was given for. A version mismatch shows the new wording unticked and never resubmits; refusals map from status and code. The intent is consumed when the confirmation renders. |
| `/admin/*` | The Academy admin console, Milestone B-1 (Issue #106; `layouts/AdminLayout.jsx`). It has the same four session states. Signed in, only the exact `admin` role from `/auth/me` sees it: STAFF and MENTOR inherit nothing. Anyone else gets one neutral state, "This area isn't available to your account", which names no endpoint and makes no admin API call. An anonymous visitor signs in as usual and lands on `/account`, which links **Academy admin** for the admin role only; there is no return intent. Inside the console: `/admin` leads to `/admin/academy/events`, the list with a `?status=` filter. `/admin/academy/events/new` creates a draft. `/admin/academy/events/:eventId` shows every field read-only. `…/edit` edits a draft or published event; a published event keeps its slug and timezone. Any other `/admin` path shows the console's own Not found. Edits send only the changed fields. B-2a adds the event's sessions (add, edit or reschedule while scheduled, cancel with a reason, complete; each confirmed inline and sent once) at `/admin/academy/events/:eventId/sessions/new` and `/admin/academy/sessions/:sessionId/edit`, and the registration window. Times are entered as wall-clock in the named IANA zone and converted by `components/admin/eventTime.js` (`temporal-polyfill`): a DST gap is refused, an overlap asks which occurrence, the browser's own zone never takes part. B-2b adds the event lifecycle on the event page: Publish (a draft with a scheduled session), Cancel event (published; its reason is public; registrations are unchanged) and Mark event completed (published, nothing scheduled), each confirmed inline and sent once, offered only from a loaded sessions read; cancelled and completed events are read-only. B-3 adds the event's read-only registration roster on the same page: grouped by status, the waitlist in waitlist order, each row's name, email, current status and policy acknowledgement, never an ID or a cancellation reason, no controls; every returned row is shown (the endpoint is unpaginated). The console is loaded lazily (`pages/admin/AdminRoutes.jsx`), and `npm run build` fails if the public entry chunk carries it. Refusals are read by status and code; a 403 `forbidden` or 401 mid-session replaces the console. Nothing is retried by itself. The server checks ADMIN on every call. |
| `/auth/register` | Shows the form **only** with a valid, unexpired `academy.event.register` return intent. Otherwise it shows a fallback (accounts come with event registration; links to the Academy and sign-in) and no form. This is a presentation gate, not authorization. Signed in → `signedInDestination()`. Consent versions are read from `GET /auth/registration-terms` each time and sent back exactly; without them (loading, `503 registration_unavailable`, a failure) the form cannot be submitted. A 202 goes to `/auth/check-email`. |
| `/auth/check-email` | Reachable directly, with or without an intent or session. It explains that the address must be verified with its link and password. Resend (`POST /auth/resend-verification`) happens only when the person asks, and every address gets the same answer. The address comes from page memory (`session/pendingRegistration.js`), never the URL, history or storage, so a reload asks again. |
| `/auth/verify#token=…` | The token is read from the fragment only, kept in page memory and removed from the address bar at once, so a reload shows "link not available" and never reuses it. A link opened while the page is already showing (a fragment-only navigation, which doesn't reload the page) replaces the page's state for that link, so it is never silently dropped (smoke-test finding F1). Activation sends the token **and** the candidate password (D-53). Success says the address is verified and leads to sign-in; no session is created. Not gated by an intent or session. |
| `/auth/forgot` | Password reset request (Issue #138, G-2B; D-10), through `POST /auth/password-reset/request`. Reachable with or without a session or an intent, and changes neither. The backend answers every address the same way, so the page does too: it never says whether the address has an identity, whether a link was issued, or that an email was sent (there is no production email delivery yet). The address is not stored or carried to another page; a request is made only when the person asks, and a wait the server sets is shown, never retried. |
| `/auth/reset#token=…` | The reset link's consumer (Issue #138, G-2B; D-10). The token is handled as `/auth/verify` handles its own: read once from the fragment, held in the route's memory and removed from the address bar at once, and sent only to `POST /auth/password-reset/complete`. A link with no usable token is not sent and shows the same answer as a link the server refuses. Success is claimed only on the 204: the server has revoked every session and cleared this browser's cookie, and signed nobody in; the page neither signs in nor goes anywhere. Not gated by a session or an intent. |

The session view has four states: `resolving`, `authenticated`, `anonymous` (only the expected `/auth/me` answer, 401 `authentication_required`; a 401 with any other or no code is `unavailable`) and `unavailable` (unreachable, 5xx, anything unexpected). A protected route waits while resolving, sends an anonymous visitor to sign-in once, and shows a retryable state when unavailable; it never redirects on an outage. The view is re-read on focus while anonymous or unavailable, at most every 15 s. Sign-out is claimed only on its 204: a refusal keeps the session, and a failure with no answer is settled by `/auth/me`. Nothing about authentication is kept in `localStorage`, `sessionStorage` or a readable cookie; the session is the backend's HttpOnly `__Host-` cookie. Every API call is authorized again by the server.

### Return intent (D-18, Issue #98 slice C)

`intent/returnIntent.js` holds what a person was doing when the application asked them to authenticate. It is navigation context, never a credential, a permission or a location.

- **One record per browser**, in `localStorage` under `wolvstreet.intent`: `{ v: 1, kind, params, created_at }`. It holds no email address or other personal data, and no other module touches it.
- **A closed registry.** Today there is one kind, `academy.event.register`, whose `slug` must match `^[a-z0-9-]{1,100}$`.
- **Written only on deliberate entry.** Arriving on an application-host route with `?intent=academy.event.register&slug=<slug>` writes the record. A valid entry replaces the current record. An unknown, malformed or repeated parameter leaves it untouched. Either way, the intent parameters are removed from the address bar.
- **Never written elsewhere.** Ordinary pages, the public site and the verification link (which carries no intent) never write it.
- **Expiry.** The record expires 60 minutes after `created_at`. Reading never extends it.
- **Clearing.** The record is cleared:
  - on consumption;
  - on an expired or invalid read;
  - on visible cancellation (`cancel()`);
  - on a sign-out proven by its 204, or by `/auth/me` after an ambiguous failure.

  A refused sign-out or an ordinary 401 never clears it.
- **Blocked storage** counts as "no intent"; nothing crashes.

**Destination.** `academy.event.register` resumes to `/my-academy/register/<slug>` (Issue #106 Slice D-b). Sign-in, registration and verification never consume the intent; the destination consumes it once its confirmation renders for that event. Resuming never registers: the person confirms on the page. A verification completed on another device, or after the 60 minutes, has no intent there; sign-in leads to the Layer 1 home, which points back to the Academy events.

### Registration lifecycle (Issue #98 slice B)

The pages branch on status and stable code only (`session/lifecycleErrors.js`, `session/signInErrors.js`):

| Answer | Shown as |
|---|---|
| register 202 | Generic: "Registration received", then the address must be verified. It never says that an account exists, is new or is active, or that an email was sent. |
| `invalid_email`, `invalid_full_name`, `password_rejected`, or a 422 list | Field errors with `aria-invalid` and `aria-describedby`. Focus moves to the form message, and the password is cleared. |
| `consent_version_mismatch`, or a 422 on `accepted_*` | The versions are read again, both boxes are unticked, and the person must accept again. |
| `registration_throttled`, `resend_verification_throttled`, `email_verification_throttled` | A `Retry-After` countdown with submit disabled. Nothing is retried automatically. |
| `registration_unavailable`, `request_origin_rejected`, anything unexpected | "Not available right now" |
| status 0, or 5xx | "Could not be reached", and the person can try again |
| resend 202 | The same for every address, and noncommittal about issuance and delivery: "Request received. The answer is the same for every address, so this page cannot confirm whether a verification link was issued or delivered. If you have a working link, use the most recent one." |
| `verification_failed`, or 422 | One message for every cause: an unknown, expired, used or superseded link, a wrong password, or an identity that is not pending |
| sign-in `email_verification_required` | Says the address must be verified, and links to check-email with the typed address kept in page memory |

**Limitations.**
- **No standalone signup (FQ-20, Issue #106).** The form appears only inside an `academy.event.register` intent, which an event's Register action creates. That is a presentation gate, not a backend boundary.
- **Registration is closed in production.** No participation-policy version is published there (the wording awaits legal review), so no event reports registration open and no Register action appears. The browser suite runs the Academy draft mode (Academy spec §9.9.3).
- **No production email vendor** (D-22). Verification email works only through the backend's local SMTP catcher provider in development and test, and the pages never claim that an email was sent or delivered.
- **No Terms of Service or Privacy Policy pages yet.** The consent controls name only the versions. D-20 makes those pages a precondition for public registration.

The public site and the application are one build. Which host serves which paths is a hosting rule. Set `VITE_APP_ORIGIN` (for example `https://app.wolvstreet.com`) at build time so links into the application leave the public host, and `VITE_SITE_ORIGIN` (for example `https://wolvstreet.com`) so the Access screen's "Back to WOLVSTREET" leaves the application host; unset, both stay on the current origin.

## Local development

```powershell
npm install # only if dependencies are missing
npm run dev
```

Open **http://localhost:5174/**. The port is strict. `/api` is proxied to the backend on port 8000 with the browser's `Host` header kept, so the backend's default `APP_ORIGIN` (`http://localhost:5174`) matches. The API base is the relative `/api/v1`; there is no API URL to configure and no CORS.

## Verification

```powershell
npm run lint
node --test
npm run build
```

Builds need no API configuration. Hosting must route `/api/*` on the same host to the backend (passing `Host` through) and fall back to `index.html` for deep links.

### Browser suite

```powershell
npx playwright install chromium # once
npm run e2e
```

Playwright starts the real API with `e2e/backend.py`, with a throwaway SQLite database seeded with the test identities in `e2e/identity.json` and the Academy events in `e2e/academy.json` (`backend/.env` is not read). It runs the Academy draft mode: `ENVIRONMENT=test` and the policy version `draft-academy-participation`, the one draft identifier the frontend knows (Academy spec §9.9.3). Alongside it run the backend's own security-email worker and local SMTP catcher provider, which deliver to a catcher in that process, readable at `127.0.0.1:8025`. Playwright also starts the Vite dev server, then runs the journeys in `e2e/` in Chromium with no retries. The backend's Python defaults to `backend/.venv`; set `WOLVS_E2E_PYTHON` to use another. CI runs it as **Frontend Browser Suite**, a trial job that is not yet required (promotion criterion in `.github/workflows/frontend-e2e.yml`).

**Diagnostics.** `e2e/backend.py` logs any API request slower than 2 s. If a request is still in flight after 8 s, it dumps every thread's stack once. Healthy runs print nothing.

Two opt-in traces, both off by default, follow one request across the three layers, each with a UTC timestamp:

- `WOLVS_E2E_REQUEST_LOG=1` logs the browser's side of each `/api` request and navigation (`e2e/registration.spec.js`), plus the start and finish of every backend request.
- `WOLVS_E2E_PROXY_DEBUG=1` logs Vite's proxy lifecycle for each request: sent upstream, answered, ended, failed, or closed by the browser.

Only the method and path are logged, to stderr: never a query string, header, cookie or body.

```powershell
$env:WOLVS_E2E_REQUEST_LOG = '1'; $env:WOLVS_E2E_PROXY_DEBUG = '1'; npm run e2e
```

On bash it is `WOLVS_E2E_REQUEST_LOG=1 WOLVS_E2E_PROXY_DEBUG=1 npm run e2e`.

These traces localized the intermittent `/auth/me` stall in Issue #98 to a **race window**. In every captured failure (4 of 45 bounded executions), the stalled request started while the test's `page.unroute()` was switching Playwright request interception off. It never reached the Vite proxy or the backend.

That timing is observed. The **internal mechanism** in Playwright or Chromium that leaves the request unanswered is **not proven**. Changing the routes before the reload closed the window (45/45 under the same bound; PR #105). **Change a page's routes before reloading it, never while its first requests are in flight.**

The suite proves the local, single-origin setup only. Production `www` → `app` navigation, deep links on the application host, the `__Host-` cookie over HTTPS, `/api` routing and real email delivery are deployment and release acceptance checks.
