# WOLVSTREET frontend

The WOLVSTREET website: React 19, Vite and React Router, plain CSS, one self-hosted typeface (Archivo). It is built on **C3 — WOLVSTREET Experimental**, recovered from the approved visual DNA preview. Conventions are in [docs/frontend/02-c3-frontend-foundation.md](../docs/frontend/02-c3-frontend-foundation.md).

In September 2026 the frontend was reset. The previous public pages, login and admin console were removed, not migrated. The backend is unchanged. Later tasks rebuild each page on this foundation.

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
    actions/             ButtonLink, TextLink, AppTextLink (into the application host)
    home/                homepage sections: opening, structure (WO·LV·ST·RE·ET), Academy open door, principles, Desk
    academy/             the linked Academy calendar and the event page's date and registration-state rules
    page/                PageIntro, Facts (the C3 environment plane)
  content/site.js        navigation, environments and working copy
  content/home.js        homepage working copy
  content/academy.js     Academy working copy
  pages/app/             SignIn, Account (the minimal Layer 1 home)
  session/               the session view: sessionModel (states, sign-out outcomes, revalidation),
                         SessionProvider, useSession, RequireSession, signInErrors
  intent/                the D-18 return intent: returnIntent (the one module that reads and writes it), useIntentEntry
  session/destinations.js  where sign-in leads: an intent's mapped destination, else the Layer 1 home
  app/appUrl.js          links into the application host (VITE_APP_ORIGIN)
  hooks/                 useReveal, useDocumentTitle, useUpcomingEvents, usePublicEvent, useCountdown
  styles/                fonts, tokens, base, motion
  api/client.js          the single backend seam (same-origin /api/v1)
  api/academy.js         public Academy events (GET /academy/events, GET /academy/events/{slug})
  api/auth.js            GET /auth/me, POST /auth/login, POST /auth/logout
tests/                   node:test: SSR rendering, foundation rules, API client, Academy events and pages,
                         the session contract and the application routes
e2e/                     Playwright (Chromium): browser journeys against the real API (e2e/backend.py)
```

## Routes

Public site (`SiteLayout`): `/`, `/academy`, `/academy/events/:slug`, `/lab`, `/floor`, `/mind`, `/desk`, `/about`, `/access`; any other path renders Not found. Lab, Floor, Mind and Desk are environment planes generated from `content/site.js`; Academy has its own pages.

The Academy pages read only the public Academy API and show only fields of its public schemas. Event times are stated in the event's (or session's) own timezone, always named. Event registration does not exist yet: the event page's Register / Join waitlist action leads to `/access` and says so (Issue #98 keeps it there until the participant destination exists).

Application host (`AppLayout`, `app.wolvstreet.com`, Issue #98 slice A):

| Route | Behaviour |
|---|---|
| `/auth/sign-in` | Neutral while `/auth/me` is first in flight; signed in → `/account`; anonymous or unavailable → the form. Sign-in is `POST /auth/login` (204, the cookie is set), then `/auth/me`. |
| `/account` | Protected. The minimal Layer 1 home: the identity `/auth/me` returned. |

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

**Limitation.** `academy.event.register` has no destination yet (`destination: null`). After sign-in, a signed-in visitor goes to the Layer 1 home and the intent is kept for the flow that will use it. The public Academy Register action is unchanged and still leads to `/access`. End-to-end resumption is **not** implemented or proven. It will be integrated and tested with the participant destination when that is designed and authorized.

There is no standalone account creation (FQ-20 is open): accounts will be created through event registration, which is not open yet.

The public site and the application are one build. Which host serves which paths is a hosting rule. Set `VITE_APP_ORIGIN` (for example `https://app.wolvstreet.com`) at build time so links into the application leave the public host; unset, they stay on the current origin.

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

Playwright starts the real API with `e2e/backend.py` (a throwaway SQLite database seeded with the test identities in `e2e/identity.json`; `backend/.env` is not read) and the Vite dev server, then runs the journeys in `e2e/` in Chromium with no retries. The backend's Python defaults to `backend/.venv`; set `WOLVS_E2E_PYTHON` to use another. CI runs it as **Frontend Browser Suite**, a trial job that is not yet required (promotion criterion in `.github/workflows/frontend-e2e.yml`).

The suite proves the local, single-origin setup only. Production `www` → `app` navigation, deep links on the application host, the `__Host-` cookie over HTTPS and `/api` routing are deployment acceptance checks.
