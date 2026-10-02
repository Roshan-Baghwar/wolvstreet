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
  api/client.js          the single backend seam (same-origin /api/v1)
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

Open **http://localhost:5174/**. The port is strict. `/api` is proxied to the backend on port 8000 with the browser's `Host` header kept, so the backend's default `APP_ORIGIN` (`http://localhost:5174`) matches. The API base is the relative `/api/v1`; there is no API URL to configure and no CORS.

## Verification

```powershell
npm run lint
node --test
npm run build
```

Builds need no API configuration. Hosting must route `/api/*` on the same host to the backend (passing `Host` through) and fall back to `index.html` for deep links.
