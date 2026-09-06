# Public frontend milestone

Historical implementation snapshot. Later route, legal-page, and interaction changes are recorded in [the final brand-pages report](public-brand-pages.md); earlier pending items and uncommitted-state statements describe the time of that inspection.

Implemented locally on `dev`, 2026-09-05. The initial working tree was clean on `main`; switched to the established `dev` branch before edits. No commit, push, PR, merge, or deployment.

## Changes

- `frontend/src/app/App.jsx`: three public routes under a shared layout; existing login, protected admin routes, and fallback preserved.
- `frontend/src/pages/public/PublicLayout.jsx`: shared navigation, mobile menu, footer, buttons, headings, two product cards, decorative SVG geometry, page titles/descriptions, scroll state, route focus, and cleaned-up IntersectionObserver/listeners.
- `frontend/src/pages/public/Home.jsx`: ecosystem hero, exactly two product cards, four operating principles, focused Academy CTA.
- `frontend/src/pages/public/Academy.jsx`: complete three-month overview, suitable audiences, high-level progression, training principles, accurate fee/evaluation FAQ.
- `frontend/src/pages/public/Floor.jsx`: coming-soon preview, trading-gym concept, planned experience, personal capital/responsibility boundaries.
- `frontend/src/pages/public/EnquiryForm.jsx`: shared real API submission, labelled required fields, whitespace validation, loading, synchronous duplicate guard, success, and understandable errors.
- `frontend/src/pages/public/Public.css`: public-scoped dark surfaces, ivory typography, amber Academy/cyan Floor accents, responsive layouts, pointer-capable card lighting/tilt, keyboard focus, reduced-motion fallbacks. No admin CSS edits.
- `frontend/src/api/leads.js`: additive public create helper using the existing client.
- `frontend/index.html`, `frontend/public/wolvstreet.svg`: default brand metadata and simple typographic favicon; no invented production domain.
- `frontend/tests/publicLeads.test.mjs`: public request contract and failure regression.
- `frontend/README.md`: active routes, setup, verification, API contract, hosting notes.

No backend, dependencies, lockfile, authentication, admin implementation, or legacy landing files changed. No image or animation dependencies added. Existing system font stack avoids external font requests. Decorative geometry contains no live or fabricated market data. Academy status says three-month programme rather than assuming admissions are open.

## API contract

Inspected `backend/app/schemas/lead.py`, `backend/app/api/routes/leads.py`, and `backend/app/models/enums.py`. Public POST accepts `full_name`, `email`, `phone`, nullable `interested_in`, and nullable `message`; the two enum values are `academy` and `wolvs_floor`. The route persists a Lead and returns 201. No source/product fields were invented. Existing `VITE_API_BASE_URL` and shared client behavior are reused.

The frontend integration is complete against that contract. Live backend/database persistence was not exercised. Browser submissions used an isolated local HTTP fixture with no persistence, verified both exact product values, and were never sent to a production API. Temporary fixture file and process were removed/stopped.

## Verification executed

- `npm run lint`: passed.
- `node --test frontend/tests/*.test.mjs` from repository root: 6 passed, including existing auth-expiry, safe return-destination, and attendance tests, plus new lead test. Initial sandbox attempts failed with subprocess EPERM; rerun with permitted subprocess access passed.
- Production `npm run build` with the repository's existing CI fixture `VITE_API_BASE_URL=https://api.example.invalid/api/v1`: passed, no build warnings. Initial unconfigured production build correctly rejected the missing HTTPS API URL. The fixture was process-local and was not saved as deployment configuration.
- Browser: direct loading and navigation for `/`, `/academy`, `/floor`; one H1 per public page; exactly two homepage product links; mobile menu expansion and Escape dismissal; Academy anchor scrolling; native required-field focus; evaluation FAQ disclosure.
- Browser layout measurements: no horizontal document overflow at mobile 360/390/430, tablet 768, desktop 1280/1440, and wide 1920 widths sampled across the public pages. Home cards share a row at tablet/desktop and stack at mobile. Visually inspected desktop homepage, all three mobile heroes, and mobile enquiry form. This is not a comprehensive physical-device or assistive-technology audit.
- Browser form fixture: Floor loading/disabled submit and success; Academy required validation, API error, retained input, corrected retry, and success. Captured requests contained only supported fields. No automatic request retry implemented. The endpoint has no idempotency key, so the local guard cannot prevent duplicates across tabs or ambiguous network retries.
- Browser unauthenticated checks: `/admin`, `/admin/students`, `/admin/evaluations`, `/admin/enrollments/test/evaluation`, `/admin/finance` redirect to existing `/login`. Authenticated admin operations were not exercised; implementation and auth remain unchanged.
- No public page console warnings/errors observed before deliberate API error testing. Reduced-motion and pointer gating reviewed in source; OS preference switching was not performed.
- Final tracked and new-file whitespace/diff checks completed. Only public milestone files and this documentation changed.
- Backend tests not run because no backend code changed. No new packages installed.

## Follow-ups before any future release

1. Supply the real HTTPS API URL and verify one disposable Academy and Floor submission against a staging database, including appearance in admin Leads.
2. Confirm the future host's SPA deep-link fallback and backend CORS configuration. The subsequent unification removed the superseded static files; see [the refinement report](public-frontend-refinement.md). No external deployment was changed.
3. Add approved public privacy, terms, and risk documents/routes. No usable public legal routes exist in the active router, so the footer omits those links rather than creating dead destinations. Internal authenticated consent documents are not public legal pages.
4. Confirm admissions/launch details before publishing any availability claims. No launch date, admissions-open claim, or detailed unsupported syllabus was added.
5. Current SPA titles/descriptions update on route navigation; social crawlers that do not execute JavaScript see the shared entry metadata. Per-route prerendered/social metadata can follow when hosting and the real canonical domain are known.
