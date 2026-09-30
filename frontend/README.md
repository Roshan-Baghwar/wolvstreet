# WOLVSTREET frontend

The WOLVSTREET website: React 19, Vite and React Router, plain CSS, one self-hosted typeface (Archivo). It is built on **C3 — WOLVSTREET Experimental**, recovered from the approved visual DNA preview. Conventions are in [docs/frontend/02-c3-frontend-foundation.md](../docs/frontend/02-c3-frontend-foundation.md).

In September 2026 the frontend was reset. The previous public pages, login and admin console were removed, not migrated. The backend is unchanged. Later tasks rebuild each page on this foundation.

## Structure

```text
src/
  main.jsx               entry: foundation styles, then the app
  app/App.jsx            route table
  layouts/SiteLayout     skip link, header, main, footer; wordmark grid variables; reveals
  pages/                 Home, Academy, AcademyEvent, EnvironmentPage (Lab, Floor, Mind, Desk), About, Access, NotFound
  components/
    brand/               Wordmark and its measured letter geometry
    navigation/          SiteHeader, SiteFooter
    actions/             ButtonLink, TextLink
    home/                homepage sections: opening, structure (WO·LV·ST·RE·ET), Academy open door, principles, Desk
    academy/             the linked Academy calendar and the event page's date and registration-state rules
    page/                PageIntro, Facts (the C3 environment plane)
  content/site.js        navigation, environments and working copy
  content/home.js        homepage working copy
  content/academy.js     Academy working copy
  hooks/                 useReveal, useDocumentTitle, useUpcomingEvents, usePublicEvent
  styles/                fonts, tokens, base, motion
  api/client.js          the single backend seam (VITE_API_BASE_URL)
  api/academy.js         public Academy events (GET /academy/events, GET /academy/events/{slug})
tests/                   node:test: SSR rendering, foundation rules, API client, Academy events and pages
```

## Routes

`/`, `/academy`, `/academy/events/:slug`, `/lab`, `/floor`, `/mind`, `/desk`, `/about`, `/access`; any other path renders Not found. Lab, Floor, Mind and Desk are environment planes generated from `content/site.js`; Academy has its own pages.

The Academy pages read only the public Academy API and show only fields of its public schemas. Event times are stated in the event's (or session's) own timezone, always named. Registering needs participant sign-in, which does not exist yet: the event page's Register / Join waitlist action leads to `/access` and says so.

## Local development

```powershell
npm install # only if dependencies are missing
npm run dev
```

Open **http://localhost:5174/**. The port is strict. `/api` is proxied to the backend on port 8000. `VITE_API_BASE_URL` includes `/api/v1`; see `.env.example`.

## Verification

```powershell
npm run lint
node --test
npm run build
```

Production builds require an explicit HTTPS `VITE_API_BASE_URL`. CI compiles with the non-live `https://api.example.invalid/api/v1`, which is not a release configuration. Hosting must fall back to `index.html` for deep links.
