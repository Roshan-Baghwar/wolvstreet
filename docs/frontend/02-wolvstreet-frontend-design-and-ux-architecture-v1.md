# WOLVSTREET — Frontend Design & UX Specification (document version 1)

> **Status of this document — read first.**
>
> - **C3 is the canonical frontend implementation foundation.** The
>   [C3 frontend foundation](02-c3-frontend-foundation.md) and the code built on
>   it are WOLVSTREET's only frontend architecture. The canonical implementation
>   boundary is **v2 backend + C3 frontend**.
> - **This document is a design / UX specification and research layer.** It
>   informs future work *on* C3. A `[decision]` here governs implementation
>   only where it is explicitly adopted into C3 work. It never overrides C3.
> - **It does not define a frontend architecture.** It sets no rendering
>   strategy, application structure, token system, component library or
>   technical stack. Those are defined by C3.
> - **"v1" is this document's own version number**, not a WOLVSTREET frontend
>   implementation version. There is no "v1 frontend" to choose; the legacy
>   frontend is retired. The filename is kept only for link stability.
> - **Superseded by C3, not to be implemented:** the visual language (§3.2,
>   §8 — dark theme, Inter / DM Sans / monospace typography, colour
>   philosophy), design-system foundations and light/dark (§17.1, §17.4), and
>   header specifics (C3 defines: mark · Academy Lab Floor Mind · Desk About ·
>   Access).
> - **Still useful as design direction, subordinate to C3 and
>   [Product Architecture v2.1](../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md):**
>   design principles, information architecture, navigation structure,
>   authentication UX, product entry patterns, the authenticated-experience
>   model, and the motion, performance, responsive and accessibility principles.
> - **The v0.1 frontend architecture draft is retired.** It is archived at
>   [archive/frontend/01-public-frontend-architecture-v0.1.md](../archive/frontend/01-public-frontend-architecture-v0.1.md)
>   as a historical record only. It is **not** a technical reference and has no
>   authority over C3 or anything else. Where this document cites v0.1 (for
>   example "v0.1 §7"), the citation records where an idea came from; the idea
>   applies only as restated here, and only where C3 adopts it.
> - Descriptions of the site "as current" in §2 describe the pre-C3 legacy site
>   at `19c5edc`. That site has been removed.
> - **Authentication follows the v2 contract, never v1** (corrected
>   2026-10-09, Issue #94). Where this document described the retired v1
>   authentication (bearer JWT, `localStorage`, a single 401 for unverified
>   accounts, token-only verification, `returnDestination`, deferred
>   resend), the passage is marked superseded. The current contract is the
>   [Layer 1 architecture](../WOLVSTREET_Layer1_Authentication_Identity_Architecture.md)
>   (§3.2 hosts, §6.2 verification and reset links, §10 return intent) and
>   [identity-and-authentication.md](../identity-and-authentication.md)
>   (endpoints, consent discovery, error codes).

**Status:** Design / UX specification and research document, document version 1 (29 September 2026; status clarified 2026-09-30). It informs C3 implementation where explicitly adopted. It is **not** a frontend architecture, not an implementation plan and not a product specification.
**Derives from:** [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) (product source of truth, especially §2, §30, §38–§41, §48–§50, §53), [WOLVS_Academy_Product_Specification.md](../WOLVS_Academy_Product_Specification.md), [WOLVS_Lab_Product_Specification.md](../WOLVS_Lab_Product_Specification.md), [identity-and-authentication.md](../identity-and-authentication.md), [identity-product-participant-boundary.md](../identity-product-participant-boundary.md), [authorization-boundaries.md](../authorization-boundaries.md)
**Subordinate to:** the [C3 frontend foundation](02-c3-frontend-foundation.md) for everything about frontend implementation and the visual system.
**Historical context only (retired):** [Long-Term Ecosystem Vision](../archive/WOLVSTREET_Long_Term_Ecosystem_Vision.md); [frontend v0.1 draft](../archive/frontend/01-public-frontend-architecture-v0.1.md).
**Baseline inspected:** `dev` at `19c5edc` (after Phase 3 Task 09, public account acquisition)

> Nothing in this document changes application behaviour, routes, APIs,
> authentication, the database, or any product specification. It sets the
> design and UX direction for the next frontend design phase and records what
> is decided, what is assumed, what was observed in research, and what is
> still open.

---

> ### The three sentences this document exists to protect
>
> **The WOLVSTREET website is the institution. The authenticated products are the environments. Authentication is the bridge between them.**
>
> **Identity is WOLVSTREET's; relationships belong to the products; the interface must never blur the two.**
>
> **WOLVSTREET should look like an organisation that is careful with capital — including the visitor's attention.**

---

## How to read this document

Every important statement carries a tag.

| Tag | Meaning |
|---|---|
| **[confirmed]** | Established by an authoritative document (Product Architecture v2, Academy/Lab specs, identity/authorisation notes) or verified in the repository at `19c5edc`. Not open for re-decision here. |
| **[decision]** | A design/UX decision made by this document, within the authority of frontend design. It stands unless overturned by review. It never changes product scope; anything that would is tagged `[open]` instead. |
| **[assumption]** | A working belief used to make progress. It must be validated (usually by prototype or usability test) before implementation relies on it. |
| **[research]** | An observation from reference research (§7) or platform knowledge. Evidence, not a decision. |
| **[open]** | Unresolved. Listed in §24 with an identifier. |
| **[future]** | Plausible later direction. Creates no current requirement. |

Identifiers are stable: design principles `DP-nn`, decisions `DD-nn`, open questions `FQ-nn`, rejected/deferred directions `FX-nn`. Cite them in later documents and pull requests.

**For future engineers and AI agents:** a `[decision]` here is a *design* decision, not an implementation instruction. Nothing in this document authorises new routes, endpoints, schemas, or dependencies. Where a design needs a capability that does not exist (for example, an endpoint that lists a user's product relationships), this document says so and tags it `[open]`; it does not assume it.

---

## 1. Purpose

1. Establish WOLVSTREET's public digital identity **from first principles**, deliberately unconstrained by the legacy public visual implementation, while staying inside the product architecture.
2. Solve the central UX problem created by the identity architecture: **how a public, institution-first website with no global `Sign Up | Log In` still lets a returning user reach their environments instantly, and lets a new user acquire an identity only when an intent requires one.**
3. Define the public information architecture, navigation, product entry patterns, authenticated experience model, and the public ↔ authenticated boundary.
4. Set a coherent design-system *direction* (not a component library) covering typography, colour, geometry, surfaces, data, motion, performance, responsive behaviour and accessibility.
5. Record reference research as patterns and principles, clearly separated from WOLVSTREET decisions.

---

## 2. Status and Scope

**In scope:** the public WOLVSTREET website; the transitions from public pages into product flows (event registration, Lab application, Floor access, Mind booking); the authentication experience; the conceptual shape of authenticated environments and the WOLVSTREET-level account layer; the design language shared by all of them.

**Out of scope:** implementation; component code; route or API design; the admin console's internal design (the legacy admin console and its [design system](../archive/admin-ui-design-system.md) are retired; V2 admin screens are built on C3); public copy approval (requires product and legal review, Lab LOQ-28, Academy §17); the Portal's domain or URL (v2 §48.1 `[open]`); Layer 3/4 capabilities.

**State of the frontend at `19c5edc` — historical, pre-C3.** The legacy site described in this list was removed in the September 2026 frontend reset. The current frontend is the C3 foundation (see the [frontend README](../../frontend/README.md)).

- One React 19 + Vite 8 SPA with React Router 7 in declarative mode, shared by the public site and the admin console. No animation, CSS or component libraries.
- Public routes: `/`, `/academy`, `/lab`, `/floor`, `/mind`, `/desk`, `/about`, `/careers`, `/contact`, `/faq`, four legal pages. Header labels: Academy · Lab · Floor · Mind · Desk · About · FAQ · Careers, plus one CTA, **Enquire** (`/contact#enquire`). No Sign Up, Login, Join, Access or Portal label exists in the public header.
- The enquiry "form" is a `mailto:` fallback; the legacy Lead API was retired.
- `/login` is the **admin** sign-in ("Sign in to the WOLVSTREET admin console"). The frontend auth context is admin-only: a non-admin who signs in is rejected. There is no participant session concept in the frontend.
- `returnDestination` only allows `/admin` paths. **No return-to-intent mechanism exists for public or product flows.**
- No register, verify-email, password-reset, Academy event, My Academy or Portal pages exist. Unknown URLs redirect to `/login`.
- Public copy for Academy, Lab, Home and FAQ still carries legacy positioning (paid three-month Academy, "funded trader preparation" Lab) that contradicts v2 (Engineering State §6.4; Lab spec §32 C2).

**State of the backend at `19c5edc` — historical, superseded by v2.** The three items below described the retired v1 authentication (bearer JWT, a token-only 24-hour verification link, a single 401 for unverified accounts) and are kept only as the record this document was written against. **They are not the v2 contract**; never implement them. The current browser contract is the [Layer 1 architecture](../WOLVSTREET_Layer1_Authentication_Identity_Architecture.md) §6.2, §7.6 and §10 and [identity-and-authentication.md](../identity-and-authentication.md), settled in Issue #94:

- ~~`POST /auth/register` (202 …), `POST /auth/verify-email` (single-use token, 24 h), `POST /auth/login` → bearer JWT, `GET /auth/me`.~~ **v2:** a server-managed session in the host-only HttpOnly cookie `__Host-wolvstreet_session`, on `app.wolvstreet.com` only; no JWT, no bearer token, nothing authentication-related in `localStorage` or `sessionStorage`. Registration answers the same 202 for every address; verification needs the link's token **and** the password chosen at registration (D-53), creates no session and is followed by a normal sign-in (D-18).
- ~~Login returns the same 401 for unknown, wrong-password, disabled and unverified accounts.~~ **v2:** one `401 invalid_credentials` for unknown, wrong-password, suspended and deactivated; a **correct** password on a not-yet-verified account returns `403 email_verification_required` (D-45).
- ~~Deferred: email delivery, resend verification, rate limiting / abuse protection, password reset …~~ **v2:** resend verification and abuse protection (throttling with `Retry-After`) exist; security email is delivered asynchronously, but no production email vendor is selected yet; **password reset does not exist yet**, so copy must not promise it.
- Academy public API (`/academy/events…`) and participant API (`/academy/me/…`: register, cancel, my registrations, attendance, registrant resources, join details). The first registration creates the `AcademyParticipant`.
- **No endpoint returns a user's product relationships.** The identity layer is test-guarded against importing product modules. No Lab, Floor or Mind backend routes exist yet.

---

## 3. Source Hierarchy

### 3.1 Order of authority

| Rank | Source | Authority here |
|---|---|---|
| 1 | Product Architecture v2.1 | Product hierarchy, brand philosophy (§2), website architecture and identity model (§48, §48.1), visual philosophy (§49–§50), trust model (§53). This document may not contradict it. |
| 2 | Academy and Lab product specifications | Product behaviour, lifecycles, states, what authenticated experiences contain. |
| 3 | Identity / authorisation / participant-boundary notes; Engineering State | How identity, verification and access actually work. |
| 4 | **C3 frontend foundation** and the C3 code | **The canonical frontend implementation and visual system.** Overrides this document wherever they differ. |
| 5 | **This document** | Design / UX direction (IA, navigation, authentication UX, entry patterns, interaction principles), applied to C3 where adopted. |
| — | Frontend v0.1 draft, legacy frontend code, Long-Term Ecosystem Vision | **Retired / historical. No authority.** |

### 3.2 Where v2 constrains visual design

*(Superseded — historical.)* When this document was written, v2.0 §49 specified a dark theme with Inter and DM Sans, and this section and §8 worked within it. Product Architecture v2.1 §49 now makes the **C3 foundation the canonical visual system** (bone/ink palette, ultramarine for state only, Archivo, no product colours). The v2.0 direction and the legacy visual implementation are retired. What survives: v2 sets the brand principles (restrained, institutional, typography-led, no hype), and C3 is their implementation.

### 3.3 Relationship to v0.1 (historical)

The v0.1 draft is **retired** and archived. It is not a technical reference and has no authority. This table records how its ideas were treated when this document was written. Anything listed as restated applies **only as written in this document**, and only where C3 adopts it. The technical frontend architecture (rendering, code splitting, tokens, motion technique, performance measurement, testing) is defined by C3, not by v0.1.

| Topic from v0.1 | Treatment |
|---|---|
| Visual identity, vertical accent hues, vertical motifs, card tilt | Retired (superseded here, then by C3) |
| Information architecture and navigation | Replaced by §9–§10 of this document |
| Authenticated areas as sub-trees of verticals | Replaced by §15–§16 (domain/path resolved: `app.wolvstreet.com`, FQ-01) |
| Design north star "make the underlying architecture visible"; ecosystem-visualisation idea | Restated in §8.9 and §22 as design direction |
| Anti-hype rules | Restated and reinforced in §6 |
| Motion hierarchy principles | Restated in §18 as principles; technique is C3's |
| Rendering strategy, code splitting, SEO, performance budgets, testing strategy | **Not carried forward.** §19's performance principles are design inputs; the technical approach belongs to C3 |

---

## 4. Design Principles

| ID | Principle | Consequence |
|---|---|---|
| **DP-01** | **The institution, the environments, and the bridge.** The public website presents WOLVSTREET the organisation; authenticated product environments are where people do work; authentication is a short, context-preserving bridge between them. | Separate chrome, density and navigation for public vs. environment; auth never becomes a destination of its own (§16). |
| **DP-02** | **Intent before identity.** Nobody is asked for an account until they try to do something that requires one. | No global signup; every account-creation moment is inside a product flow and names the intent (§13). |
| **DP-03** | **One identity, visibly.** Wherever the interface talks about the identity, it says *WOLVSTREET ID* — never "Academy account" or "Lab login". *(Term revised from "WOLVSTREET account" in Issue #106, PR #125, 2026-10-12.)* | "Continue with WOLVSTREET" (v2 §48.1) as the bridge language (§13.2). |
| **DP-04** | **Relationships are shown as what they are.** A registration is a registration; a Lab membership is a membership with a status. No generic "subscriptions", "products" or "plans" list. | The account layer lists environments with domain-specific status language (§15). |
| **DP-05** | **Demonstrate, don't claim.** Credibility comes from structure, method, real information and craft — never from assertions of seriousness (v2 §53). | No vanity metrics, testimonials or superlatives; show methodology, schedules, conduct (§6). |
| **DP-06** | **Capital sensitivity.** Design as if every visitor's money, attention and trust were at risk — because in markets they are. | Risk language is part of the experience; no urgency devices; honest status everywhere. |
| **DP-07** | **Calm by default.** At any moment, most of the screen is still. Motion explains; it never performs (v2 §50). | Motion rules in §18. |
| **DP-08** | **Instant and stable.** The experience must feel immediate on a mid-range phone on a congested network. | Performance is a design input (§19). |
| **DP-09** | **Mobile is a primary context.** Many visitors arrive from social media on phones (v2 §39). | Mobile-specific patterns, not "responsive desktop" (§20). |
| **DP-10** | **Honest status.** What exists, what is planned, what is internal, and what the user's own state is — always explicit. | Status is part of IA, navigation and the account layer. |
| **DP-11** | **Grounded positioning.** The site represents what WOLVSTREET is today. Long-term layers inform extensibility, not presentation. | No Intelligence/Network/blockchain presence as current offerings (§23). |

---

## 5. Institutional Brand Direction

### 5.1 Positioning

Working positioning `[assumption]` (from the brief; copy subject to product review):

> **A serious financial-markets organisation developing people, technology and market capabilities.**

It is consistent with v2 §60 and deliberately narrower than the long-term vision. It describes what the organisation *is*, not what the visitor will *get* — a pattern consistently observed in institutional references (§7.10).

### 5.2 What someone should feel

In order, on a first visit `[decision, DD-02]`:

1. **Oriented** — "I understand what this organisation is and how it is structured" (within one screen).
2. **Respected** — "Nobody is trying to rush, flatter or sell me."
3. **Assured of competence** — "This is precisely built; the people behind it are careful."
4. **Invited, not recruited** — "There is a clear, low-commitment way in if I want one" (the free Academy).

What they should *not* feel: excitement about money, urgency, fear of missing out, awe at effects, or the sense of entering a community of traders.

### 5.3 Personality

| Trait | Expressed as | Not |
|---|---|---|
| Restrained | Few elements, generous space, one accent | Minimal-to-the-point-of-empty |
| Precise | Consistent alignment, tabular numerals, exact dates/times with timezones | Decorative precision (fake data readouts) |
| Candid | Plain statements of what exists, what doesn't, what it costs, what the risks are | Legalese or apology |
| Intellectually serious | Method, process, research, sources | Academic jargon |
| Technologically fluent | Instant response, clean data presentation, structured interfaces | Futurism, "AI", code-rain, network globes |
| Humane | Mind treated with care; plain language; accessible | Wellness-app softness or clinical coldness |

### 5.4 Institutional vs. technological balance

`[decision, DD-03]` The balance is **institution in structure, technology in behaviour**:

- **Structure** (layout, typography, tone, IA) reads institutional: editorial hierarchy, ledger-like rules, sober palette.
- **Behaviour** (speed, transitions, data presentation, interaction feedback) reads technological: things respond instantly, data is live when it is real, state changes are shown precisely.

A crypto site inverts this: technological *appearance* (glows, 3D, network visuals) with marketing *behaviour* (slow, hype, funnels). WOLVSTREET should look quieter than a technology company and behave better than one.

### 5.5 Financial-market credibility without clichés

| Quality | How the design communicates it | Cliché avoided |
|---|---|---|
| **Discipline** | Strict grid; consistent spacing; repeated structures (every product page answers the same questions in the same order) | Motivational slogans |
| **Precision** | Exact times with timezone; tabular figures; units always stated; no rounding theatre | Animated counters |
| **Risk awareness** | Risk statements in context (event pages, Lab pages), typographically equal to other content, not hidden in a footer | Tiny grey disclaimers under giant promises |
| **Seriousness** | Declarative copy; no exclamation marks; no emoji; no superlatives | "Elite", "alpha", "financial freedom" |
| **Intelligence** | Method shown (Lab learning loop, Academy pillars), sources cited, research published only when it exists | Buzzwords, AI claims |
| **Capital sensitivity** | Honest pricing when relevant; "what this is not" statements; no urgency; impersonation/fraud notice | Scarcity timers, "limited seats" |

---

## 6. What WOLVSTREET Must Not Look Like

`[confirmed]` by v2 §2, §41, §49 and reinforced here. The public site must not read as:

| Anti-pattern | Typical signals | WOLVSTREET response |
|---|---|---|
| Generic SaaS | Gradient hero, bento grid, logo carousel, "Get started free", pricing in nav, testimonial slider | Editorial structure; no logo walls; no pricing in nav |
| Trading-signals site | Live tickers, BUY/SELL, win-rate claims, Telegram/WhatsApp CTAs | No directional content; no signal-style numerals; no messaging-app CTAs |
| Retail trading guru | Founder-as-hero portrait, lifestyle imagery, "my strategy", income claims | Organisation over personality; no income claims |
| Get-rich-quick | "Financial freedom", countdowns, "only 3 seats left", money imagery | Banned vocabulary list (§8.10); no urgency devices |
| Crypto hype | Neon on black, glowing orbs, 3D tokens, TVL/TPS-style metrics, "to the moon" energy, particle fields | One restrained accent; no glows; no network metrics |
| Conventional coaching institute / LMS | Course cards with progress bars, star ratings, certificates, batch timetables | Events and development framed as professional activity; no ratings, no certificates |
| Generic startup | "We're on a mission", illustrated characters, playful micro-copy | Declarative, organisational voice |

**Banned imagery** `[confirmed, v2 §41, §49]`: candlestick backgrounds; P&L screenshots (real or fake); luxury cars, watches, yachts, Dubai skylines; trader-at-six-monitors; stock-photo handshakes; bull/bear/wolf illustrations; money, coins, or rising arrows.

**Specific caution — the name.** "WOLVSTREET" invites wolf, "Wolf of Wall Street" and aggressive-trader associations. `[decision, DD-04]` The design must never lean into them: no wolf imagery, no predator metaphors, no aggressive copy. The wordmark carries the name; the rest of the system neutralises the connotation through restraint.

---

## 7. Reference Research

Research performed 29 September 2026 by fetching current public pages (text and HTML; pages were not visually rendered, so colour, motion and imagery notes are inferred from markup/CSS where marked) `[research]`. aptosnetwork.com (bot checkpoint), aptosfoundation.org (rate-limited) and citadel.com / citadelsecurities.com (bot protection) could not be fetched; notes for those are from prior knowledge and marked as such. **These are references for principles. Nothing is to be copied** `[confirmed, v0.1 C-05]`.

### 7.1 Sui (sui.io)

- **Observed pattern:** navigation by *system layer* (Stack, Solutions, Network, Build, Docs, Blog); no accounts — the entry is "Get started" opening a grid of intent verbs (build / code / earn / connect); a layered "stack" diagram explains the product; a grotesk + mono type pairing; one electric accent on a cool grey scale; a heavy animated hero with a preload counter.
- **Why it works:** it makes an abstract system feel engineered by *showing its structure*; intent-verb routing lets different audiences self-select; one accent on greys gives discipline.
- **Relevance:** the ecosystem diagram idea (Academy / Lab / Floor with Mind spanning, Desk set apart); intent-led entry (§11); mono as a technical signal (§8.2).
- **Do not copy:** outcome slogans in the hero; network-bragging metrics; "Start earning" (reads as yield); event banners; preloaders and heavy animated backgrounds (the team's own observation that Sui can feel heavy is consistent with this markup, v0.1 §20).

### 7.2 Aptos (aptoslabs.com observed; aptosnetwork.com not reachable)

- **Observed pattern (aptoslabs.com):** short nav (Products, Careers, Team, Research, Blog); a dark-mode toggle and "workspace"-like framing; a dated timeline of real milestones; generous whitespace; typography-led.
- **Why it works:** the timeline is honest evidence of progress; the tool-like framing makes a company feel like it builds things; clarity of hierarchy.
- **Relevance:** a dated institutional timeline (when real milestones exist); strong content hierarchy; clarity as a benchmark.
- **Do not copy:** investor-logo walls ("backed by"), "future on-chain" futurism, OS/desktop gimmicks, Web3 aesthetics.

### 7.3 Jane Street (janestreet.com)

- **Observed pattern:** five all-caps sections (Who we are, What we do, The latest, Culture, Join Jane Street); header right side has only search; **no login anywhere**; two hero actions — "Join us" and "Partner with us"; client contact via named regional channels; no statistics on the homepage; one consistent geometric motif; "see the thinking behind our work" (blog, podcast, puzzles).
- **Why it works:** confidence through understatement; identity built from real intellectual content; relationship CTAs instead of account CTAs.
- **Relevance:** the closest in spirit to the intended WOLVSTREET register. Notably, **"Join [firm]" is used for careers**, which matters for §11.
- **Do not copy:** the hex motif or puzzle branding; the complete absence of an access affordance (WOLVSTREET has self-service participants who need one).

### 7.4 BlackRock (blackrock.com; US audience site)

- **Observed pattern:** a corporate site with no sign-in (editorial feed: outlook, commentary, chairman's letter); audience sites with **first-person self-selection** ("I invest on behalf of my clients", "I want to learn more about BlackRock"); several **specifically named access points** ("Sign In", "Manage communications", "Mutual Fund & 529 accounts") rather than one generic login; research as the lead content.
- **Why it works:** people self-identify without jargon; each access point names what you are accessing; research builds authority.
- **Relevance:** naming environments precisely in the account layer (§15); first-person routing on a participation page (§11.4); research as a future flagship (§23).
- **Do not copy:** multi-brand sprawl, fund-supermarket density, legal gating walls.

### 7.5 Other relevant references

| Reference | Observed pattern `[research]` | Relevance to WOLVSTREET | Do not copy |
|---|---|---|---|
| **D. E. Shaw** (deshaw.com) | Small **"Investor Login"** utility link, top right and in footer, to a **separate subdomain**; declarative hero ("a global investment and technology development firm"); sans + mono + serif pairing; an **impersonation notice** in the footer; "Decline All" on the cookie banner | Audience/place-named access utility; public/authenticated host boundary; fraud notice (highly relevant to a trading brand); privacy-first consent | — (pattern-level only) |
| **Two Sigma** (twosigma.com) | **"Investor Hub"** as the last nav item — a *place*, with login inside; method-led hero ("It starts with a hypothesis"); insights organised by discipline | Naming the access affordance as a place; method framing fits Lab's learning loop | Stock workplace photography |
| **Man Group** (man.com) | **Two-tier header**: utility bar (Login, Contact, Careers, News, Shareholder relations) above narrative navigation | Separates institutional utilities from the story; a home for Access | Hard jurisdiction gate (unless regulation requires) |
| **Hudson River Trading** | Public **philosophy / market-conduct** statement; IBM Plex Sans + Mono; no login | A conduct statement for Desk (§14.5); sans + mono | Dated page-builder feel |
| **Optiver** | Process-loop diagram; career pathways segmented by stage | Diagramming a method; stage-based routing | Recruitment-marketing slogans |
| **Stripe** | Quiet "Sign in" text link + one primary relationship button ("Contact sales"); operating facts presented as stats | Hierarchy of a quiet access link vs. a primary action | Gradients, bento grids, logo walls, sales-funnel density — the SaaS look to avoid |
| **Linear** (contrast) | "Open app" for existing sessions vs. "Log in" vs. "Sign up"; real product UI used as imagery | Distinguishing signed-in "go to my environment" from sign-in; real interface fragments instead of stock | The self-serve "Sign up" funnel |
| **Citadel / Citadel Securities** (not fetched; prior knowledge) | Small investor/client access links; client access through product platforms | Same institutional pattern as D. E. Shaw | Cinematic recruitment photography |

### 7.6 Cross-cutting findings `[research]`

1. **The more institutional the firm, the quieter the access affordance.** Proprietary trading firms show none; asset managers show a small, audience-named utility link; only SaaS and crypto make access a primary button.
2. **Institutions name the audience or the place** ("Investor Login", "Investor Hub", "Mutual Fund & 529 accounts"). A bare "Login" is used where there is a single audience.
3. **The primary CTA is a relationship, never an account** ("Partner with us", "Contact sales", "Trade with us").
4. **Authenticated space is usually on a separate host**, which makes the public/private boundary legible.
5. **Heroes describe what the firm is**; SaaS and crypto heroes promise outcomes.
6. **Sans + mono** is the common "technical sophistication" signal; a serif adds an academic/editorial register.
7. **Neutral foundation + one saturated accent** is near-universal among institutions.
8. **Statistics, where used, are operating facts in a sober row** — never live-feeling network metrics.
9. **"Join [firm]" conventionally means employment.**

These findings drive decisions in §10–§13; the decisions themselves are WOLVSTREET's.

---

## 8. Proposed WOLVSTREET Visual Language

Direction, not specification. Exact values are deferred to the design-exploration phase (§26) `[decision, DD-05]`.

### 8.1 Overall character

`[decision, DD-06]` **"The ledger and the instrument."** Two metaphors, used together:

- **Ledger** (institution): ruled lines, columns, disciplined type, a record kept carefully. Governs public pages.
- **Instrument** (technology): precise readouts, clear state, immediate response. Governs data, status and environments.

Both are expressed through typography, hairlines, grid and restraint — not through literal skeuomorphism.

### 8.2 Typography

`[confirmed, v2 §49]` Inter for brand/wordmark; DM Sans for body/UI where appropriate.

`[decision, DD-07]` Proposed roles:

| Role | Family | Character |
|---|---|---|
| Wordmark | Inter (bundled variable) | Heavy weight, uppercase, tracked — the one loud typographic element |
| Display / headings | Inter | Medium-to-semibold weights, tight but not cramped tracking at large sizes; sentence case |
| Body / UI | DM Sans | Regular/medium; generous line height for reading |
| Data, labels, timestamps, identifiers | A monospace with tabular figures (candidate families to evaluate: IBM Plex Mono, JetBrains Mono; self-hosted) `[open, FQ-10]` | The "instrument" voice; used sparingly |

Rules `[decision]`:

- **Tabular numerals** wherever numbers are compared or aligned (schedules, capacities, prices, data).
- Sentence case for headings; uppercase only for small labels/eyebrows (mono, tracked).
- The legacy Georgia italic accent word is **retired** as a signature; if an editorial serif is later wanted for long-form research, it is an explicit `[open]` decision (FQ-11), not a leftover.
- Maximum **three families** in total, including mono. Two variable families plus one mono is the ceiling for performance (§19).
- Verify the bundled `@font-face` family names actually apply to headings (v0.1 F-07) before any typography work `[open, FQ-11]`.

**Type scale philosophy** `[decision]`: a modular scale (ratio in the ~1.2–1.25 range for UI, with a wider display range) expressed as fluid `clamp()` steps for display sizes and fixed steps for body/UI. Body text is never below 16 px on any device. Display sizes should feel confident but never billboard-like; the largest headline is a statement, not a slogan. Final ratios and steps: design phase (DD-05).

**Heading/body relationship:** headings are short and declarative; body carries the substance. A heading is never followed directly by a CTA without at least one sentence of explanation (an anti-funnel rule).

### 8.3 Colour philosophy

`[confirmed, v2 §49]` Dark, restrained; avoid neon and excessive gradients.

`[decision, DD-08]` **Neutral-first, one parent accent, semantic colours reserved.**

1. **Neutrals do the work.** A near-black base with 3–4 surface steps and a warm-neutral text scale. Hierarchy comes from tone steps, weight and space — not colour.
2. **One parent accent.** WOLVSTREET owns a single accent (the amber/brass family is a natural continuation, to be tuned). It marks the primary action, focus rings and at most one graphic element per view.
3. **Products are distinguished by name, structure and motif — not by hue.** This **supersedes** the legacy five-hue system (Academy amber, Lab violet, Floor cyan, Mind emerald, Desk amber; v0.1 C-07). Reasons:
   - High-chroma violet, cyan and emerald on near-black are exactly the palette of crypto marketing (§6).
   - Five hues fragment one institution into five brands.
   - **Green and red carry market meaning** (up/down, profit/loss). A green Mind and a red anything would carry unintended connotations on a financial site.
   - Hue-only differentiation fails for colour-blind users.
   Products may carry a **low-chroma identifier tint** used only in small indicators (an environment badge, a rule) if the design phase shows it aids wayfinding `[open, FQ-12]`.
4. **Semantic colours are reserved for state**: success/confirmed, warning/waitlisted, error/refused, info. They are never decorative and are always paired with text or an icon.
5. **No gradients as surfaces.** A subtle tonal gradient may exist only as a lighting cue on a single large surface, if at all.

**Light/dark** `[decision + open]`: dark is the public default `[confirmed, v2 §49]`. Two proposals require a v2 amendment and are therefore open:

- **FQ-13:** a light "paper" surface for long-form reading (research, legal, Academy resources), where sustained reading on dark is measurably worse for many readers.
- **FQ-14:** a user-selectable light theme inside environments (long Lab work sessions). If adopted, tokens are designed in both from the start; `prefers-color-scheme` is honoured only once both themes are first-class.

### 8.4 Whitespace, grid and density

`[decision, DD-09]`

- **A visible, strict column grid** (12 columns on wide screens, collapsing to 4 on phones) with a baseline rhythm. Alignment is a credibility signal; misalignment reads as carelessness.
- **Two densities**, one language:
  - *Institutional density* (public pages): large margins, few elements per viewport, long measure control (~60–75 characters for body).
  - *Operational density* (environments, event schedules, data tables): compact, scannable, still spacious enough for touch.
- **Whitespace is structural**, not a luxury signal: it separates ideas, not decorates them.

### 8.5 Geometry, borders and surfaces

`[confirmed, v2 §49]` rectangular / geometric.

`[decision, DD-10]`

- **Radius:** zero on structural elements (sections, panels, tables, header); a very small radius (≈2 px) is permitted on interactive controls only if design exploration shows it aids affordance. Never pill buttons; never large rounded cards.
- **Hairlines (1 px rules)** are the primary structural device: dividing, framing, tabulating. Line colour is a neutral step, not the accent.
- **Surfaces** are distinguished by tone steps, not shadows. At most two elevation steps, reserved for overlays (menus, dialogs). No glassmorphism; `backdrop-filter` only if measured cheap (v0.1 Q-13).
- **Geometry vocabulary:** rectangles, rules, grid intersections, a single accent point. The legacy "orbit rings" and receding perspective grids are not carried forward by default.

### 8.6 Cards

`[decision, DD-11]` Cards are **records, not advertisements**. A card is a framed block of structured information (an event, an environment, a document) with a consistent internal order: label → title → key facts → status → action.

- No hover zoom, no tilt (supersedes legacy card tilt; v0.1 Q-12 resolved).
- Hover/focus response: a border or tone change and the action arrow advancing a few pixels.
- A card is a single link when it has one destination; never nested interactive elements.
- No images inside cards unless the image is information (a venue photo for a physical event).

### 8.7 Imagery

`[decision, DD-12]`

- **Default: no photography.** Typography, structure and diagrams carry the site until real imagery exists.
- **When real imagery exists:** documentary photography of real WOLVSTREET places, events and people (a Financial Centre, a session in progress), shot plainly, with natural light and no staging of wealth or trading theatre.
- **Real interface fragments** (a Lab journal entry layout, an event schedule) may be used as imagery once the products exist — an honest way to show "what it is like inside" (research §7.5, Linear).
- **Diagrams** are first-class imagery (ecosystem structure, learning loop, event anatomy).

### 8.8 Iconography

`[decision]` Functional only: navigation, state, file types, delivery mode (online / physical / hybrid). A single line-icon family at one stroke weight, sized to the type. No decorative icon grids ("feature icons"). The current dependency (`lucide-react`) is acceptable as a source but is not a design commitment.

### 8.9 Data visualisation

`[confirmed, v0.1 §4.5; v2 §41]` Any chart, number or "system state" either represents real, sourced information or is unmistakably abstract.

`[decision, DD-13]`

- **What WOLVSTREET visualises publicly:** structure (the ecosystem, the Lab loop, the capability framework), time (event schedules, programme sessions), and — in education — real attributed historical market data for teaching purposes, clearly labelled as such.
- **What it never visualises publicly:** performance, returns, P&L, win rates, "members' results", live-feeling prices without an educational purpose and attribution.
- **Visual grammar:** hairline axes, tabular labels, one accent series, annotations in plain language, units and sources always stated, zero-baseline honesty.
- **The ecosystem diagram** is the one signature visual. It must depict Academy → Lab → Floor as optional increasing depth (not a funnel), Mind as cross-cutting, Desk as set apart and internal, and honest per-product status. Approach options remain v0.1 §8.3 (V1–V5; V6 WebGL rejected) `[open, FQ-15]`.

### 8.10 Language as part of the visual system

`[decision, DD-14]` Voice rules apply to every CTA and label:

- **Use:** register, apply, attend, access, review, develop, practise, understand, learn.
- **Avoid:** unlock, master, dominate, elite, exclusive, secret, freedom, profit, winning, crush, level up, journey (as marketing), "get started", "launch app".
- Numbers are stated, never dramatised. Dates always include timezone when a time is shown.

---

## 9. Public Information Architecture

### 9.1 Audiences and their first question

| Audience | First question | Primary destination |
|---|---|---|
| First-time visitor | "What is this?" | Home → the ecosystem structure |
| Researcher / sceptic | "Is this legitimate? Who is behind it?" | About / Organisation, Desk, conduct, legal |
| Prospective Academy participant | "What can I learn, when, and is it really free?" | Academy → Events → Event detail |
| Prospective Lab member | "What would I actually become, what does it cost, how do I get in?" | Lab → method, membership, admission |
| Prospective Floor user | "What is the environment, where, and when?" | Floor (honest "planned" status) |
| Mind user | "Is this confidential and professionally run?" | Mind (care, boundaries, status) |
| Institutional / partner visitor | "How does WOLVSTREET operate, and whom do I contact?" | About / Organisation, Desk, Contact |
| Candidate | "Can I work here?" | Careers |
| Returning authenticated user | "Take me to my things." | Access → their environment(s) |

### 9.2 Proposed structure

`[decision, DD-15]` (route paths illustrative; existing public URLs are contracts and change only with redirects `[confirmed, v0.1 §9.2]`):

```text
WOLVSTREET (public institution)
│
├── Home                                   the institution in one page
│
├── Participation (the ecosystem)
│   ├── Academy       — Learn              free, open education
│   │   ├── Events                         upcoming (real data, Academy public API)
│   │   ├── Event detail                   → Register (bridge)
│   │   └── Past events / public resources (optional V1)
│   ├── Lab           — Develop            method, membership, admission → Apply (bridge)
│   ├── Floor         — Practice           environment; status: planned
│   └── Mind          — Sustain            human performance; status: planned
│
├── Organisation
│   ├── About / Organisation               who WOLVSTREET is, principles, governance, people
│   ├── Desk          — Operate            how WOLVSTREET operates in markets; conduct; not a product
│   ├── Careers
│   └── Contact
│
├── Insights / Research                    [future] only when real content exists (v0.1 §14)
│
├── Legal & trust                          terms, privacy, risk disclosure, refund, impersonation notice
│
└── Access                                 the bridge to environments (§12)
```

### 9.3 Placement by navigation layer

| Item | Primary nav | Secondary / panel | Footer | Notes |
|---|---|---|---|---|
| Academy, Lab, Floor, Mind | ✓ | Product panel with one-line definition + status | ✓ | The participation layer |
| Desk | ✓ (visually grouped with Organisation) | — | ✓ (Organisation) | v2 §30, §48: may remain visible; must not be marketed like a product `[confirmed]` |
| About / Organisation | ✓ | — | ✓ | — |
| Careers | — | Utility bar (desktop) / menu (mobile) | ✓ | Not a participation path |
| Contact | — | Utility bar / menu | ✓ | Relationship channel |
| FAQ | — | — | ✓ | Currently in primary nav; demoted `[decision]` — FAQs belong within each product page and a footer index |
| Insights | [future] | — | [future] | Added only when content exists |
| Legal, risk, impersonation notice | — | — | ✓ | Risk also appears contextually |
| Access | Utility position | — | ✓ | §12 |
| "Join WOLVSTREET" | ✗ | — | — | Evaluated and not adopted as a global label (§11) |
| Enquire (current CTA) | ✗ as a global CTA | Contextual on product pages | via Contact | Replaced by contextual product actions `[decision]` |

**Order** `[decision]`: Academy · Lab · Floor · Mind | Desk · About — the participation layer in order of increasing depth, then the organisation. A visible separator (space or rule) distinguishes the two groups so Desk is never read as the fifth product in a sequence.

---

## 10. Navigation Architecture

### 10.1 Public header (desktop)

`[decision, DD-16]` A **two-tier header**, informed by §7.5 (Man Group, D. E. Shaw) and adapted:

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ utility:                                     Careers   Contact   Access →│  (small, quiet)
├──────────────────────────────────────────────────────────────────────────┤
│ WOLVSTREET      Academy   Lab   Floor   Mind   │   Desk   About          │  (narrative)
└──────────────────────────────────────────────────────────────────────────┘
```

- The **utility tier** is small, low-contrast, text-only. It holds institutional utilities and **Access**. Access is a text link with an arrow, never a filled button, never accent-filled, never paired with a "Sign up" `[decision]`. This satisfies v2 §48.1 (no persistent `Sign Up | Log In` CTA) while solving returning-user discoverability.
- The **narrative tier** holds the wordmark and the IA.
- **No global primary CTA button** in the header `[decision]`. Primary actions live in page content, where they carry context (Register for this event; Apply to Lab). This replaces the current global "Enquire".
- The utility tier may collapse into the narrative tier on scroll (compact header), as long as Access remains visible and no layout shift occurs.

`[open, FQ-16]` Whether a two-tier header earns its height at WOLVSTREET's current scale, vs. a single tier with Access at the far right. Prototype both; the rule "Access is always visible, always quiet" holds either way.

### 10.2 Product panel

Hovering/focusing/tapping a product item may open a compact panel (not a mega-menu) showing, for each product: name, verb, one-line definition, **status** (Available · Planned · Internal), and one direct link to the most-used destination (e.g. "Upcoming events" under Academy) `[assumption]`. It must be fully keyboard-operable, open on click/tap (hover-open is an enhancement only), and never be the only route to a page.

### 10.3 Signed-in state on the public site

`[decision, DD-17]` When a session exists:

- **Access** becomes an **account control** in the same position: the person's initials/name and a chevron, opening a small panel:
  - their environments (e.g. "My Academy", "Lab") with one-line status;
  - "Account" (identity settings);
  - "Sign out".
- The public narrative navigation **does not change** — the institution looks the same to everyone. Personal state appears only in the account control and in small, contextual islands (e.g. an event page showing "You are registered" instead of "Register").
- Public pages remain cacheable/prerenderable: personalisation is a client-side enhancement that never shifts layout `[assumption]`.

### 10.4 Environment chrome (inside products)

`[decision, DD-18]` Authenticated environments use a different, **operational** header in the same visual language:

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ WOLVSTREET / Academy ▾         Overview  My events  History     [RB] ▾   │
└──────────────────────────────────────────────────────────────────────────┘
```

- `WOLVSTREET / <Environment> ▾` is both a breadcrumb and an **environment switcher** (lists only environments the user has; see §15).
- The wordmark returns to the public institution.
- Environment navigation is local to the product.
- The account control is identical to the public one (same component, same panel).
- The change of chrome is the visible signal that the user has crossed the bridge (DP-01).

### 10.5 Footer

Groups `[decision]`: Participation (Academy, Lab, Floor, Mind) · Organisation (About, Desk, Careers, Contact) · Help (FAQ, Access) · Legal & trust (Terms, Privacy, Risk disclosure, Refund, **Impersonation & fraud notice**). The footer carries a short, plain risk statement and the impersonation notice summary `[assumption — copy requires legal review]`:

> WOLVSTREET does not sell trading signals, does not manage your money, and will never ask you to send funds or share passwords through social media or messaging apps.

### 10.6 Public 404

A real, public not-found page within the public chrome, with ecosystem navigation and Access (fixes the current redirect to the admin `/login`, v0.1 F-03) `[decision]`.

---

## 11. "Join WOLVSTREET" — Evaluation

### 11.1 The hypothesis

A first-time path: Explore → **Join WOLVSTREET** → choose participation → product action.

### 11.2 Evaluation

| Criterion | Assessment |
|---|---|
| Meaning | "Join" implies **membership of WOLVSTREET**. The architecture says the opposite: an account is an identity, not a membership; relationships are per product (identity ≠ membership). The label would teach users the wrong model. |
| Institutional character | Good in isolation — but in the institutional register, **"Join [firm]" means employment** (Jane Street: "Join Jane Street" → careers) `[research]`. Collides with Careers. |
| UX clarity | Ambiguous: join *what*? Academy is free and needs no "joining" — you register for an event. Lab has an admission process. Floor is planned. Mind is care. One verb cannot honestly cover four different relationships. |
| Discoverability | High — but it would be discovered as a **generic signup**, the pattern v2 §48.1 rejects. |
| Friction | Adds a step: "Join" → choose → act, when the user could act directly on a product page. |
| Scalability | Poor. Each new product relationship has different entry mechanics; a shared "Join" step pressures them into one generic flow (a UX-level `ProductMembership`). |
| Mobile | Fine as a label; the problem is conceptual. |
| First-time user understanding | Likely read as "create an account", which then produces an identity with no relationship and no next step. |
| Returning user | Irrelevant to them; they need Access. |

### 11.3 Decision

`[decision, DD-19]` **"Join WOLVSTREET" is not adopted** as a global CTA, a header item, or an account-creation label.

What replaces its intended job:

1. **The navigation itself is the participation choice.** Academy · Lab · Floor · Mind are the options; each product page ends with its own honest action.
2. **Home offers an "open door"**: the Academy (free, open) is presented as the natural, low-commitment way in — with real upcoming events — while Lab, Floor and Mind are presented as deeper, optional relationships.
3. **Optional "Ways to participate" page** `[assumption]` — linked from Home and the footer, not primary nav — using BlackRock-style first-person self-selection `[research, §7.4]`:
   - "I want to learn about markets" → Academy events
   - "I want structured, professional development" → Lab
   - "I want a professional environment to practise" → Floor (planned)
   - "I want support for performance and well-being" → Mind (planned)
   - "I represent an organisation or institution" → Contact / Organisation
   - "I want to work at WOLVSTREET" → Careers
   Validate in usability testing whether this page adds value over the navigation (FQ-17).
4. **"Join" survives only where it is literally true**: "Join the team" (Careers) `[assumption]`; possibly "Join the waitlist" on a full event, which is an Academy state, not a WOLVSTREET membership.

---

## 12. "Access" — Evaluation

### 12.1 The problem

With no global `Sign Up | Log In`, returning users must still reach their environments in one obvious step, on every page, on every device.

### 12.2 Candidates

| Label | Meaning | Institutional | First-time user reads as | Returning user reads as | A11y / i18n | Scales to many products | Verdict |
|---|---|---|---|---|---|---|---|
| **Access** | "Get to what's mine" | High (cf. "client access") | Neutral; not an invitation to sign up | "My way in" ✓ | Needs a fuller accessible name; translates easily | ✓ (environment-agnostic) | **Recommended** (header utility) |
| Sign in | The action | Medium (consumer/fintech register) | "Create account?" — often followed by expectation of "Sign up" | ✓✓ unambiguous | ✓✓ | ✓ | **Recommended** as the action *inside* Access, not the header label |
| Log in | The action | Medium–high (finance register) | Same as Sign in | ✓✓ | ✓ | ✓ | Equivalent alternative to "Sign in"; pick one and use it everywhere |
| Access WOLVSTREET | Access, with object | High | Slightly grander | ✓ | ✓ | ✓ | Good **page title** for the Access screen |
| Enter WOLVSTREET | Crossing a threshold | Medium; theatrical | "Enter the site?" — confusing on a site they're already on | Unclear | ✓ | ✓ | Rejected |
| Workspace | A place to work | Medium (SaaS register) | — | ✓ for Lab members | ✓ | ✗ oversells for Academy-only users | Rejected as a global label; may describe Lab's dashboard |
| Portal | A gateway | Low (dated; "student portal", "school portal") | Institutional-bureaucratic | ✓ | ✓ | ✓ | Rejected as a user-facing label (Academy §16 and Lab §22 explicitly reject "portal" feel). **Remains the internal architectural term** (v2 §48.1) |
| Inside WOLVSTREET | Insider | Low; exclusivity connotation | "Members only" | ✓ | ✓ | ✓ | Rejected (exclusivity is off-brand; also used by employers for culture pages) |
| Member access / Client access | Audience-named | High `[research, §7.6]` | Implies membership/clientship — false for an Academy registrant | ✓ | ✓ | ✗ (audiences differ) | Rejected (conflicts with identity ≠ membership) |
| My WOLVSTREET | Possession | Medium; consumer | Presumptuous before sign-in | ✓ | ✓ | ✓ | Candidate for the **signed-in** account layer (FQ-18) |

### 12.3 Decision

`[decision, DD-20]` **A layered model: the header names the purpose, the screen names the action.**

- **Header (signed out):** a quiet utility link **"Access"** with an arrow. Accessible name: "Access your WOLVSTREET account" (the visible word begins the accessible name, WCAG 2.5.3).
- **Access screen:** ~~titled "Access WOLVSTREET"; the action button is "Sign in"; one line says one WOLVSTREET account works across Academy, Lab and future environments.~~ **As implemented (Issue #106, PR #125, 2026-10-12):** the eyebrow reads **"WOLVSTREET Access"** and the h1 names the action (**"Sign in"** / **"Create your WOLVSTREET ID"**); browser tab titles name the action too. A two-link switch, **Sign in | Create WOLVSTREET ID**, pairs the two routes (`/auth/sign-in`, `/auth/register`). A threshold states "One identity across the WOLVSTREET ecosystem" and introduces Academy, Lab, Floor and Mind with their descriptions. The screen, header included, is the one application surface on the C3 ink plane; its header carries "Back to WOLVSTREET" (to the public site).
- **Header (signed in):** the account control (§10.3), not a "Sign out" link or a repeated "Access".
- **Terminology rule:** the verb for the credential action is **"Sign in"** everywhere (Access screen, bridge step, errors, emails). "Log in" is not used. "Continue with WOLVSTREET" is the bridge heading inside product flows (§13.2) `[confirmed, v2 §48.1]`.

`[assumption, validate FQ-19]` "Access" is understood by returning users. Test with 5–8 returning-user tasks against a "Sign in" variant; if "Access" measurably slows returning users, fall back to "Sign in" as the header label — still quiet, still unpaired.

### 12.4 What the Access screen does and does not do

`[decision, DD-21; revised 2026-10-12, Issue #106: FQ-20 reversed; implemented in PR #125]`

- **Superseded (2026-10-12):** ~~It does not offer a standalone "Create account" as a peer of "Sign in"; a person without an account is offered intent routes only.~~ ~~`[decided for the initial product, FQ-20]` No standalone account creation path; the registration form appears only inside an `academy.event.register` intent.~~
- `[decision, FQ-20 reversed; Roshan, Issue #106, 2026-10-12]` **A person may create a WOLVSTREET identity without first registering for an Academy event or choosing any environment.** The Access screen offers **Sign in** and **create an identity** as two clear paths. There is one global WOLVSTREET identity, never an Academy, Lab, Floor or Mind account.
- Identity is not participation. Creating and verifying an identity registers no one for an event, enrols no one in an environment, grants no participation or permission, and does not imply that any environment's participation workflow exists. Each environment owns its own eligibility and participation rules (Academy today; Lab, Floor and Mind when their models are designed).
- Contextual entry stays: a deliberate D-18 intent (today only `academy.event.register`) is still carried through account creation, verification and sign-in, and the destination re-checks it. The intent stays typed and allow-listed; there is no `?next=` redirect parameter.
- After a general (intent-less) identity is verified and signed in, the person lands on the signed-in WOLVSTREET home (`/account` today; its dashboard design is a separate, reviewed proposal).
- The Layer 1 registration API was always public and uncoupled from Academy, so this needed **no backend change**. **Implemented (PR #125):** `/auth/register` creates a WOLVSTREET ID with or without an intent; an event intent adds the event context and keeps the F-1 rule that account routes are offered only for an event that can be registered for now (PR #123). The user-facing term is **"WOLVSTREET ID"** (DP-03).
- **Production gate.** Account creation stays closed in production until the Terms/Privacy pages exist and verification email works: with no Terms/Privacy version configured, discovery answers 503 and the form is disabled with that reason. This is a release-readiness gate, not a return to contextual-only identity. No separate hide/show mechanism is added unless the public site launches before account creation.
- `[decision, Roshan, Issue #106, 2026-10-12]` **The Access experience never narrates vertical rollout or availability.** The Access screen and the public `/access` page introduce Academy, Lab, Floor and Mind consistently, with factual descriptions, and show no status such as "Open", "Publicly explorable", "In development", "Planned" or "Coming soon", and no ranking by implementation progress. Availability is stated where it can be acted on: an opportunity's own page (an Academy event states whether it is taking registrations, is full, closed or cancelled). Personal availability, participation and next actions belong to the signed-in dashboard.

---

## 13. Authentication UX

### 13.1 Principles

`[decision, DD-22]`

1. **Authentication happens inside the intent.** The user sees the thing they were doing (event title, date; "Lab application") throughout, as a persistent context strip.
2. **The identity is WOLVSTREET's.** Copy says "your WOLVSTREET ID" (DP-03; "your WOLVSTREET account" until Issue #106, PR #125), never "your Academy account" `[confirmed, identity-and-authentication.md]`.
3. **No account enumeration by design.** The backend deliberately returns identical responses for existing and new addresses and a single `401 invalid_credentials` for every failed sign-in `[confirmed]`; the one distinct answer, `403 email_verification_required`, needs the correct password (D-45). The UX must **not** use an "enter email first, then we'll tell you whether you have an account" pattern. The bridge offers two explicit, equal choices: **Sign in** / **Create WOLVSTREET ID**.
4. **Return to the intent, then confirm.** After authentication (and verification), the user returns to the originating context with the action ready to confirm — the system does not silently complete an action the user has not seen the final state of (capacity may have changed; an acknowledgement may be required, Academy OQ-4).
5. **Every dead end has a way back.** Every error state names what happened and offers the next step.
6. **Password managers and paste always work**; no cognitive tests (WCAG 2.2 SC 3.3.8) `[decision]`.

### 13.2 The bridge pattern

```text
Product context (e.g. Event detail)
   │  user chooses "Register"
   ▼
┌─ Continue with WOLVSTREET ───────────────────────────────┐
│ Context strip: "Registering for: Risk Management Weekend │
│                 Sat 12 – Sun 13 Oct · Online · IST"      │
│                                                          │
│  [ Sign in ]                 [ Create WOLVSTREET ID ]    │
│                                                          │
│  One ID works across WOLVSTREET.                         │
└──────────────────────────────────────────────────────────┘
```

- Rendered **within the product's context** (same page as a step, or a route that keeps the context strip) — not a jump to a generic login page `[decision]`.
- On mobile, a full-screen step with the context strip at top; on desktop, an inline step or a focused panel. A modal dialog is acceptable only if it is a true `dialog` with focus management and does not break the back button `[assumption]`.

### 13.3 Intent preservation (conceptual)

`[decision + open]`

- *(Superseded by v2.)* ~~The originating intent is represented as a safe, same-origin return destination … extending `returnDestination`.~~ `returnDestination` belonged to the retired v1 admin frontend. **v2:** the intent is a typed `{kind, params}` record from a closed registry, never a URL or path; it crosses from `www` to `app.wolvstreet.com` as an intent-bearing entry link; the browser holds at most one, for 60 minutes; the destination re-checks access and asks for confirmation (Layer 1 architecture §10, Issue #94).
- **Email verification breaks device continuity.** The verification link may open on another device or inside a mail app's in-app browser, where any browser-stored intent is lost. Therefore:
  - The verify page must succeed **gracefully without intent**: "Your email is verified. Sign in to continue." → after sign-in, land in the account layer, which surfaces "You were registering for *Risk Management Weekend*" only if the intent is known, otherwise shows useful next routes.
  - `[resolved, FQ-21]` Neither: the verification link carries only its token (`app.wolvstreet.com/auth/verify#token=…`) and verification never signs the user in (D-18, Issue #94). In the same browser, the stored intent survives the verification tab and is used after sign-in; on another device the user lands on the Layer 1 home.
  - The verify page asks for the password chosen at registration (D-53) — the link alone does not verify. Every failure is one answer (expired, used, replaced by a newer registration, wrong password, already verified), so its copy covers all of them: try the password again, request a new link, or sign in if already verified.
- Intent is never carried in a way that exposes personal data in URLs `[confirmed privacy principle]`.

### 13.4 Flows

Each flow lists: entry point · CTA · auth requirement · account creation · verification · product relationship creation · destination · error states · recovery · return to intent.

#### A. New visitor (no intent)

| Step | Design |
|---|---|
| Entry | Any public page |
| CTA | None requiring identity. Content first; the Academy "open door" on Home |
| Auth requirement | None |
| Account creation | Offered as a peer of Sign in on the Access screen (DD-21 as revised, FQ-20 reversed 2026-10-12; implemented in PR #125; closed in production until the Terms/Privacy pages and verification email exist, §12.4) |
| Verification | — |
| Relationship | — |
| Destination | Wherever they browse; Academy events are the natural next step |
| If they click Access | Access screen with Sign in and identity creation (DD-21 as revised); intent routes remain for newcomers who came for an event |
| Error states | — |
| Recovery | — |
| Return to intent | — |

#### B. Visitor (no account) registering for an Academy event

| Step | Design |
|---|---|
| Entry | Event detail (`/academy/events/{slug}`), reached from Academy, Home, a share link or search |
| CTA | **Register** (primary). State-aware: "Join waitlist" when full with waitlist; disabled with reason when closed/cancelled/completed `[confirmed states, Academy §7.3, §9.4]` |
| Auth requirement | Yes — registration requires a verified WOLVSTREET identity; no guest registration `[confirmed, Academy OQ-1]` |
| Account creation | Bridge → **Create WOLVSTREET ID**: full name, email, password (policy shown up front: 12+ characters; show/hide toggle; password-manager friendly) |
| Verification | "Check your email" screen *with the context strip*: "After verifying, sign in and we'll bring you back to *Risk Management Weekend*." Includes: which address was used, what to do if it doesn't arrive (resend — available, rate-limited), and a way to correct a mistyped address (start again) |
| Relationship creation | Only when the user confirms registration: the first registration creates the Academy participant `[confirmed, BR-4]` — the UI never says "Academy account created" |
| Destination | Back to the event → **Confirm registration** step (event summary, sessions in the user's timezone with the event timezone shown, delivery mode, what happens next, acknowledgement if OQ-4 requires one) → Result |
| Result states | **Confirmed** ("You're registered. It's in My Academy.") · **Waitlisted** ("You're on the waitlist. Staff confirm places in order; we'll show changes in My Academy.") · **Refused** (full without waitlist / closed / cancelled — plain reason, links to other events) |
| Error states | Verification failed — one answer for an expired, used or replaced link and a wrong password ("This link may have expired or been replaced, or the password didn't match. Try again, request a new link, or sign in if you've already verified"); event changed while verifying (capacity, cancellation — show current truth); sign-in fails after verification (generic message + "Forgot password" when available) |
| Recovery | Resend verification exists (rate-limited; honour `Retry-After`). Password reset does **not** exist yet; copy must not promise it. **Self-service launch is blocked** on a production email vendor and the legal pages `[confirmed, Engineering State §4.4]` |
| Return to intent | Same device/browser: return to confirm step. Other device: account layer with the event surfaced if known, else "Continue browsing events" (§13.3) |

#### C. Existing user registering for an Academy event

| Step | Design |
|---|---|
| Entry | Event detail |
| CTA | Register |
| Auth | If signed in: straight to Confirm registration. If not: bridge → **Sign in** |
| Account creation | None |
| Verification | Only if never verified — with the correct password the backend returns `403 email_verification_required` (D-45), so sign-in shows "Verify your email first" with resend; a wrong password is the generic `401 invalid_credentials` `[confirmed, v2]` |
| Relationship | Participant created on first registration; subsequent registrations reuse it |
| Destination | Confirm registration → Result |
| Error states | Already registered: idempotent — show "You're already registered" with a link to the event in My Academy `[confirmed, Academy §9.6]`; previously cancelled: "Register again" re-activates `[confirmed]`; Academy participant `SUSPENDED`: "Your Academy participation is currently restricted. Contact us." (no detail disclosure) |
| Recovery | Contact route; password reset when available |
| Return to intent | Always same context (no out-of-band step) |

#### D. Returning Academy participant

| Step | Design |
|---|---|
| Entry | Any page → **Access**; or a bookmarked/linked My Academy URL; or the event link in a future confirmation email |
| CTA | Access → Sign in |
| Auth | Sign in |
| Destination | Direct to **My Academy** overview (their only environment) — no intermediate hub (§15.3) |
| What they see first | Next session (date/time in their timezone), **Join** button when the session is online and they are confirmed `[confirmed, Academy §16]`, active registrations |
| Error states | Session expired mid-use: preserve the page and re-authenticate in place ("Your session has ended. Sign in to continue." — the existing `wolvs:session-expired` pattern generalised) |
| Recovery | As C |

#### E. Future Lab applicant / member

`[open]` The admission model is **Lab LOQ-8** (V1 default: admin-admitted from enquiry; self-serve later). The design must support both without implying either.

| Step | Design |
|---|---|
| Entry | Lab page (method, what a member becomes, cost, admission) |
| CTA | V1 (admin-admitted): **"Enquire about Lab"** → contact route (currently the `mailto:` fallback; a neutral enquiry capability is open, Clean-Slate D7). Future: **"Apply to Lab"** `[confirmed label, v2 §48.1]` |
| Auth | Future application: bridge ("Continue with WOLVSTREET") at the start of the application, context strip "Applying to WOLVS Lab" |
| Account creation | As B, with Lab context |
| Relationship | **Never** created by account creation or application submission unless the admission model says so; a member record is created only by an explicit admission action `[confirmed, LB-9]`. The UI shows "Application submitted", not "Welcome to Lab" |
| Destination | Application status view (future), then — on admission — the Lab environment in `PENDING` state: agreement and onboarding only `[confirmed, Lab §9.3]` |
| Status language | Pending → "Your membership is being set up: accept the agreement to begin." · Active → full Lab · Lapsed → "Your membership has no current period. Your records are available read-only." + renewal route (billing open, LOQ-1) · Suspended → status page only · Ended → read-only records `[confirmed states; LOQ-6 governs read-only access]` |
| Academy linkage | None. Nothing in Lab flows references Academy history `[confirmed, BR-35, LB-19]` |

#### F. User with multiple relationships

| Step | Design |
|---|---|
| Entry | Access |
| Auth | Sign in |
| Destination | If an intent is pending → the intent. Else → **account layer** listing their environments with status and one "next" item each (e.g. "Next Academy session: Wed 19:00 IST"; "Lab: 2 items today") — then one tap into the environment `[assumption]`. `[open, FQ-22]` Alternatively, "last used environment" as default destination with the switcher always visible |
| Moving between products | Environment switcher in the environment header (§10.4); the account control panel on every page |
| Error states | One relationship restricted while others are fine: shown per environment, never as a global account error |

### 13.5 Sign-out, session and account

- **Sign out** lives in the account control panel; after sign-out the user stays on the current public page, or goes to the public page of the environment they were in `[decision]`.
- **Session expiry** re-authenticates in place, preserving context (§13.4 D).
- **Account (identity) settings** — name, email, password, sessions — are WOLVSTREET-level, shown once, never duplicated inside products. Products display identity fields read-only `[confirmed, Academy §16, Lab §22.2]`. Most of these capabilities are deferred in the backend; the design reserves the place without promising features.
- **Disabled account** — indistinguishable at sign-in by design (the single `401 invalid_credentials`) `[confirmed]`; copy offers "Contact us if you think this is wrong."

---

## 14. Product Entry Patterns

`[decision, DD-23]` Every product page answers the same questions in the same order — a discipline signal and a navigation aid:

1. **What it is** (one sentence, the verb: Learn / Develop / Practise / Sustain / Operate)
2. **Who it is for / not for**
3. **How it works** (method, structure — diagram where helpful)
4. **What it costs and what it does not promise** (honest pricing where relevant; v2 §9, §41)
5. **Status** (available / planned / internal)
6. **The action** (one primary, one secondary at most)

### 14.1 Academy — Discover → Event → Register

| Stage | Public surface | CTA |
|---|---|---|
| Discover | Academy page: free, open, digital-first; content pillars; upcoming events | "See upcoming events" |
| Event | Event detail: type, sessions, delivery, host(s), capacity state, public resources | **Register** / "Join waitlist" / disabled with reason |
| Register | Bridge (if needed) → Confirm → Result | "Confirm registration" |
| After | My Academy | "Join session" (confirmed, online, near start) |

Rules: no fees, no "programme", no certificates, no pressure toward Lab; a neutral informational link to Lab is allowed `[confirmed, Academy §5 J8, §17]`. Capacity is shown as a state ("Places available", "Full — waitlist open", "Registration closed"), never as a countdown `[confirmed, Academy §17; §6 of this document]`.

### 14.2 Lab — Understand → Apply

| Stage | Public surface | CTA |
|---|---|---|
| Understand | Lab page: the defining question (v2 §59), the learning loop, capability framework, what Lab does not sell, membership cost (subject to commercial decision), admission model | V1: "Enquire about Lab"; future: **"Apply to Lab"** |
| Apply | Application flow with bridge (future, LOQ-8) | "Submit application" |
| After | Application status → Lab environment | — |

Public Lab copy must be replaced before launch (LOQ-28) and must not promise simulation or community in V1 (Lab §32 C8) `[confirmed]`.

### 14.3 Floor — Understand → Access

| Stage | Public surface | CTA |
|---|---|---|
| Understand | Floor page: a professional environment; status **Planned** | "Register interest" (contact route) while planned |
| Access | For future Floor users only | **"Access Floor"** `[confirmed label, v2 §48.1]` → bridge |

`[future]` Floor's relationship model, eligibility and physical-access mechanics are undefined; nothing here presumes them.

### 14.4 Mind — Understand → Book / Manage

| Stage | Public surface | CTA |
|---|---|---|
| Understand | Mind page: human performance and well-being, distinct from trading education; professional boundaries; confidentiality; status **Planned** | "Register interest" while planned |
| Book / Manage | Future | **"Book"** / **"Manage"** `[confirmed labels, v2 §48.1]` → bridge |

`[decision, DD-24]` **Mind is designed for discretion.** A Mind relationship is sensitive: it must never be surfaced in ways visible to others (e.g. prominent badges in shared-screen contexts), never cross-promoted from trading contexts based on behaviour (consistent with Lab LOQ-25: neutral static link only, no behavioural triggers), and its presence in the account layer is subject to FQ-23. Visual tone is calmer (more space, gentler language) within the same system. The clinical operating model is undefined (v2 §37) `[confirmed]`.

### 14.5 Desk — Understand the organisation

`[confirmed, v2 §30]` Desk is internal and not marketed like a product.

`[decision, DD-25]` Desk is presented as **evidence of the organisation's seriousness**: how WOLVSTREET approaches markets, its principles ("Capital is sacred. Rules over emotions" as a stated operating philosophy, subject to copy review), governance, and a **public conduct statement** `[research, §7.5 HRT]`. No product CTA. The only onward actions are Careers (framed as employment, never as a progression from Academy/Lab — v0.1 §8.1) and Organisation. No performance, no returns, no capital figures.

### 14.6 CTA vocabulary

| Context | Primary | Secondary |
|---|---|---|
| Home | "See upcoming events" (Academy open door) | "How WOLVSTREET is organised" |
| Academy | "See upcoming events" | "About Academy" |
| Event | "Register" / "Join waitlist" | "Add to calendar" [future] |
| Lab | "Enquire about Lab" → "Apply to Lab" | "How Lab works" |
| Floor / Mind (planned) | "Register interest" | — |
| Floor (future) | "Access Floor" | — |
| Mind (future) | "Book" / "Manage" | — |
| Desk | — | "Careers" |
| Access | "Sign in" | Intent routes for newcomers |

Every primary CTA is a verb for the actual next step. None says "Get started", "Join now", "Unlock", or "Start your journey" `[decision]`.

---

## 15. Authenticated Experience Architecture

### 15.1 The model

```text
                    ┌───────────────────────────┐
                    │   WOLVSTREET account      │  identity: UserAccount
                    │   (account layer)         │  - who you are, settings
                    │   thin; not a dashboard   │  - which environments you have
                    └─────────────┬─────────────┘
                                  │ switch / enter
      ┌──────────────┬────────────┼─────────────┬──────────────┐
      ▼              ▼            ▼             ▼              ▼
  My Academy       Lab          Floor         Mind          [future]
  (Academy-owned)  (Lab-owned)  (future)      (future)
  registrations,   dashboard,   access        booking,
  attendance,      curriculum,               managing
  resources        journal …
```

`[decision, DD-26]`

- **The account layer is thin.** It answers only: *who am I (account)*, *which environments do I have and in what state*, and *where should I go next*. It is not an aggregated dashboard, has no widgets, no feed, no cross-product metrics, no "overall progress".
- **Environments own their experience.** My Academy (Academy §16) and the Lab dashboard (Lab §22) are designed by their products' needs, inside the shared visual language and environment chrome.
- **This is the conceptual "Portal"** (v2 §48.1): the account layer + the environments behind the bridge. The term is architectural; the user-facing label is not "Portal" (§12.2). Its host is `app.wolvstreet.com` (FQ-01, resolved); its paths stay open. No generic `/portal` route is proposed here `[confirmed constraint]`.

### 15.2 What belongs where

| Belongs at WOLVSTREET (account) level | Belongs inside a product environment |
|---|---|
| Name, email, password, sessions, sign-out | Anything about participation: registrations, attendance, resources (Academy); membership status, curriculum, journal, development (Lab) |
| The list of environments the person has, each with its product's own status wording | Product-specific profile fields (Academy participant fields; Lab onboarding answers) |
| Communication preferences [future, notifications OQ-5] | Product-specific notifications and to-do items |
| Legal: account-level terms, privacy | Product agreements (Lab membership agreement) |
| Help and contact | Product help |

### 15.3 Destination after sign-in

`[decision, DD-27]` In priority order:

1. A **pending intent** → return to it (§13.3).
2. A **deep link** the user followed (e.g. My Academy event) → that page, after the environment's access check.
3. **Exactly one environment** → go straight into it (most early users are Academy-only; an intermediate hub would be friction).
4. **Several environments** → the account layer (or last-used environment — FQ-22).
5. **No environments** (account exists, nothing yet) → the account layer's empty state: "Your WOLVSTREET account is ready. Here's what you can do: see Academy events · learn about Lab." — never a dead end.

### 15.4 Scenarios

| # | Scenario | Experience |
|---|---|---|
| 1 | **Academy only** | Sign in → My Academy directly. Account control shows "My Academy" and Account. No hub. |
| 2 | **Academy + Lab** | Sign in → account layer (two environments with status/next item) or last-used. Switcher in environment header shows both. Neither environment references the other's data `[confirmed, BR-35]`. |
| 3 | **Lab only** | Sign in → Lab dashboard. Lab `PENDING` → agreement/onboarding only. No Academy prompts. |
| 4 | **Floor access** | [future] Floor appears as an environment when a Floor relationship exists; behaviour depends on the undefined Floor model. |
| 5 | **Mind relationship** | [future] Appears per FQ-23 discretion rules; never surfaced in trading contexts. |
| 6 | **Multiple relationships** | As 2, generalised. The account layer lists environments in a stable order (Academy, Lab, Floor, Mind) — not by "engagement". |
| 7 | **Authenticated, no access to requested product** (e.g. follows a Lab link, not a member) | Show a **product-branded "not a member" page inside the environment chrome**: "You're signed in as *name*. You don't have a Lab membership." + honest route (Enquire / Apply), + switch to environments they do have. Never a generic 403, never a redirect to sign-in (they *are* signed in). Note: backend returns 404 for records not owned `[confirmed]`; the frontend distinguishes "no relationship" (product-level page) from "record not found" (item-level not-found) `[decision]`. |
| 8 | **Disabled / suspended / expired** | *Account disabled:* cannot sign in (generic error) `[confirmed]`. *Academy participant suspended:* can view own records; cannot register; neutral notice. *Lab lapsed / ended:* read-only records + status explanation + route (renew — billing open). *Lab suspended:* status page only `[confirmed, Lab §9.3]`. *Expired session:* re-authenticate in place. Each state is shown **per environment** with the product's own words; never collapsed into a generic "subscription inactive". |

### 15.5 How the account layer knows the environments

`[open, FQ-24]` There is **no** endpoint that returns a user's product relationships, and the identity layer must not import product modules `[confirmed]`. Options for a later technical task, not decided here:

- (a) The frontend asks each product's own "me" endpoint (e.g. Academy's `/academy/me/registrations`, a future Lab member-status endpoint) and composes the list — preserves domain ownership; more requests.
- (b) A composition endpoint *outside* the identity layer that asks each domain — must not become a `ProductMembership` abstraction `[confirmed prohibition]`.
- (c) Environments are always listed as available entry points, and each environment decides access on entry — simplest; less informative.

The design above works with any of them; (c) is the minimal starting point.

---

## 16. Public ↔ Authenticated Boundary

### 16.1 Is "institution / environments / bridge" useful?

`[decision, DD-28]` **Yes — adopted as a design principle (DP-01).** It resolves several otherwise conflicting requirements:

| Requirement | How the principle resolves it |
|---|---|
| No global Sign Up / Log In | The institution doesn't sell accounts; environments are reached by intent (bridge) or by Access |
| Returning users must find their way | Access is part of the institution's utilities — a door, not a billboard |
| One identity, many relationships | The bridge is WOLVSTREET's (one account); environments are the products' (their own relationships) |
| Public pages must be fast and crawlable | The institution is the same for everyone (prerenderable); personal state lives behind the bridge |
| Avoid a generic SaaS dashboard | Environments are product workspaces; the WOLVSTREET layer stays thin |

### 16.2 Its consequences

| Area | Consequence |
|---|---|
| Navigation | Two chromes: institutional (public) and operational (environment), same language (§10.1, §10.4) |
| IA | Public IA is organisational; environment IA is task-based and product-local |
| Authentication | Always a step within an intent or Access — never a destination with its own marketing |
| Product discovery | Happens in the institution only; environments do not advertise other products (a neutral link at most) |
| Workspace | Per product; no WOLVSTREET-level workspace |
| Public/private | Public pages never require sign-in to read (Academy P2, BR-8); private content never appears in public HTML |
| Page hierarchy | Institution > product overview > listings > details > flows (bridge) > environments |

### 16.3 Visual expression of the boundary

- The **same** tokens, type, geometry and components on both sides — one institution `[decision]`.
- **Different** chrome, density and motion allowance: environments are denser, calmer in motion (Level 0–2 only, §18), and optimised for repeated use.
- Crossing the bridge is signalled by the chrome change and the breadcrumb `WOLVSTREET / Academy`, not by a splash screen or animation.

### 16.4 Domain / path

`[resolved, FQ-01]` A separate host: the public site is `www.wolvstreet.com` and every authenticated environment, the auth pages and `/admin` are on `app.wolvstreet.com`, each calling the same-origin `/api/v1` (Layer 1 D-02, D-14, D-40). The session is a server-managed HttpOnly `__Host-` cookie on `app` only; `www` never holds or reads authentication state, and navigation between the hosts is free (D-46). The v1 bearer token in `localStorage` is retired. Environments are `noindex`.

---

## 17. Design System Direction

A **language**, not a component catalogue `[decision, DD-29]`. It is shared by public pages, flows and environments; the admin console keeps its own operational system but should converge on the same foundations over time `[assumption]`.

### 17.1 Foundations

| Area | Direction |
|---|---|
| **Font philosophy** | Three roles: Inter (voice), DM Sans (reading/UI), mono (instrument). Self-hosted, subset, preloaded for critical weights (§8.2) |
| **Type scale** | Modular, fluid for display, fixed for body/UI; ≥ 16 px body; tabular figures for data |
| **Spacing** | A single 4/8-based scale with named section rhythms; spacing expresses grouping (proximity) more than decoration |
| **Container widths** | Three: *reading* (~65–75 ch), *content* (standard pages), *wide* (diagrams, tables). No full-bleed text |
| **Grid** | 12 / 8 / 4 columns by context; visible alignment; container queries for components |
| **Radius** | Zero structural; ≤ 2 px on controls if justified; never pills |
| **Borders** | 1 px neutral hairlines as primary structure; accent borders only for focus/selection |
| **Elevation** | Tone steps; ≤ 2 overlay elevations; no glows |
| **Colour tokens** | Primitive → semantic (surface, text, line, accent, state) → optional product identifier tint (FQ-12) |
| **Motion tokens** | Few durations and two easings (§18), extending the existing token idea |

### 17.2 Components (direction)

| Component | Direction |
|---|---|
| **Buttons** | One primary style (accent), one secondary (outline/neutral), one quiet (text + arrow). Max one primary per view region. Labels are verbs. Minimum 44 × 44 px target. Loading state keeps width (no layout shift) |
| **Links** | Inline links underlined (not colour-only); navigational links with arrow affordance; external links marked |
| **Navigation** | Public two-tier header; environment header with switcher; account control shared |
| **Form controls** | Visible labels (never placeholder-only); helper text before errors; errors specific and adjacent; correct input types and `autocomplete` (email, name, `new-password` / `current-password`); show-password toggle; no disabled submit buttons without explanation |
| **Status indicators** | Text first ("Confirmed", "Waitlisted", "Registration closed", "Planned"), with a shape/icon and a semantic colour; the same vocabulary as the product specs' states |
| **Data components** | Schedule list (date · time · timezone · mode), key–value facts, simple tables with tabular figures, timeline, structure diagram. No KPI tiles, no gauges, no sparklines of performance |
| **Context strip** | The bridge's persistent intent summary (§13.2) — a signature WOLVSTREET component |
| **Notices** | Inline, calm, persistent until resolved; no toasts for important outcomes (registration results are pages/sections, announced to assistive tech) |
| **Empty states** | Explain and route ("No upcoming registrations. See upcoming events.") |

### 17.3 Responsive breakpoints

`[decision]` A small documented set aligned to layout changes, not devices — for example: *compact* (< ~600 px), *medium* (~600–1024), *wide* (~1024–1440), *extra-wide* (≥ ~1440). Final values in the design phase; consolidate the current scattered set (v0.1 F-04). Components respond to their container, pages to the viewport.

### 17.4 Light/dark

Dark default `[confirmed]`; light reading surfaces and environment light theme are FQ-13/FQ-14.

---

## 18. Motion and Interaction Principles

`[confirmed, v2 §49–§50; v0.1 §6]` Motion communicates system state or information; nothing moves without a reason. Motion technique is defined by C3 (one-time reveals; content visible without JavaScript and under reduced motion). The v0.1 hierarchy is historical.

### 18.1 Principles

`[decision, DD-30]`

| Area | Principle |
|---|---|
| **Entrance** | Content is present on first paint. At most a short, small (few-pixel) fade/rise on first reveal of below-the-fold sections, once per page view, never on the hero text or anything the user is already reading. No staggered cascades of many elements |
| **Scroll** | Native scrolling always. No hijacking, no snapping of the page, no smooth-scroll libraries, no parallax on text. Scroll-linked motion only for a structural diagram assembling (Level 4), with a complete static state |
| **Hover / focus** | Immediate response (≤ ~150 ms): tone/border change, arrow advance. No zoom, no tilt, no magnetic cursors. Focus is at least as visible as hover |
| **Navigation** | Menus and panels open fast (≤ ~200 ms) and close faster. Header state changes never shift layout |
| **Page transitions** | Optional cross-fade/shared-element continuity via the View Transitions API as progressive enhancement; instant swap fallback; never delays navigation |
| **Data animation** | Only when a value genuinely changes (e.g. a capacity state updating). Transition between real states; never count up from zero for effect |
| **Environmental motion** | At most one very slow, low-contrast ambient element on the homepage, paused off-screen, when hidden, and under reduced motion. Default is none |
| **Environments** | Levels 0–2 only (feedback and transitions). No ambient or spectacle motion inside products |
| **Reduced motion** | Every animated element has a designed static state; `prefers-reduced-motion` removes all non-essential motion |

### 18.2 Explicit constraints `[confirmed brief]`

No scroll hijacking · no unnecessary animation · no visual jitter · no heavy effects that damage performance · no WebGL for spectacle · motion must communicate hierarchy or interaction. Plus: no preloaders or intro sequences; no autoplaying motion video.

---

## 19. Performance Principles

`[confirmed, v0.1 §7, §18]` Performance is a first-class design constraint; use the lightest technology that achieves the intent.

### 19.1 Principles

`[decision, DD-31]`

1. **The institution loads like a document.** Public pages are meaningful as HTML + CSS before JavaScript (a design requirement; the rendering approach is a C3 decision).
2. **Public visitors never pay for environments or admin.** Route-level separation of public, flows, environments and admin (v0.1 F-02).
3. **Real data islands, not app shells.** The event list and event detail load real data into a stable layout with designed loading/empty/error states; no skeleton flicker for fast responses.
4. **Fonts are budgeted** (≤ 3 families; subset; critical weights preloaded; metric-compatible fallbacks to avoid shift).
5. **No layout shift from personalisation** (signed-in state, registration state) — reserve space.
6. **Input responsiveness over animation smoothness**: if something must be dropped on a slow device, drop the animation.
7. **Measured on representative hardware** — a named mid-range Android device and a throttled network profile (v0.1 Q-16).

### 19.2 Provisional targets

`[assumption]` — to be confirmed after the rendering decision and a real host (v0.1 D-01). Targets are p75 on the reference mobile device and network:

| Metric | Public pages | Flows (bridge/registration) | Environments |
|---|---|---|---|
| LCP | ≤ 2.0 s | ≤ 2.5 s | ≤ 2.5 s |
| INP | ≤ 150 ms | ≤ 150 ms | ≤ 200 ms |
| CLS | ≤ 0.05 | ≤ 0.05 | ≤ 0.05 |
| Initial JS (gzip), route | small enough that the page is readable without it; budget set after splitting | minimal | per product, budgeted |

---

## 20. Responsive / Mobile Architecture

`[decision, DD-32]` Mobile is designed first for the paths that matter most on phones: arriving from a social link to an event, registering, and returning to join a session.

| Area | Mobile pattern |
|---|---|
| **Header** | Wordmark · **Access** (visible text, not hidden in the menu — returning users must not hunt) · Menu button. Compact height; no utility tier |
| **Navigation** | Full-height menu sheet: participation products with verb + status; organisation links; footer-level links; Access/account control repeated at top. Opens instantly; focus trapped; Escape/back closes |
| **Join / Access** | "Access" in the bar; signed-in shows initials. The account panel is a bottom sheet |
| **Product discovery** | Products as a vertical sequence showing depth (Academy → Lab → Floor, Mind alongside, Desk apart) — the mobile form of the ecosystem diagram is a designed stepped list, not a shrunken diagram |
| **Event registration** | Event detail with a **sticky bottom action bar** showing the registration state and the primary action; sessions as a vertical schedule with the user's local time and the event timezone; bridge as a full-screen step with the context strip |
| **Email verification** | Assume the link opens in a mail app's in-app browser; the verify page works standalone and routes clearly (§13.3); copy says "sign in to continue" rather than assuming a session |
| **Authenticated access** | One tap from the bar to the environment (for single-environment users, Access → sign in → environment). "Join session" is the most prominent element in My Academy near session start |
| **Dense information** | Tables become stacked records (label/value pairs), never horizontally scrolling pages; schedules are lists; long legal/risk text uses the reading width with clear headings |
| **Motion** | Lighter by design: no ambient motion on mobile by default; diagrams step on tap or scroll-into-view; reduced data and GPU cost |
| **Touch** | ≥ 44 px targets; no hover-dependent information; no swipe-only interactions; generous spacing between destructive and primary actions (e.g. Cancel registration vs. Join) |
| **Forms** | Correct keyboards (`type="email"`), `autocomplete`, password-manager and paste support, no forced zoom, errors visible above the keyboard |
| **Viewport** | Dynamic viewport units for full-height sheets; safe-area insets for bottom bars |

---

## 21. Accessibility Principles

`[assumption, v0.1 A-11]` Target **WCAG 2.2 AA** across public pages, flows and environments.

`[decision, DD-33]` Specific commitments beyond the generic:

- **Accessible authentication (SC 3.3.8):** no cognitive tests; paste and password managers work; CAPTCHA, if abuse protection introduces one, must have an accessible alternative.
- **Focus not obscured (SC 2.4.11):** sticky headers and bottom action bars must never cover the focused element.
- **Target size (SC 2.5.8):** ≥ 24 px minimum, 44 px design standard.
- **Label in name (SC 2.5.3):** "Access" link's accessible name begins with "Access".
- **Status messages (SC 4.1.3):** registration results, session expiry and form errors are announced.
- **Colour independence:** product identity and state never rely on colour alone (reinforces DD-08).
- **Diagrams have text equivalents:** the ecosystem diagram is also an ordered list with relationships described.
- **Time and timezone:** times shown in the user's zone with the event zone stated; never rely on "tomorrow" alone.
- **Plain language:** product states in plain words ("Waitlisted — staff confirm places in order").
- **Reduced motion and zoom:** designed static states; layouts work at 200 % zoom and 320 px width.
- **Screen-reader testing** (NVDA, VoiceOver, TalkBack) for the bridge, registration and environment switcher before launch.

---

## 22. Page-Level Experience Model

`[decision, DD-34]` Page types, each with a defined purpose, density, motion allowance and action pattern.

| Page type | Examples | Purpose | Density | Motion | Primary action |
|---|---|---|---|---|---|
| **Institutional home** | `/` | Orientation; the institution in one page | Low | Up to one Level 4 (diagram) + optional one Level 3 | Academy open door |
| **Product overview** | Academy, Lab, Floor, Mind | The six questions (§14) | Low–medium | Level 1–2; optional product diagram | The product's action |
| **Organisation** | About, Desk, Careers | Credibility, conduct, people | Low | Level 1–2 | None / Careers / Contact |
| **Listing** | Academy events | Find and compare | Medium | Level 1 | Open a record |
| **Detail** | Event detail | Decide | Medium | Level 1 | Register |
| **Flow** | Bridge, confirm registration, application, Access, verify | Complete one task | Focused, single column | Level 1–2 | One action per step |
| **Environment** | My Academy, Lab dashboard | Repeated work | Operational (higher) | Level 0–2 | Task-specific |
| **Editorial** | Insights, research [future], resources | Read | Reading width | Level 0–1 | None / related |
| **Legal & trust** | Terms, privacy, risk, impersonation | Inform precisely | Reading width | Level 0 | None |
| **System** | 404, error, maintenance | Recover | Low | Level 0 | Route back |

### 22.1 Homepage model

`[assumption]` — to be prototyped; copy subject to review:

1. **Declarative identity** — one sentence on what WOLVSTREET is (§5.1), no outcome promise, no hero image.
2. **How WOLVSTREET is organised** — the ecosystem structure (static-first diagram; honest status per product).
3. **The open door** — upcoming Academy events (real data; if none, say so and link to Academy).
4. **Method and principles** — build capability not dependency; risk first; process over prediction (v2 §2, §56).
5. **How WOLVSTREET operates** — Desk and conduct, briefly; links to Organisation.
6. **Thinking** [future] — research/insights when they exist.
7. **Footer** — participation, organisation, legal & trust, risk statement, impersonation notice.

No statistics section until real, material operating facts exist (§7.6 finding 8; v0.1 R-06).

---

## 23. Future Evolution

`[future]` — none of this is a current requirement.

| Future | How the architecture absorbs it |
|---|---|
| **WOLVS Intelligence** (v2 §31) | Added as a peer in the participation/offer layer and as an environment behind the bridge when it becomes a product; likely its own audience (professional investors) with more formal tone and denser data components. Its public presence requires a product decision first (v2 §48: "once sufficiently developed") |
| **Insights / research** | Editorial page type and a nav slot, when real content exists (v0.1 §14) |
| **Financial Centres** | Real photography, venues on physical event pages, a locations page when they exist |
| **Floor / Mind environments** | Environment chrome, switcher and account layer already accommodate them |
| **Notifications** | Account-level preferences; product-level messages (Academy OQ-5) |
| **Layer 3/4, WOLVSTREET Network, WINR, tokenisation, DeFi** | **Nothing.** Not presented, not implied, no visual language borrowed in anticipation. The vision document is non-normative and WOLVSTREET must not be described as a blockchain or infrastructure company today `[confirmed, Vision §6.2]`. The design system's restraint is deliberately compatible with a more infrastructural future without signalling it now |
| **Internationalisation** | Labels chosen to translate cleanly (Access, Sign in, Register); type choices must be checked against Devanagari if Hindi is adopted (v0.1 Q-20) |

---

## 24. Open Questions

| ID | Question | Why it matters | Owner / next step |
|---|---|---|---|
| ~~FQ-01~~ | *(Resolved: separate `app.wolvstreet.com` host with a cookie session, Layer 1 D-02, D-14, D-40; §16.4.)* | — | — |
| FQ-10 | *(Closed by C3: Archivo is the single typeface.)* Monospace family | — | — |
| FQ-11 | *(Closed by C3: Archivo only; any editorial serif would be a new C3 design decision.)* Heading font rendering; editorial serif | — | — |
| FQ-12 | *(Closed by C3: no product colours or tints.)* Product identifier tints | — | — |
| FQ-13 | Light reading surface for long-form (requires v2 §49 amendment) | Readability | Product decision |
| FQ-14 | Light theme inside environments (requires v2 §49 amendment) | Long work sessions | Product decision |
| FQ-15 | Ecosystem diagram approach (v0.1 V1–V5) and its mobile form | Signature visual; honest representation | Prototype + hallway tests |
| FQ-16 | Two-tier vs. single-tier public header | Height vs. clarity | Prototype |
| FQ-17 | Does a "Ways to participate" page add value over the navigation? | Avoiding redundant pages | Usability test |
| FQ-18 | Signed-in account layer label ("Account", "My WOLVSTREET", name only) | Clarity for multi-environment users | Usability test |
| FQ-19 | "Access" vs. "Sign in" as the header label | Returning-user speed | Usability test (5–8 returning-user tasks) |
| FQ-20 | Should standalone account creation (no intent) ever exist? | DP-02 vs. user demand | **Reversed (Roshan, Issue #106, 2026-10-12): yes.** One global WOLVSTREET identity may be created without an event or environment; it confers no participation (§12.4). Earlier position (Issue #106, 2026-10-11): no, contextual only. Implemented in PR #125 |
| ~~FQ-21~~ | *(Resolved: neither; the link carries only its token and verification never signs in, D-18, Issue #94; §13.3.)* | — | — |
| FQ-22 | Multi-environment default destination: account layer vs. last-used environment | Speed vs. orientation | Usability test |
| FQ-23 | Mind relationship visibility in the account layer and switcher | Discretion / sensitivity | Product + Mind operating model (v2 §37) |
| FQ-24 | How the account layer learns a user's environments (per-domain calls / composition outside identity / list-all) | Must not become `ProductMembership` | Technical architecture task |
| FQ-25 | Impersonation/fraud notice and risk statement copy | Trust; legal | Legal review |
| FQ-26 | Whether FAQ remains a standalone page or is distributed into product pages | IA simplicity | Content review |
| FQ-27 | Careers label ("Careers" vs. "Join the team") and its relation to Desk | Avoid implying Academy → Desk progression | Content review |

Inherited and still open (not answered here): Academy OQ-4 (registration acknowledgement), OQ-5 (notifications); Lab LOQ-1 (billing), LOQ-8 (admission), LOQ-28 (public copy); identity deferrals (a production email vendor, password reset); v0.1 Q-01 (rendering), Q-02 (hosting), Q-16 (reference device), Q-19 (analytics/consent).

---

## 25. Explicitly Rejected / Deferred Directions

| ID | Direction | Status | Reason |
|---|---|---|---|
| FX-01 | Global `Sign Up \| Log In` (or `Sign in` + `Sign up` pair) in the header | Rejected | v2 §48.1; DP-02 |
| FX-02 | "Join WOLVSTREET" as a global CTA or account-creation label | Rejected | §11 — misstates identity ≠ membership; collides with careers convention |
| FX-03 | "Portal", "Enter", "Inside", "Member/Client access" as user-facing access labels | Rejected | §12.2 |
| FX-04 | Email-first "do you have an account?" sign-in | Rejected | Would defeat the backend's deliberate non-enumeration |
| FX-05 | A WOLVSTREET-level aggregated dashboard (widgets, feed, cross-product progress) | Rejected | Generic SaaS; blurs domain ownership; DD-26 |
| FX-06 | A generic `/portal` implementation now | Deferred | FQ-01; architecture should emerge from product workflows |
| FX-07 | Auto-completing an intent (e.g. registration) after sign-in without a confirm step | Rejected | State may have changed; acknowledgement may be required; the user should see the final state |
| FX-08 | Five-hue product accent system; high-chroma violet/cyan/emerald; green/red as brand colours | Rejected | §8.3 |
| FX-09 | Card tilt, hover zoom, glows, glassmorphism, orbit rings | Rejected | §8.5–§8.6; v2 §49 |
| FX-10 | WebGL/3D scenes, particle fields, scroll hijacking, smooth-scroll libraries, preloaders, cursor effects | Rejected | v0.1 R-02–R-04, R-11; §18 |
| FX-11 | Statistics row, testimonials, logo walls, investor/partner walls | Rejected until real, material and verifiable | §6; v0.1 R-06 |
| FX-12 | Stock photography of traders, offices or lifestyles | Rejected | v2 §41, §49 |
| FX-13 | Behavioural cross-promotion (e.g. Mind prompts from Lab journal data) | Rejected | Lab LOQ-25 default; DD-24 |
| FX-14 | Any Layer 3/4 presence (Intelligence as current offer, Network, WINR, tokenisation, DeFi imagery) | Rejected for now | Vision §6.2; DP-11 |
| FX-15 | Messaging-app CTAs (Telegram/WhatsApp) | Rejected | Signal-group association; impersonation risk |
| FX-16 | Light theme / light reading surfaces | Deferred | Requires v2 §49 amendment (FQ-13/14) |
| ~~FX-17~~ | Standalone account creation page | **Un-deferred** (2026-10-12): FQ-20 reversed; built on the Access screen (PR #125) | FQ-20, §12.4 |

---

## 26. Proposed Next Design Phase

> *(Status 2026-09-30.)* Written before C3. The C3 foundation has since settled the visual system and the implementation base; the remaining items apply as design work on C3.

Documentation and design exploration only; no production code `[decision]`.

1. **Review of this document** — product owner confirms or overturns `[decision]` items, especially DD-19 (no "Join WOLVSTREET"), DD-20 (Access / Sign in), DD-08 (neutral-first colour), DD-26 (thin account layer).
2. **Design exploration (low → high fidelity, outside the codebase):**
   - *(Closed by C3: typography and colour are settled — FQ-10–FQ-12.)* A colour-blindness and contrast pass on C3 pages.
   - Public header variants (FQ-16) at desktop and mobile.
   - Homepage and Academy event detail as the first two full-fidelity pages.
   - The bridge, Access, verification and confirm-registration screens as a complete mobile-first flow.
   - My Academy overview and the environment chrome/switcher.
   - Ecosystem diagram prototypes (FQ-15) with static, reduced-motion and mobile forms.
3. **Usability testing** (5–8 participants per round, including first-time and returning users on phones): FQ-17, FQ-18, FQ-19, FQ-22; the question "what is the relationship between Academy and Lab?" (v0.1 §21.2).
4. **Inputs required from other workstreams** before the corresponding UI can ship: a production email vendor and password reset; Academy OQ-4; the FQ-24 relationship-listing approach; approved public copy (LOQ-28).
5. **Then** scoped implementation tasks **on the C3 foundation**, adopting the relevant decisions from this document explicitly in each task.

---

## Validation Notes

Checked against the authoritative sources at `19c5edc`:

- **Product Architecture v2:** product definitions, the navigation concept (Academy · Lab · Floor · Mind · Desk, §48), Desk visible but not marketed (§30), no global `Sign Up | Log In` and the contextual CTA labels (§48.1), Portal location open (§48.1), visual philosophy (§49–§50) — respected; deviations beyond §49 are `[open]`.
- **Academy specification:** free/open, account-required registration with no guest path (OQ-1), participant created on first registration (BR-4), states (Confirmed / Waitlisted / Cancelled; event lifecycle), idempotent re-registration, My Academy scope (§16), no Lab coupling (BR-35) — respected.
- **Lab specification:** membership states and access semantics (§9.3), explicit admission only (LB-9), open admission model (LOQ-8), no Academy input (LB-19), dashboard as professional workspace (§22) — respected.
- **Identity ≠ product membership ≠ authorisation:** one WOLVSTREET account; relationships shown per product; no generic `ProductMembership` in UI or proposed APIs; relationship listing left open (FQ-24).
- **Contextual authentication:** all account creation is inside intents; Access is a quiet utility, not a signup CTA.
- **Layer 3/4:** only in §23 as `[future]`, explicitly excluded from presentation.

---

## Document history

| Version | Date | Change |
|---|---|---|
| 1.0.3 | 2026-10-12 | Implementation-state update after PRs #123 and #125 (Issue #106): standalone WOLVSTREET ID creation and the Access screen recorded as implemented, with the production gate (closed until the Terms/Privacy pages and verification email exist). DP-03, DD-20 and DD-22 now use "WOLVSTREET ID"; DD-20 records the implemented Access screen. §12.4 records Roshan's rule that the Access experience never narrates vertical rollout or availability. |
| 1.0.2 | 2026-10-12 | FQ-20 reversed by Roshan (Issue #106): standalone WOLVSTREET identity creation is allowed, one global identity, no participation implied. DD-21 (§12.4) revised, the §14 newcomer row updated and FX-17 un-deferred. Recorded as a decision only: the frontend still gates account creation on an intent until the Access slice. |
| 1.0.1 | 2026-09-30 | Status clarified: C3 is the canonical frontend foundation; this document is a design/UX specification layer applied to C3 where adopted, and defines no frontend architecture. "v1" is the document version. v0.1 retired with no authority. Visual sections, FQ-10–FQ-12 and v0.1-based technical direction marked superseded by C3. Title changed from "Frontend Design & UX Architecture v1". |
| 1.0 | 2026-09-29 | Initial design & UX architecture: first-principles visual direction, reference research, public IA and navigation, Join/Access evaluation, contextual authentication flows, authenticated experience model, public ↔ authenticated boundary, design-system direction, motion, performance, mobile, accessibility, open questions. Supersedes v0.1 on visual direction, IA, navigation and auth UX. |
