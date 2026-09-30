> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Public frontend unification and motion refinement

Historical implementation snapshot. Later route, legal-page, and interaction changes are recorded in [the final brand-pages report](public-brand-pages.md); earlier pending items and uncommitted-state statements describe the time of that inspection.

Local follow-up on `dev`, 2026-09-05. Preserves the previous uncommitted public milestone. No commit, push, merge, deployment, backend business change, authentication change, dependency addition, or lockfile change.

## One application and development workflow

Inspection confirmed that `frontend/src/main.jsx` already creates one React root and one BrowserRouter. The existing route tree already places `/`, `/academy`, and `/floor` beneath PublicLayout, with `/login` and all `/admin/*` routes separate. No duplicate root/router/application or extra dev server was introduced. `vite.config.js` now explicitly states `appType: 'spa'`; port 5174, strict-port behavior, and production API validation are preserved.

From the repository root, use two terminals:

```powershell
# Terminal 1
cd backend
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --port 8000
```

```powershell
# Terminal 2
cd frontend
npm run dev
```

Open **http://localhost:5174/**. The root README documents first-time setup separately, so normal startup does not recreate environments or overwrite existing database/environment settings. The backend API root is not the website.

## Legacy-site audit and decision

Removed `landing/index.html` and `landing/join.html`, then their empty directory. Before removal, `rg` searched repository references, hidden configuration, documentation, CI, backend, and frontend sources, excluding dependency/build/Git internals. The directory contained only those two self-contained HTML files:

- No external local images, fonts, scripts, or other assets to migrate. Both used external Google Fonts, inline CSS, and inline geometry; current React pages use the system font stack and their own geometry.
- No analytics tags, tracking integration, or hosting/deployment configuration.
- The index linked to the join page; join linked back to index. No active React, backend, or CI code loaded either file.
- The join script posted the existing supported fields to `/api/v1/leads` using a hardcoded local API URL. The React forms already replace that behavior through the shared environment-aware client.
- The root and `apps/web` READMEs referenced the static pages as current entry points. Those instructions are replaced with the main frontend workflow. `frontend/README.md` and the original milestone's follow-up are updated too.
- The old title/tagline and capital/risk/discipline principles are represented by current brand metadata, footer, and philosophy. Old founder track-record claims, sample statistics, placeholder social links, and implied operational Floor membership were not copied into the new site.
- Historical business context worth retaining for future content review: the join page described a Ranchi office, in-person enrollment/payment, and office visits arranged by phone; it described a planned monthly, in-office Floor membership. These details are recorded here rather than reintroduced as current availability claims. Reconfirm them before publishing location or membership details.
- The former disclaimer described an individual's trading brand, no third-party fund management, and no investment solicitation. The current site retains a trading-risk statement and personal-capital boundaries; approved public legal documents remain a separate follow-up.

The remaining textual references to the removed filenames are historical audit notes in this report, not links or runtime dependencies. Generic backend Lead docstrings referring to a “landing page” describe the public lead flow and do not reference files; they were left unchanged. No competing public homepage remains. No external deployment settings were modified.

## Motion architecture

`PublicMotion.css` centralizes public timing: 160ms fast feedback, 260ms standard interaction, 520ms reveals, with separate response and page easing curves. The decorative path draws once over 2.8 seconds. No continuously looping animation, motion library, `transition: all`, custom cursor, or scroll interception.

- Floating header: contained width, 20px desktop/12px mobile top offset, translucent background, bounded backdrop blur, border/shadow. A pseudo-element compresses visually after scroll while the header's layout height remains fixed. One passive scroll listener; no admin header changes.
- `InteractionArrow.jsx`: one persistent SVG shared by action links, enquiry submit buttons, header CTA, and product card CTAs. Shaft scale and head translation extend it without icon replacement or layout shifts. Label, background, border, press, keyboard-focus, and disabled behavior share the same system.
- Product cards: each remains one link, with no nested controls. Academy has three numbered progression planes; Floor has a receding grid and integrated Coming Soon badge. Pointer changes use refs, CSS properties, and a cancellable animation frame rather than React state. Rotation is limited to 1.5 degrees for Academy and 2 degrees for Floor per axis; pointer exit/cancel/blur resets it. Fine-pointer/hover gates and reduced-motion CSS protect touch and motion-sensitive users.
- `Accordion.jsx`: replaces existing FAQ disclosures only; independent open states preserve previous behavior. Semantic buttons inside H3 headings, stable generated IDs, `aria-expanded`, `aria-controls`, labelled regions, and immediate `inert`/`aria-hidden` on collapse. Grid rows interpolate intrinsic content height; no fixed max-height. The plus contracts to a minus.
- Hero and section reveals: short, small-distance entrance with light staggering, visible content by default, optional IntersectionObserver enhancement. Route changes mount the next hero coherently; hash navigation moves and focuses its target and can be repeated. Missing IntersectionObserver does not prevent content or forms from rendering.
- Visibility listener pauses decorative/reveal animation while the document is hidden. Listeners, observers, and pending pointer frames clean up on unmount. A public-only flow-root prevents the floating-header margin from exposing the light admin page background.

All new styling uses public-prefixed selectors. Admin layout, authentication, and all existing route children remain unchanged. Enquiry request payloads, validation, pending guard, and success/error logic are preserved; only the shared arrow and anchor focus target changed.

## Verification

- Started the normal `npm run dev` command in `frontend/`; it advertised `http://localhost:5174/` and rendered the WOLVSTREET homepage at `/` without the old static files.
- Production build: `npm run build` with process-local `VITE_API_BASE_URL=https://api.example.invalid/api/v1`, the repository's existing non-live CI fixture. Passed without build warnings. This fixture is not production configuration.
- `npm run lint`: passed.
- `node --test tests/*.test.mjs` inside frontend: six passed, including existing auth/return-destination regressions and public lead-contract test. Subprocess access was permitted for Vite/Node on Windows.
- Direct browser entry and refresh verified `/`, `/academy`, `/floor`, and `/login`. Direct `/admin/students` correctly redirected to `/login`; refreshing that login view worked. Authenticated admin operations were not exercised, as permitted by the scope. No public navigation appeared on login.
- Desktop keyboard: Tab reached header links and CTAs with visible outlines; Enter navigated. Tab reached the Academy card as a single outlined link and Enter opened Academy. Mobile Enter/Space opened the menu, Tab navigated its links, Enter selected Floor, and Escape collapsed it and returned focus to its button. Active Academy link exposed `aria-current="page"`.
- Header layout measurement: 88px height and hero document-top 108px both before and after scroll; header stayed at 20px desktop. Mobile header top was 12px. The initially observed light margin strip was fixed and visually rechecked.
- Accordion: Enter expanded, Space collapsed, Tab moved to the next question. Controls matched panel IDs. Closed panels had zero height, `aria-hidden="true"`, and `inert`. At 360px, the long evaluation answer panel and text had equal rendered height (200.4px), with no clipped answer.
- Responsive browser checks: no horizontal document overflow on any of the three public routes at 360px. Also visually inspected 390px mobile hero/menu and 1440px desktop header/product composition. Cards contain no nested links/buttons.
- Reduced motion: browser tools do not expose OS/media emulation. A temporary local HTML harness applied the exact reduced-motion CSS declarations and stubbed the reduced-motion media branch; it also removed IntersectionObserver. Computed hero/chart animation was `none`, card transform was `none`, transition duration was `0s`, chart offset was zero, and all sections remained visible. Accordion opened immediately, and a harness probe confirmed the actual anchor code requested `instant` scrolling and focused the enquiry section. The OS setting itself was not changed or claimed tested. Temporary harness files were removed.
- A transient React effect-dependency warning appeared during hot reload while editing. A fresh browser page showed no console warnings/errors; repeated enquiry links correctly focused the enquiry section. Keyboard submit on the empty form invoked native validation, and both product cards navigated with Enter. No live form submissions, database writes, or backend tests were needed for this frontend-only refinement.
- Tracked and new-file whitespace checks and final scope review completed. Backend, admin implementation, authentication, package manifest, and lockfile have no diff. Previous milestone changes remain intact.

## Remaining production requirements

There is no frontend deployment configuration surface in this repository; `infra/docker-compose.yml` only provisions local PostgreSQL. No platform was invented. A future host must serve `frontend/dist`, resolve real asset files normally, and serve `index.html` for unmatched frontend navigation paths, including `/academy`, `/floor`, `/login`, and `/admin/*`. API routes and API error responses must not receive that HTML fallback. Configure the real HTTPS API prefix and backend CORS for the chosen origin. No local implementation blocker remains.

The prior release follow-ups still apply: staging persistence check when preparing release, approved legal pages, confirmed availability/location content, and canonical/prerendered social metadata once a real host/domain is selected.

## Focused visual polish — 2026-09-05

This follow-up changes only `frontend/src/pages/public/PublicLayout.jsx`, `Public.css`, `PublicMotion.css`, and this report. All earlier uncommitted work remains on `dev`. No new pages, content milestone, dependencies, routing changes, backend changes, lead mutations, or admin styling changes.

### Visual changes

- Header and footer share `BrandWordmark`, rendering the entire WOLVSTREET label in the existing 800-weight, uppercase, .015em-spaced treatment. Removed the lighter STREET span. Both links retain the accessible name “WOLVSTREET home”; the decorative accent square is hidden from assistive technology. Mobile uses the same component and stays on one line.
- Ordinary header navigation is 15px with 1.5 line height. The enquiry CTA stays distinct at 14px/600 weight, and the wordmark retains the strongest weight. The navigation collapses at 900px rather than compressing these labels at tablet widths. The mobile button remains 44px square; menu links have at least 46px targets.
- Floating header shell and mobile menu panel now have zero corner radius. Contained width, top offsets, blur, border, shadow, opacity, and fixed-height scroll behavior are preserved.
- Only ordinary navigation links receive a 1px accent underline with left-origin scaleX expansion/retraction using the existing 260ms motion token. Fine-pointer hover and keyboard focus reveal it. Current routes retain it via aria-current="page", while the focus outline remains independent. Wordmark and enquiry CTA do not receive the underline. Touch-only hover is excluded by the existing hover/fine-pointer media gate; active/focus states remain available.
- Shared public button tokens replace the all-ivory hover treatment. Primary buttons keep near-black labels on amber/cyan fills and shift the fill slightly toward white on interaction. Ghost and header CTAs keep ivory labels on opaque near-black fills, shifting to a slightly lighter dark surface with an accent border. This preserves contrast throughout the transition rather than cross-fading both foreground and background between opposing palettes.
- Disabled/loading action buttons use an opaque muted surface with near-black text instead of fading the whole control. Their label/arrow motion remains disabled. All arrow strokes inherit the label colour. Existing arrow extension, press compression, card tilt, accordion expansion, reveals, and reduced-motion fallbacks remain intact.

### Audit and verification

- Audited accent primary links/buttons, secondary/outline CTAs, header/mobile enquiry CTA, Academy and Floor submit controls, both product-card CTAs, and Academy accordion triggers. There is no separate light-button variant in the current pages; the previous whitening hover states were removed.
- Actual browser pointer-hover checks confirmed the navigation underline expands to scaleX(1) and retracts to scaleX(0). Actual primary hover retained near-black label/arrow; actual secondary/header hover retained ivory label/arrow on the dark fill. Visually inspected homepage header at top and after scroll, both product-route active indicators, primary/secondary hover states, and open mobile navigation.
- An isolated temporary visual fixture reused the exact public CSS and mapped state pseudo-selectors to fixture classes for deterministic default/hover/focus/pressed colour checks. Native disabled buttons covered disabled/loading appearance without sending leads. Computed foreground/background contrast: amber primary 9.88:1 default and 10.78:1 interactive; cyan primary 10.11:1 default and 11.00:1 interactive; outline/header 15.20:1 default and 12.97:1 interactive; disabled/loading actions 6.82:1. All sampled arrows matched label colour. These ratios cover the opaque button surfaces, not a full-site accessibility certification.
- Product-card labels/arrows retained their respective amber/cyan colours on dark surfaces; the Academy accordion hover remained amber on dark, and Academy form submit retained dark ink on amber. Shared tokens cover the corresponding Floor form. Form submission logic was not changed or exercised against live data.
- Browser measurements at 360, 390, 430, 768, 1024, 1280, and 1440px showed no horizontal overflow in the sampled layouts. Desktop navigation had clear separation from the wordmark at 1024/1280px. At 768px the menu button was visible and closed navigation was display:none. At 390px, Enter opened the rectangular panel, Tab reached an outlined/underlined link, and Escape closed the panel and returned focus. Closed menu links were not exposed in the accessibility tree.
- A 720x480 viewport checked the reflow equivalent of halving a 1440x960 desktop viewport; the menu collapsed and CTA content fit. The in-app browser rejected zoom keyboard shortcuts, so actual 200% browser zoom was not exercised. Physical touch-device testing was not performed; hover gating was reviewed in source.
- Reduced-motion visual fixture applied the exact reduced-motion declaration block. The hover underline showed its final expanded matrix with zero transition duration; controls and loading states had zero transition duration. OS preference switching was not available. Both fixture HTML files and the generating script were removed after verification.
- `/`, `/academy`, and `/floor` rendered. Existing `/login` rendered with zero public shells, and direct `/admin/students` redirected to `/login`. No browser console warnings/errors observed. Authenticated admin end-to-end testing was not performed; admin implementation, authentication, backend, package manifest, and lockfile have no diff.
- `npm run build` passed using the repository's existing process-local non-live CI API fixture (`https://api.example.invalid/api/v1`), without build warnings. `npm run lint` passed. `node --test tests/*.test.mjs` passed all six tests. Final tracked/new-file whitespace checks passed; only routine Git line-ending notices remain.

No visual defect remains from the requested polish checks. Actual 200% browser zoom, OS reduced-motion preference switching, and physical touch hardware remain manual verification limits. Existing production API/hosting/legal-content follow-ups are unchanged. Nothing was pushed, merged, deployed, or opened as a PR.
