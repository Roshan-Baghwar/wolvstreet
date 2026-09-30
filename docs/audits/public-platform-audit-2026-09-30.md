## WOLVSTREET Public Platform Audit

### 1. Repository checkpoint

- **Branch:** `dev`
- **HEAD:** `7317a0e8e1834bafb90f133204a35e42850ee473` (merge of PR #68, mobile menu reflow fix)
- **Working tree:** clean apart from the untracked `.claude/` folder, which was already there before the audit. `Claude outputs/`, `test_db.sqlite` and `frontend/dist` are git-ignored.
- **Relevant recent commits:**
  - `afe9971` mobile menu reflow fix
  - `ec7cb8e` and `5f49f83` C3 correction work
  - `a1590c7` Academy public experience
  - `24b824d` CI cleanup
  - `af728b7` and `0d23462` institutional homepage
  - `a6bbe37` and `e0e8e20` doc hierarchy (C3 above the UX spec)
- **Validation I ran:**
  - `oxlint`: clean.
  - `node --test`: 41 of 41 passed.
  - Production build: succeeded (265 kB JS / 83 kB gzip, 20 kB CSS). I wrote the output to my scratchpad so `frontend/dist` wasn't touched.
  - Live browser sweep at 320, 390, 820, 1024 and 1440px, with no backend running.

### 2. Executive assessment

The **public institutional surface is coherent, honest and C3-consistent**. The homepage and the Academy discovery pages are production-quality in structure. Their copy is working copy, not approved copy.

The **Academy backend is mature**: events, sessions, registrations with capacity and waitlist, attendance with correction audit, resources, reporting, and public, participant and admin APIs, all well tested.

**The first participant journey cannot work end-to-end yet, and the frontend is not the reason.** The backend creates an account on `POST /auth/register` and then discards the verification token (`backend/app/api/routes/auth.py:35-37`). Login requires a verified email (`deps.py:56`, `identity.py:80-92`). So no self-registered person can ever sign in. Email delivery, resend and abuse protection are the real critical path.

Lab, Floor, Mind, Desk and About are **placeholder planes**. Access is an **honest placeholder**. No scope leakage reaches the public site. There is one stale repo README that contradicts v2 (§12).

### 3. Route inventory

| Route | What the user sees | Maturity | Notes |
|---|---|---|---|
| `/` | Wordmark, definition from the S, WO·LV·ST·RE·ET structure, Academy open door with live events, Method, Desk ink plane, footer | **Production-quality structure**, working copy | Event rows on the homepage are **not links** (see §4) |
| `/academy` | Intro, "Open" facts and formats, calendar (all upcoming events), method and pillars, boundaries, onward link to Lab | **Production-quality structure** | No public resources, filters or past events (none are required yet) |
| `/academy/events/:slug` | Back link, title, state, facts (date, time, named timezone with offset, format, delivery, closes), registration panel, about, sessions | **Production-quality**; registration is deliberately stubbed | CTA goes to `/access` and says sign-in is not open. Loading, error with retry, and 404 states all verified |
| `/lab`, `/floor`, `/mind` | One environment plane: label, name, status, line, 3 facts, "All environments" | **Placeholder** | Content issues listed in §4 |
| `/desk` | The same plane on ink | **Placeholder** | Labelled "05 · Operate", which numbers Desk as a fifth product (see §4) |
| `/about` | One line and "Begin with the Academy" | **Placeholder** | Repeats the homepage statement |
| `/access` | "Participants · Access · Not yet open" and "Explore the Academy" | **Honest placeholder** | See §7 |
| `*` | "404 · Not found" and a return link, inside the shell | **Adequate** | |

There is no SSR or prerender: `index.html` has an empty root. UX §19.1 wants pages that read as documents without JavaScript. That depends on a rendering decision that is still open (Q-01), so I class it as deferred, not a defect.

### 4. Homepage audit

All six intended sections are present and in order. `render.test.mjs` asserts the section order and the absence of banned claims.

1. **Identity.** Wordmark, then "is building a modern organization…" starting at the S, then two in-page actions. Correct C3 composition.
2. **Organisation.** "Four public environments. One internal operation." Pairs are measured from the wordmark, Desk sits apart on ink, and each environment shows an honest status (Open · In development · Planned · Planned · Internal).
3. **Academy open door.** Real data from `GET /academy/events`, with calm loading, empty and error states.
4. **Method.** Six principles traced to v2 §2 and §56.
5. **Desk.** Conduct and nature only. No figures, and it is honestly "Planned".
6. **Footer.** Mark, the structure again, and a conduct note.

**No fabricated claims, metrics, prices, testimonials or future layers.** The homepage does establish a coherent institutional identity.

**Defects and inconsistencies, with evidence:**

- **Homepage event rows are not links.**
  - `AcademyOpenDoor.jsx:141-162` renders `<h4>{event.title}</h4>` with no link.
  - `components/academy/EventList.jsx` is a near-duplicate that does link.
  - A visitor sees a real event on `/` but can't open it.
- **Floor "Environment: Physical and virtual"** (`content/site.js`). v2.1 §26 says Floor is primarily physical and that a virtual form is open (PD-3). This states an undecided point as fact.
- **Lab "Admission: By enquiry".** No enquiry route exists anywhere on the site: no contact page and no mailto. This is a dead-end promise.
- **Lab method is written as "Learn · Practise · Apply · Review · Demonstrate".** v2 §12 has six steps and includes **Understand**.
- **Mind "Relationship: Supports every environment" / "across every stage".** This is defensible from v2 §1. But v2.1 §37 says Mind is independent and that joining Lab creates no Mind relationship, so the phrase slightly implies a cross-product link. It needs a wording decision, not a code fix.
- **Desk "Public role: Conduct, research, careers".** v2 §30 says conduct, principles, governance and careers. There is also no Careers page.
- **Spelling is inconsistent.** "organization" appears in the statement, `About.jsx` and `index.html`, while "organisation" is used everywhere else. "Practice" is used as a verb for Floor, while "Practise" appears in Lab.
- **Numbering.** `EnvironmentPage` labels Desk "05 · Operate". That numbers Desk as a fifth product, which v2 §48 and UX §9.3 say must not happen.
- **No risk statement or impersonation notice** in the footer (UX §10.5, FQ-25). This needs legal copy, so it isn't a code defect.

### 5. Academy audit

**Frontend**

- **Listing** (`useUpcomingEvents`):
  - Keeps only events that are published, scheduled and not yet ended, soonest first.
  - Has an 8s timeout and retry.
  - The loading, empty and error states are stated in plain words, never faked.
  - There is no client filtering or sorting beyond that.
- **Timezones:**
  - Naive backend instants are read as UTC (`api/academy.js:parseInstant`).
  - Times are always shown in the event's or session's own zone, with the zone named and its offset (DST-aware).
  - There is no conversion to the visitor's clock. That is a deliberate decision recorded in the README. UX §21 prefers "user's zone with the event zone stated", which is an open choice, not a defect.
- **Registration state** (`eventDetail.js:registrationState`):
  - Derived only from `status`, `registration_open` and `capacity_state`. There are no counts or countdowns.
  - "Register" and "Join waitlist" both link to `/access`, with an honest note.
- **Not consumed:** `GET /academy/events/{slug}/resources`. The public resources endpoint exists but the event page doesn't show them (UX §14.1 lists "public resources").
- **Duplication:** there are two registration-state vocabularies (`availabilityLabel` in `home/eventFormat.js` and `registrationState`) and two event-row components.

**Backend contract** (all under `/api/v1`)

- **Public, no auth:**
  - `GET /academy/events?status=published|cancelled|completed`: no pagination, no type, mode or date filters, and an N+1 build.
  - `GET /academy/events/{slug}`
  - `GET …/{slug}/sessions/{id}`
  - `GET …/{slug}/resources`
  - Schemas carry `registration_open` and `capacity_state`. There are no counts, join data or hosts. A test guards against private fields.
- **Participant (bearer token, verified account):**
  - `POST /academy/me/registrations {event_id}` returns 201, or 200 when idempotent or reactivated. It returns 409 with a specific reason code when the event is full, not open or closed.
  - `GET /academy/me/registrations` returns upcoming, past and cancelled.
  - `GET …/{id}` returns the detail with the event and attendance.
  - `POST …/{id}/cancel`
  - `GET /academy/me/attendance`
  - `GET /academy/me/events/{event_id}/resources`, addressed by UUID, while the public one uses the slug.
  - `GET /academy/me/sessions/{id}/join` works for confirmed registrants only.
  - The participant record is created on first registration and never at account creation. This matches BR-4.
- **Admin (ADMIN role only; STAFF is deliberately excluded):** full event, session, registration, attendance, resource and report lifecycle.

**Operational gaps**

- No "my registration for event X" endpoint. The event page would have to scan `/me/registrations` to show "You're registered".
- No participant suspend endpoint, although suspension is enforced.
- No attendance-audit read API.
- No hosts field. The Engineering State doc mentions hosts.
- IANA timezone strings are not validated.
- The admin can register a user who hasn't verified their email.

### 6. Identity + authentication audit

**Implemented**

- `UserAccount`: email, bcrypt hash, name, status (active/disabled), `email_verified_at`.
- `UserRole`: roles are member, staff, mentor and admin, and are non-hierarchical.
- `EmailVerificationToken`: stored as a SHA-256 hash with a 24h lifetime and single use.
- Endpoints:
  - `POST /auth/register` returns 202 with an identical body for existing and new addresses, so accounts can't be enumerated.
  - `POST /auth/verify-email`
  - `POST /auth/login` and `/auth/token` return one 401 for every failure, including an unverified account.
  - `GET /auth/me`
- JWT is HS256 with `sub` and `exp` only, 12h by default. Production config is hardened.

**identity ≠ membership ≠ authorisation is genuinely enforced**

- AST import guards stop the identity layer from importing product modules.
- There is no `ProductMembership`.
- Academy ownership lives in `core/academy_access.py`, and records you don't own return 404.

**Missing for the first participant journey, in blocking order**

1. **Email delivery.** The token is discarded, so verification and therefore login are impossible for anyone who self-registers.
2. **Resend verification.** Without it, an address claimed by an unverified registration can't be reclaimed.
3. **Rate limiting and abuse protection** on register, login and verify.
4. **Password reset.**
5. **A session model decision.** The options are a bearer token in `localStorage` or cookies. It is tied to the Portal location decision (FQ-01, PD-8). No frontend auth code exists, so this is still free to decide.
6. **A return-to-intent mechanism** (UX §13.3). Carrying the intent through verification is FQ-21.
7. **Academy OQ-4 acknowledgement**, which decides whether the confirm step needs a consent.

**Naming note.** Self-registration grants the platform role `MEMBER` (`services/identity.py:156`). The word "member" is also Lab's product term. It is harmless in code, but could blur "identity ≠ membership" in future UI or docs.

**The docs lag the code.**

- `identity-and-authentication.md`, `authorization-boundaries.md`, `identity-product-participant-boundary.md` and `Phase2_Engineering_State.md` all still say Academy is not built, public registration doesn't exist, or the Alembic head is `67d220efa493`. The actual head is `3ae223a8368d`.
- `authorization-boundaries.md:196` cites a test that doesn't exist.
- Product Architecture §64 says the Academy public event pages are "not yet built". They are built.

### 7. Access audit

**What exists:**

- A single `/access` plane: "Participants · Access · Not yet open".
- The line "Participant access opens with the environments. The Academy can be explored without an account."
- One button, "Explore the Academy".
- In the header, Access is the C3 button, blue when it is the current page.

**Correct:**

- There is no Sign up, Log in or "Join", and no generic account creation.
- Nothing implies an account is something you acquire for its own sake.

**Missing against the intended model:**

- There is no statement of the contextual routes:
  - Academy → register for an event
  - Lab → apply (by enquiry for now)
  - Floor → authorised access
  - Mind → participant management
  - Staff → internal
- There is no line saying one WOLVSTREET account works across environments (UX DD-20).
- "Participants" as the label excludes staff and admin.

**Mental-model risk:**

- "Opens with the environments" is vague, and a visitor may read it as "a login is coming". It doesn't explain that accounts are created when you take an action that needs one.
- The event page CTA loops: Register → Access → "Explore the Academy" → back to the event. It is honest, because the event note explains it, but it is circular.

### 8. Frontend architecture audit

**Good foundations to keep:**

- `SiteLayout`, which exposes the wordmark grid as CSS variables.
- `SiteHeader`, `SiteFooter`, `Wordmark` with `wordmarkGeometry`.
- `ButtonLink` and `TextLink`.
- `PageIntro` and `Facts`.
- The single API seam (`api/client.js`, with `ApiError` and reason codes).
- The `use*Event*` hooks (abort, timeout, retry).
- Content modules kept separate from components.
- Tokens, and a `useReveal` hook that yields to reduced motion.
- The production build refuses a non-HTTPS API URL.

**Over-generalisation and coupling:**

- `EnvironmentPage` generates Lab, Floor, Mind and Desk from one data object. That was right as scaffolding, but each will need its own page (the UX spec's six questions).
- Academy reaches into the home folder:
  - `pages/Academy.jsx` imports `home/PrinciplesSection.css` and `pages/Home.css`.
  - `EventList.jsx` imports `home/AcademyOpenDoor.css`.
  - The shared event formatting lives in `components/home/eventFormat.js`.
- `.ws-split`, `.ws-home-section` and `.ws-principles` are really shared section primitives, but they live in Home and Principles CSS.

**Duplication:**

- `EventListing` and `EventRow` in `AcademyOpenDoor.jsx` duplicate `academy/EventList.jsx`.
- `availabilityLabel` duplicates `registrationState`.
- There are two identical ledger renderings: `PrinciplesSection` and the `Ledger` in `Academy.jsx`.

**Dead or stale code:**

- No dead frontend modules found.
- The Vite `/api` proxy is unused, because the default base URL goes straight to `:8000`. This is harmless.
- Outside the frontend:
  - `apps/web/README.md` references a retired admin app, a lead flow and a missing `docs/architecture/target-architecture.md`.
  - `backend/app/api/v1/README.md` lists legacy targets (leads, trades, posts).
  - `packages/*` are README-only placeholders.

### 9. C3 visual-system integrity

**Intact:**

- Giant wordmark cropped to cap height, with a measured grid, the S offset and the pair columns.
- Width hierarchy from 125 down to 62.
- Bone and ink, `#1e2bd6` for state only, and `#9aa2ff` used exactly once, for the focus ring on ink. A test enforces this.
- No radius, shadow, gradient or rgba. A test enforces this.
- One-time 4% reveals.
- Access uses the button system.
- No product colours.
- None of the C3R-rejected concepts: no photo through the wordmark, no philosophy blue planes, no cropped numerals.

**Minor:**

- `SiteFooter.css` uses a hard-coded `#2a2a2d` border, which is not a token. The palette test allowlists it rather than flagging it.
- The Archivo latin subset `unicode-range` excludes U+2190 and U+2192, so the ← and → arrows render in the fallback font (Segoe UI or system). Worth checking by eye; it is not a blocker.
- Event day numerals are 2.6rem, which is calendar-scale and reasonable, not "oversized".

### 10. Responsive + accessibility audit

**Measured:**

- No horizontal overflow on any route at 320, 390, 820, 1024 or 1440px.
- At 390px the header keeps mark, Access and Menu fixed, and the open menu is a second row with no reflow. Screenshot verified.
- The event error state renders with retry and a way back.

**Good:**

- Skip link and a focusable `main`, one h1 per route (tested), and landmarks and `aria-labelledby` throughout.
- Menu has `aria-expanded` and `aria-controls`, Escape closes it and returns focus, and it closes on navigation.
- Whole-row link targets with a focus ring on the `::after`.
- Loading states are announced with `aria-live` and `aria-busy`.
- 44px targets on the header and text links.
- Reduced motion removes all transitions.

**Defects and concerns:**

- **Mobile menu loses the group separator.** `SiteHeader.css` sets `.ws-nav-group-start { margin: 0 }` under 900px, so Desk becomes the fifth item in one uninterrupted list. That contradicts v2 §48 and UX §9.3.
- Footer links are 40px high, and "Lab" is about 22px wide. They pass WCAG 2.5.8 through spacing, but sit below the 44px standard.
- The menu has no focus trap. C3 doesn't require one; UX §20 suggests it.
- The event page title is generic ("Academy event") while loading or on error. That is acceptable.

### 11. CI + testing audit

**Current CI:**

- Backend: pytest on SQLite, plus a PostgreSQL 16 migration job.
- Frontend: a matrix of `node --test`, lint and build with a non-live HTTPS URL.
- Both run on pushes and PRs to `dev` and `main`.

**Protected:**

- Backend: about 330 tests. They cover identity, non-enumeration, verification, authorisation layering, import boundaries, and the Academy domain, services and APIs, including Postgres locking.
- Frontend: SSR render of every route, the header and footer structure, homepage sections and banned vocabulary, and C3 palette, geometry and motion rules as source-text assertions. Also the Academy formatting, registration state, event page states and the API client.

**Gaps before auth work:**

- No browser or e2e tests of any kind: no interaction, keyboard, viewport or axe checks. The menu's Escape behaviour and focus return are untested at runtime.
- Several C3 tests are regexes over CSS text, so harmless refactors break them.
- No frontend test harness for authenticated state yet: no token storage, 401 handling or session expiry.
- Backend has no pagination tests (there is no pagination) and nothing for delivery, rate limiting or reset (none exist).

### 12. Scope-boundary audit

**The public frontend is clean.** I grepped the source for signals, brokerage, funded or payout, paper or live trading, market data, AUM, clients, Intelligence, Network, WINR and blockchain. Every match is an explicit denial ("does not provide trading signals…", "not a signal service, a brokerage, a funded-trader or payout programme") or a code identifier (`AbortSignal`). The backend has no trading, Lab, Floor, Mind or Desk code.

**Leakage in the repo, not on the site:**

- **`apps/wolvs/README.md`** describes WOLVS as "the flagship social trading application… social network for traders" with "verified trading performance" and "strategy discovery". It uses the retired "WOLVS Desk" name. This contradicts v2 §1 and §41, and an agent or engineer could read it as intent.
- Git-ignored, local only: `backend/storage/acceptance/*.py` calls legacy `/students`, `/enrollments/…/payments` and `/webhooks/razorpay`.

### 13. Implementation map

| Area | Current state | Source-of-truth expectation | Gap | Status |
|---|---|---|---|---|
| Homepage | 6 sections, live events, honest status | UX §22.1 | Event rows unlinked; Floor/Lab fact wording | **Needs correction** (small) |
| Academy | Overview, calendar, event detail; full backend | v2 §4, UX §14.1 | No registration flow; public resources unused | **Partial** |
| Lab | One plane | Six-question page, "Enquire about Lab" | Enquiry route missing; method wording | **Placeholder** |
| Floor | One plane | Planned page, "Register interest" | "Physical and virtual" overstates | **Placeholder / Needs correction** |
| Mind | One plane | Discretion-led planned page | "Supports every environment" wording | **Placeholder** |
| Desk | One plane on ink, plus homepage section | Conduct, principles, governance, careers | Numbered "05"; no conduct or careers page | **Placeholder** |
| About | One line | Organisation, principles, governance | Nearly everything | **Placeholder** |
| Access | Honest "not yet open" | Sign in, plus intent routes | Contextual model not stated | **Placeholder** |
| Identity | UserAccount, roles, verification, boundaries | v2 §48.1 | Docs stale | **Ready** (model) |
| Authentication | Register, verify, login, me | Usable self-service | Email delivery, resend, rate limiting, reset; session model | **Partial (blocked)** |
| Participant journey | Backend participant APIs ready | Register → bridge → confirm → My Academy | No frontend auth; no working verification | **Missing** |
| Responsive system | Clean 320–1440 | UX §20 | Mobile menu group separator | **Ready** (1 fix) |
| Accessibility | Strong semantics and focus | WCAG 2.2 AA | No runtime or axe testing; small targets in footer | **Partial** |
| Testing | Strong unit and SSR, backend thorough | Regression coverage for auth | No browser or e2e layer | **Partial** |

### 14. Recommended next task sequence

The proposed sequence is: About → Access → Academy auth boundary → registration → participant area. The evidence **supports its direction but not its order**.

0. **Correction pass first** (small, frontend plus docs):
   - Link the homepage event rows and merge the two event lists.
   - Fix the Floor, Lab and Mind fact wording.
   - Stop numbering Desk as "05".
   - Restore the group separator in the mobile menu.
   - Fix the organisation/organization spelling.
   - Update v2 §64 and the four stale identity and engineering docs to match the code.
   - Retire or rewrite `apps/wolvs/README.md`.

   This is worth doing because agents treat those docs as the source of truth.
1. **Organisation / About.** Supported; it has no dependencies. It can also host the conduct statement, and later the impersonation and risk notice once legal copy exists.
2. **Access architecture (copy and IA only).** Supported. Keep it a placeholder, but state the contextual model and "one WOLVSTREET account". No form yet.
3. **Before the Academy auth boundary: backend identity operations.** This means email delivery, resend verification and rate limiting, plus the session-model decision (bearer token vs cookie, tied to FQ-01). This step is missing from the proposed sequence and is the true blocker. Without it, a frontend sign-in or bridge can only be exercised with admin-created or manually verified accounts, and can't launch.
4. **Academy auth boundary** (bridge, sign-in, verify page, intent return) → **registration flow** (confirm step, result states, which needs an Academy OQ-4 decision) → **participant area** (My Academy). The participant APIs already cover this area. A small "my registration for this event" endpoint would help the event page.

**Defer:**

- Real Lab, Floor and Mind pages until their product copy is approved (LOQ-28, PD-1, PD-3). Only fix their current wording.
- Any Lab dashboard or simulation surface. There is no Lab backend, and building one would be scaffolding.
- Public event filters and pagination until event volume needs them.

### 15. Do-not-touch-yet list

These are verified healthy and should stay as they are:

- C3 tokens and palette, the width hierarchy and the Archivo self-hosting.
- `Wordmark` and `wordmarkGeometry` (the measured grid).
- The homepage section structure and the WO·LV·ST·RE·ET organisation layout.
- Header and mobile menu mechanics from PR #68 (only the group separator needs adding).
- The Access button styling.
- The button and link system, `PageIntro` and `Facts`, `useReveal` and `motion.css`.
- Academy event detail: the timezone handling, the registration-state derivation and the loading, error and not-found states.
- `api/client.js` and the production HTTPS build guard.
- The backend identity model and non-enumeration behaviour, the authorisation layering and import guards, and the Academy domain, services and API.
- The CI structure: backend pytest plus the Postgres migration job, and the frontend matrix.

### 16. Open questions / decisions

1. **Session and Portal location** (FQ-01, PD-8): should the token be a bearer token in `localStorage` or a cookie, and should the Portal be on the same origin or a separate host? This is needed before any auth frontend.
2. **Email provider and delivery ownership** for verification, and whether a verified link should also sign the user in or carry their intent (FQ-21).
3. **Academy OQ-4:** does registration need an acknowledgement or consent step?
4. **Lab entry while it is "In development":** show a real enquiry channel (mailto or a neutral enquiry capability, Clean-Slate D7), or drop "By enquiry"?
5. **Mind's relationship wording** ("supports every environment") under the v2.1 §37 independence rule.
6. **Event times:** keep them in the event's own zone only (as now), or also show the visitor's local time (UX §21)?
7. **Careers:** does Desk's "careers" public role need a page now, or should it be removed from the Desk facts?

**Final check:** `git status --porcelain` still shows only `?? .claude/`, and HEAD is still `7317a0e`. I made no edits, branches, commits or pushes. The only side effect is the dev server preview I opened.

I've stopped the dev server I started for the browser sweep, so the audit left nothing running.

The report above already includes the backend audit's findings. The repo is still unchanged: HEAD is `7317a0e`, and the only untracked item is the `.claude/` folder that was there before.