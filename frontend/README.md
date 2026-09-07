# WOLVSTREET frontend

The active React + Vite application serves the public website and the existing Academy admin application. Use npm and the existing lockfile. `apps/web` remains a future architecture placeholder. The superseded static site has been removed; this is the only active public application.

## Routes

- `/`: WOLVSTREET ecosystem homepage
- `/academy`: three-month programme and Academy enquiry
- `/lab`: WOLVS Lab membership and enquiry for Academy students and graduates
- `/floor`: planned Floor experience and interest registration
- `/desk`: WOLVS Desk, WOLVSTREET’s planned internal proprietary trading operation and risk-governance concept
- `/careers`: early expressions of interest for three planned roles
- `/about`, `/contact`, `/faq`: brand information, general/product enquiries, and answers
- `/terms-and-conditions`, `/privacy-policy`, `/refund-policy`, `/risk-disclosure`: legal drafts
- `/login`, `/admin/*`: existing authentication and protected administration

Public components and scoped styles live in `src/pages/public/`. Admin components, styles, authentication, and route children remain separate.

## Local development

```powershell
npm install # only if dependencies are missing
npm run dev
```

Open **http://localhost:5174/** for the WOLVSTREET homepage. Vite uses port 5174 and SPA fallback for direct links and refreshes. Start the backend in a separate terminal as described in the [root README](../README.md). Copy `.env.example` to a local environment file when needed. The existing API client reads `VITE_API_BASE_URL`, including `/api/v1`; its development fallback is the local backend on port 8000.

## Verification

```powershell
npm run lint
node --test tests/*.test.mjs
npm run build
```

Production builds require an explicit HTTPS `VITE_API_BASE_URL`. The repository CI uses `https://api.example.invalid/api/v1` for compilation only. That fixture is not a deployable API configuration. Set the actual API URL before a release. No production domain is assumed by public metadata.

Hosting must serve the SPA entry for public and admin deep links. Deployment remains outside this milestone.

## Lead capture

All public enquiry forms call `POST /api/v1/leads` through the existing API helper, with `full_name`, `email`, `phone`, optional `message`, and `interested_in` (`academy`, `wolvs_floor`, or null for general enquiries). Lab enquiries use `[WOLVS Lab enquiry]` and Careers submissions use `[Career: <role>]` at the start of the message so the current backend contract remains valid. Career applicants select one of the three published roles and provide a text summary; there is no public file upload. Success appears only after the request succeeds; the synchronous submission guard prevents repeated in-flight submissions in the same form. The endpoint has no idempotency contract for retries after uncertain network outcomes.

See `../docs/public-frontend-milestone.md` for the implementation and verification report, including limitations and release follow-ups.

See [the refinement report](../docs/public-frontend-refinement.md) for the floating header, shared motion system, and legacy-site removal.

The expanded public brand pages, legal draft assumptions, verification results, and pre-deployment checklist are documented in [public-brand-pages.md](../docs/public-brand-pages.md).

Lab membership pricing is shared in `src/pages/public/labContent.js`. No Lab or Careers backend enum, checkout, hiring workflow or automatic admission was added.
