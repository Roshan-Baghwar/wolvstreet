> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](../README.md)
> and [the current documentation hierarchy](../../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# WOLVSTREET — Public Frontend Design & Architecture v0.1

**Status:** Working draft, v0.1. This is a living research and planning document, **not** a final architecture and **not** an implementation plan that has been approved.
**Date:** 27 September 2026
**Derives from:** [WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md](../../WOLVSTREET_PRODUCT_ARCHITECTURE_v2.md) (product source of truth, especially §38–§41 and §48–§53)
**Related:** [WOLVSTREET_Phase2_Engineering_State.md](../../WOLVSTREET_Phase2_Engineering_State.md) (§6.2–§6.4 public frontend state), [WOLVS_Academy_Product_Specification.md](../../WOLVS_Academy_Product_Specification.md) (§6 information architecture), [public-frontend-refinement.md](../public-frontend-refinement.md) and [public-brand-pages.md](../public-brand-pages.md) (historical implementation reports)
**Baseline inspected:** `dev` at `16382b2` (after Phase 2 Task 10, clean-slate schema reset)
**Scope:** The public-facing WOLVSTREET website served by `frontend/`. The admin console and future authenticated product applications are considered only where the public architecture must leave room for them.

> Nothing in this document changes application behaviour. It records what the
> public frontend is today, what it is trying to become, which principles are
> already agreed, which beliefs are still hypotheses, and what must be researched
> before implementation begins.

---

> ### The two sentences this document exists to protect
>
> **WOLVSTREET should not be a collection of static pages decorated with animations. It should be a lightweight, high-performance digital experience that makes the underlying WOLVSTREET ecosystem visible through interaction, information architecture, motion and visual storytelling.**
>
> **Sophistication is not measured by how much the browser has to render.**
>
> The objective is not to build the heaviest or most technically impressive website. The objective is to build a website that feels exceptionally sophisticated while remaining fast, responsive, accessible and maintainable.

---

## How to read this document

Every non-trivial statement carries a tag stating where its authority comes from. This follows the convention of the Academy and Lab specifications, extended for design work.

| Tag | Meaning |
|---|---|
| **[v2]** | Established by Product Architecture v2. Not open for re-decision here. |
| **[repo]** | A fact about the current code, verified against `dev` at `16382b2`. |
| **[confirmed]** | A principle agreed in the brief that commissioned this document. Can only be changed by an explicit, recorded decision. |
| **[assumption]** | What we currently believe but have not validated. May be overturned by research without contradicting anything. |
| **[open]** | An unresolved question requiring research. See §24. |
| **[deferred]** | A decision that should only be made closer to implementation. See §25. |
| **[rejected]** | An approach deliberately ruled out, with reasoning. See §26. |

Identifiers (e.g. `C-03`, `A-05`, `Q-07`) are stable so that later documents, issues and pull requests can cite them. When an item changes status, move it between lists and keep its identifier.

**For future engineers and AI agents:** do not treat a proposal in §11–§17 as a decision unless it also appears in §22 (Confirmed decisions). Proposals are written in the imperative for readability; their tag tells you their status.

---

## 1. Executive summary

WOLVSTREET's public website today is a single React 19 + Vite 8 single-page application (shared with the admin console) with a restrained dark visual identity, a small scoped CSS motion system, and five vertical pages (Academy, Lab, Floor, Mind, Desk) plus brand, careers, FAQ and legal pages. It is professionally built and deliberately modest. It is also static in the sense that matters: the five verticals are presented as parallel cards, and nothing on the site shows how they relate [repo].

The long-term direction is a site that makes the WOLVSTREET ecosystem *visible*: Academy (Learn), Lab (Develop), Floor (Practice), Mind (Sustain) and Desk (Operate) should read as layers of one institution, not as five products on a shelf [v2 §38, §57]. The benchmark for experiential sophistication is Sui; the benchmark for clarity is Aptos; neither is a template [confirmed].

The central architectural constraint is performance. Visual sophistication must operate inside an explicit performance budget, using the lightest technology capable of producing each intended experience [confirmed].

This v0.1 establishes:

- a design north star and a motion hierarchy (levels 0–5) with rules for what may move and why (§3, §6);
- an honest assessment of the current frontend, including several structural gaps unrelated to visual design — client-only rendering with no crawlable metadata, a single undivided bundle shared with admin, unknown public URLs redirecting to `/login`, duplicated token layers, and inconsistent breakpoints (§10);
- a proposed architecture that **keeps** React, Vite and React Router, and evolves the existing code rather than replacing it (§11);
- a single ecosystem registry concept that would drive navigation, cards, metadata and any future visualization from one source (§8, §12);
- a staged content strategy that deliberately does **not** introduce a CMS until defined triggers are met (§14);
- a performance-budget framework with the metrics we must set targets for, plus the current measured baseline (§18);
- clearly separated confirmed decisions, assumptions, open questions, deferred decisions and rejected approaches (§22–§26).

The most consequential open question is the **rendering strategy for public pages** (Q-01): whether to prerender public routes (most likely through React Router's framework mode, which the project already depends on at v7) or keep pure client-side rendering. That decision affects SEO, LCP and the shape of every later phase, and should be researched first.

---

## 2. Vision

### 2.1 What the site is for

The public website is the first place most people encounter WOLVSTREET [v2 §39]. It has four jobs, in order:

1. **Establish trust.** Show a serious institution through structure, transparency and quality of execution — not through claims [v2 §53].
2. **Explain the ecosystem.** Make clear what each vertical is, what it is not, and how the verticals relate — including that the progression is *optional depth*, not a funnel [v2 §40].
3. **Route people to the right depth.** Someone curious about markets should reach Academy's free material; someone seeking structured development should find Lab; someone interested in employment should find Careers. No one should be pressured.
4. **Become the substrate for product experiences.** Academy events and registrations, Lab applications, and later authenticated member areas will grow out of the public site (§19 of this document; Academy spec §6).

### 2.2 The feeling we are designing for

A visitor should come away thinking, roughly in this order [confirmed]:

1. *"This is unusually well engineered."*
2. *"This company seems serious."*
3. *"This isn't just a trading course website. There is a complete ecosystem behind it."*

The third reaction is the one the current site does not yet produce. It is the main design problem this document addresses.

### 2.3 Combined direction

> **Sui-level experiential sophistication + Aptos-level clarity + institutional financial restraint + WOLVSTREET's own identity.**
>
> Shorthand: **institutional credibility × immersive technology × restrained motion × strong information architecture.** [confirmed]

### 2.4 What "modern" and "sophisticated" mean for WOLVSTREET

Generic adjectives are not useful to an implementer. For this project:

| Word | Means | Does **not** mean |
|---|---|---|
| **Modern** | Current platform capabilities used well: fluid type, container-aware components, native view transitions and scroll timelines where supported, instant navigation, crisp vector graphics at any density. | Following visual trends (glassmorphism, gradient meshes, 3D blobs) that date quickly. |
| **Sophisticated** | The structure of the organization is legible; transitions preserve context; details are consistent everywhere (spacing, focus states, copy tone, numbering). | More layers, effects or rendering work. |
| **Immersive** | Continuous, spatially coherent navigation through the ecosystem: moving between verticals feels like moving within one environment. | Full-screen takeovers, scroll hijacking, loading screens, sound. |
| **Institutional** | Precise typography, measured tone, visible methodology, explicit risk language, stable layouts. | Stock-photo boardrooms, marble, gold-foil luxury. |
| **Dynamic** | The site reflects real, changing information (events, programmes, updates) and responds instantly to input. | Perpetual ambient animation. |
| **Restrained** | Every accent, motion and effect has a job. Most of the screen is calm at any given moment. | Plain or unfinished. |

---

## 3. Design north star

> **Make the underlying architecture visible.** [confirmed]

This is the lesson taken from Sui. For WOLVSTREET, "the architecture" is not blockchain infrastructure; it is the institution: how learning, development, practice, human performance and professional operation relate to one another and to the parent organization.

Three corollaries:

1. **The site should feel alive because the product and information architecture are alive — not because we added animations** [confirmed]. Motion is justified when it reveals structure (a relationship, a progression, a state change), and unjustified when it only decorates.
2. **Never use visual excitement to compensate for a lack of substance** [confirmed]. If a section feels like it "needs" an effect, the section usually needs better content.
3. **Beautiful and responsive, never beautiful but slow** [confirmed]. The user must never think "the website is beautiful, but it is slow."

A useful test for any proposed design element: *Would this still be worth including if the page had to load on a mid-range Android phone on a congested 4G connection?* If the answer is no, it either needs a lighter implementation or it does not belong.

---

## 4. Brand and visual principles

### 4.1 Preserved identity [repo, v2 §49]

The current identity is the foundation. It is evolved, not discarded [confirmed].

| Element | Current implementation | Status |
|---|---|---|
| Base | Near-black `--pub-bg: #0b0e10`, surfaces `#12171a`, warm off-white text `#eeeae1`, muted `#a9afb0`, lines `#2c3235` | Preserve |
| Geometry | Rectangular. Zero radius on header shell, menu panel, product cards and buttons | Preserve |
| Wordmark | Inter Variable, weight 800, uppercase, `.015em` tracking, with a 5px accent square | Preserve |
| Body/UI type | DM Sans Variable (self-hosted via `@fontsource-variable`) | Preserve |
| Display type | Inter at weight 500 with tight negative tracking; a Georgia italic accent word in hero headlines (`<em>`) | Preserve; see §4.4 note on font-family naming |
| Eyebrows/labels | Monospace (system `ui-monospace` stack), 11–12px, uppercase, `.16em` tracking, accent coloured | Preserve |
| Interaction | Colour and border changes on CTAs; no hover zoom; a persistent SVG arrow shared by all CTAs | Preserve [confirmed: no gimmicky hover zoom] |
| Decoration | Faint 48px grid, thin orbit rings, a one-time traced market-structure path | Evolve (see §8 and §13) |

### 4.2 Vertical accent system

Current accents [repo, `Public.css`]:

| Vertical | Accent | Verb [v2 §38] | Current treatment |
|---|---|---|---|
| Academy | Amber `#d7b56d` | Learn | Default site accent; three stepped "progression planes" in card art |
| Lab | Violet `#bfa3ff` | Develop | Route accent only; card art reuses Academy's planes |
| Floor | Cyan `#22c7d6` / `#43d5df` | Practice | Receding perspective grid |
| Mind | Emerald `#34d399` | Sustain | Reuses the Floor grid in emerald |
| Desk | Reuses Academy amber | Operate | Reuses the Floor grid in amber; explicitly "inherits the parent WOLVSTREET amber palette" |

Principles for evolving this system:

- **One site, five dialects** [confirmed]. Accents are a *dialect* of WOLVSTREET, not five brands. The base palette, geometry, type and spacing never change between verticals; only the accent hue, and eventually a vertical-specific motif (§4.3), vary.
- **Accent budget** [assumption]. On any screen, accent colour should occupy a small share of the visible area (eyebrows, a rule, the primary CTA, one graphic element). A proposed working rule: never more than one saturated accent-coloured surface (e.g. the primary button) per viewport. To be validated in design research.
- **Amber is the parent colour** [assumption]. Amber currently doubles as "Academy" and "WOLVSTREET/Desk". That is defensible — Desk is presented as the institution's own operation — but it creates an ambiguity: on the homepage, amber means both "the brand" and "Academy". Q-09 asks whether the parent brand should own a distinct neutral/amber and Academy a differentiated amber, or whether the shared amber is intentional.
- **Accents must work at every level of the motion hierarchy**, including static (Level 0). A vertical must be recognisable with all motion disabled.
- **Violet, cyan and emerald are high-chroma on near-black** and can drift toward "crypto/neon" if overused or glowing. Glows (`box-shadow` with accent colour) are currently used sparingly on card hover; keep them that way [assumption].

### 4.3 Vertical motifs (not yet decided)

Today only two card motifs exist: stepped planes (Academy, Lab) and a perspective grid (Floor, Mind, Desk). Three verticals therefore share one motif, which weakens the idea that each layer is distinct.

A direction to research [open, Q-10]: each vertical gets one *structural* motif derived from what it does, drawn from the same geometric vocabulary (1px lines, grid, rectangles, a single accent point):

| Vertical | Candidate motif idea | Rationale |
|---|---|---|
| Academy | Stacked or stepped planes (existing) | Foundations, accumulating knowledge |
| Lab | Iterative loop / measured grid with annotations | Practice → review → refine (Lab learning loop, v2 §12) |
| Floor | Spatial grid / floor plan (existing grid) | An environment, a place |
| Mind | A steady baseline, breathing-rate slow line, or concentric calm | Composure, sustainability |
| Desk | Precise instrument-panel or ledger rules | Control, governance, operation |

These are prompts for design exploration, not specifications.

### 4.4 Typography notes

- Wordmark: `'Inter Variable'` [repo].
- Headings: `--pub-font-display: Inter, 'Segoe UI', sans-serif` [repo, `PublicPages.css:2`]. The bundled `@font-face` is registered as `"Inter Variable"`, not `"Inter"`. Unless the visitor has Inter installed locally, headings may therefore be falling back to Segoe UI or the system sans. **This needs to be verified in a browser before any typography work** (Q-11); it may be an accidental divergence from the stated Inter direction.
- The Georgia italic accent word in hero headings is the only serif in the system. It is a distinctive signature; whether it scales across verticals and future editorial content is an open design question (Q-11).
- The public type scale is defined in `PublicPages.css` (17px body, 16px supporting, 19px lead, 15px labels, 12px eyebrows, fluid `clamp()` display sizes) [repo]. It should become part of the token system (§12.2).

### 4.5 Trust and anti-hype principles [confirmed, v2 §2, §41, §53]

This is non-negotiable and applies to design, copy, imagery, data visualization and motion alike.

The public website must **never** use:

- fake or unverifiable testimonials; fabricated student counts, success percentages, performance numbers or trading results;
- P&L screenshots, real or fake; fake "live" trading dashboards or tickers presented as WOLVSTREET activity;
- fake scarcity, countdown timers, "only N seats left" unless literally true and operationally enforced;
- wealth imagery (supercars, luxury lifestyle, "Dubai trader" aesthetics), profit guarantees, "get rich" messaging, or misleading performance claims.

It communicates professionalism through clarity, transparency, structure, methodology, real information and restrained presentation. The product should *demonstrate* professionalism rather than repeatedly claiming it [v2 §53].

**Specific implication for motion and data visualization:** any animated chart, number or "system state" must either represent real, sourced information or be unmistakably abstract/illustrative. The current hero path (`MarketGeometry`) is an abstract market-structure line with no axes, values or ticker — acceptable. A realistic-looking candlestick chart with prices would not be, unless it showed real, attributed historical data for an educational purpose. Animated counters ("10,000+ traders") are rejected outright unless the number is real, verifiable and material (R-06).

---

## 5. UX principles

1. **Orientation before depth.** At every point a visitor should know where they are in the ecosystem, what this vertical is for, and what the adjacent layers are. The ecosystem is the navigation model, not just a homepage section.
2. **Optional depth, never a funnel** [v2 §40]. Progression is presented as a choice driven by the visitor's goals. No dark patterns, no forced sequences, no pressure copy. CTAs describe what happens next honestly ("An enquiry is a conversation, not an enrolment or payment" is the current tone [repo], and it is right).
3. **Honest status.** Each vertical's real state is always visible: available, planned, coming soon, internal. Today's cards do this with status chips ("Coming soon", "Planned / Internal") [repo]; the future registry should make status a first-class field (§8.4).
4. **Content is visible by default.** Progressive enhancement: nothing depends on JavaScript or animation to be readable. The current reveal system already follows this ("Content is visible by default; observation only adds a one-time reveal" [repo, `PublicLayout.jsx`]).
5. **Stable layouts.** No layout shift from fonts, images, header state, or late-loading data. The current header already reserves a fixed slot and animates a pseudo-element instead of its own height [repo].
6. **Instant feedback.** Every interaction acknowledges input within one frame; nothing waits for an animation to finish before responding.
7. **Mobile is a primary context, not an adaptation** [confirmed]. Many visitors in the target market will arrive on phones from social media [v2 §39]. Every ecosystem visualization must have a first-class mobile form, not a degraded one (§15).
8. **Risk language is part of the experience, not a footer apology.** It is already present in the footer on every page [repo]; product pages should integrate risk framing where it is contextually relevant.

---

## 6. Interaction and motion principles

### 6.1 Governing rule

> **Nothing moves without a reason.** [confirmed]

Motion communicates hierarchy, relationships, transitions, state, progression, interaction, or information discovery. "Dynamic" does not mean more animation, particles, 3D, effects or scroll gimmicks [confirmed].

### 6.2 Motion hierarchy

| Level | Name | Purpose | Examples | Default technique | Reduced-motion behaviour |
|---|---|---|---|---|---|
| **0** | Static | Content that must remain stable and readable | Body copy, headings, legal text, prices, forms, risk statements | None | Unchanged |
| **1** | Micro-interactions | Acknowledge input; show affordance and focus | Button colour/border shifts, nav underline, accordion indicator, focus rings, card hover light | CSS transitions on `color`, `background-color`, `border-color`, `opacity`, `transform` | Instant state change; focus indicators unchanged |
| **2** | Transitions | Preserve context across changes of view | Route transitions between verticals, section entrances, accordion expand/collapse, menu open/close | CSS transitions/keyframes; View Transitions API (candidate); IntersectionObserver-triggered classes | Instant swap; no spatial movement |
| **3** | Ambient | Give a sense of a living environment at very low intensity | A slow grid drift, a light that follows scroll position, a single breathing accent point | CSS keyframes on `transform`/`opacity`, or CSS scroll-driven animations; paused when off-screen or tab hidden | Removed entirely |
| **4** | Structural / data | Communicate real relationships or information | Ecosystem relationship map, Lab learning loop, Academy event timeline, progression depth diagram | SVG + CSS, small purpose-built JS; Canvas 2D only if SVG node count becomes a problem | Static final state with full information preserved (the diagram still explains the system) |
| **5** | Spectacle | A single memorable moment that genuinely improves understanding | Possibly one homepage ecosystem "reveal" | Lightest technology that achieves it; heavier technology only with measured budget approval | Static equivalent; never required to access content |

Rules:

- **Level budget per view** [assumption]: at most one Level 3 element and at most one Level 4/5 element active in the viewport at a time. Levels 1 and 2 are unconstrained because they respond to the user.
- **Level 5 requires a written justification** in the relevant pull request stating what the visitor understands after it that they did not before, and its measured cost against the budget (§18).
- **Levels 3–5 must pause** when off-screen (IntersectionObserver) and when the document is hidden. The site already pauses all public animations on `visibilitychange` [repo].
- **No motion may delay access to content or input.** No entrance animation may exceed the current reveal duration without a reason.
- **Motion must be interruptible.** A user scrolling, clicking or navigating mid-animation always wins.

### 6.3 Existing motion tokens [repo, `PublicMotion.css`]

| Token | Value | Use |
|---|---|---|
| `--pub-fast` | 160ms | Colour/border feedback on links and nav |
| `--pub-standard` | 260ms | Buttons, underline, card light, accordion |
| `--pub-reveal` | 520ms | Section and hero entrance |
| `--pub-ease-action` | `cubic-bezier(.2, .8, .2, 1)` | Responses to input |
| `--pub-ease-page` | `cubic-bezier(.22, 1, .36, 1)` | Page-level and spatial movement |

These are a good foundation and should be extended rather than replaced (§13.2). The current reveal is deliberately small (opacity from 0.65 and 10px translate, 40ms stagger) [repo]; that restraint should be kept.

### 6.4 Existing interaction behaviour worth keeping [repo]

- Pointer-driven card lighting and tilt use refs, CSS custom properties and a cancellable `requestAnimationFrame`, not React state; they are gated to `(hover: hover) and (pointer: fine)` and disabled under reduced motion. This is the right implementation pattern for Level 1 pointer effects.
- Route changes reset scroll and move focus to `<main>`; hash navigation scrolls (instantly under reduced motion) and focuses the target.
- Accordion height animates via `grid-template-rows: 0fr → 1fr` with `inert`/`aria-hidden` on collapse — no fixed `max-height` hacks.

Open question: the product card tilt (at most ±1.5° per axis for Academy/Lab and ±2° for Floor/Mind/Desk in current code: a range of 3–4° scaled by a pointer offset of ±0.5) is the most "effect-like" element on the site. It is gated and subtle, but whether tilt belongs in the long-term language (versus light-only response) should be reviewed during Phase 1 design research (Q-12).

---

## 7. Performance principles

Performance is a **first-class design constraint**, not an afterthought [confirmed]. It is weighed at the same time as visual design, not after it.

### 7.1 Objectives [confirmed]

Fast initial rendering; immediate interaction; instant-feeling scrolling; smooth transitions; minimal input latency; no noticeable jank; no loading screens; no layout shift; strong mobile performance; graceful behaviour on slower devices and networks.

### 7.2 Principles

1. **Use the lightest technology capable of producing the intended experience** [confirmed]. Evaluate CSS → SVG → small vanilla JS/Web Animations API → Canvas 2D → WebGL, in that order, and stop at the first that works (§19).
2. **Do not artificially prohibit advanced technology either** [confirmed]. If WebGL is genuinely the lightest way to achieve a justified Level 5 moment, it can be used — lazily loaded, off the critical path, with a static fallback and a measured budget.
3. **Visual sophistication operates within an explicit budget** [confirmed] (§18). A feature that exceeds budget is redesigned, not waved through.
4. **The critical path is sacred** [assumption]. HTML, critical CSS, the wordmark and the hero text must render without waiting for JavaScript, animation code, or decorative assets.
5. **Compositor-friendly motion only** by default: animate `transform` and `opacity`. Animating layout properties (`width`, `height`, `top`, `margin`) or expensive paint properties (`filter`, `box-shadow`, `backdrop-filter`) on large areas requires justification. The header's `backdrop-filter: blur(12px)` on a full-width sticky element is a known cost on low-end mobile GPUs and should be measured (Q-13).
6. **Main-thread work in response to input must stay small.** No React re-render on scroll or pointer move; use refs, CSS variables and rAF (as the current card does).
7. **Performance is tested on representative hardware**, not only on development laptops (§18.4).

---

## 8. Ecosystem architecture

### 8.1 The model to make visible [v2 §1, §38–§40, §57]

```text
                         WOLVSTREET  (parent institution)
                              │
   ┌──────────────── trader-development progression ────────────────┐
   │   Academy  ──►  Lab  ──►  Floor                                 │
   │   Learn         Develop    Practice                             │
   │   open/free     structured optional environment                 │
   └────────────────────────────────────────────────────────────────-┘
         ▲               ▲           ▲
         └───────── Mind (Sustain) spans all stages ──────────┘

   Desk (Operate)          internal WOLVSTREET operation; not a customer stage
   Intelligence (Understand)  separate future product; not on the public site yet
```

Critical nuances that any visualization must respect:

- **Academy → Lab → Floor is a progression of increasing depth, not a funnel** [v2 §40]. It is modular: a person may be Academy-only, Academy + Lab, Lab + Floor, or potentially Floor-only [v2 §28]. A strictly linear conveyor-belt visual would misrepresent the product.
- **Mind is a cross-cutting layer, not a fourth step** [v2 §1: "Mind supports human performance and well-being across the ecosystem"]. It should be depicted as spanning or underlying the progression.
- **Desk is internal and must not be marketed like Academy, Lab or Floor** [v2 §30]. It may remain in the navigation. A visualization must never imply that Academy leads to a Desk job, or that Desk is something a visitor can buy into. The Careers relationship (Desk Trader as a planned role) is the only legitimate public pathway and must be framed as employment, not progression.
- **Intelligence is not the next level of Academy/Lab/Floor** [v2 §1]. It is absent from the current site [repo]; the architecture should be able to add it later as a peer layer without redesign (§8.4).
- The brief's conceptual list — WOLVSTREET → Academy → Lab → Mind → Floor → Desk — is read here as *the parent institution and its layers*, not a sequence. The ordering on screen is a presentation decision (Q-04), and current navigation order is Academy · Lab · Floor · Mind · Desk [repo].

### 8.2 Why this matters for design

The current homepage presents Academy, Lab, Floor and Mind as four equal cards in a grid, and omits Desk [repo, `Home.jsx`]. The cards are well crafted but communicate *parallel products*. The design problem is to communicate *layers of one system* — with different roles, different availability and different relationships — while staying honest about what exists today (only Academy and Lab have substantive public offerings; Floor and Mind are "coming soon"; Desk is "planned / internal").

### 8.3 Candidate visualization approaches [open, Q-03]

None of these is decided. They are listed so research can evaluate them against the same criteria.

| # | Approach | What it communicates well | Risks / costs | Likely technology | Mobile form |
|---|---|---|---|---|---|
| **V1** | **Static system diagram with interactive focus.** One SVG diagram of the ecosystem. Hover/focus/tap on a layer highlights its relationships and reveals a short description. | Relationships at a glance; honest status per layer; works with zero motion | Can feel like a slide; needs strong craft to feel premium | Inline SVG + CSS state; ~0 kB extra JS beyond a small handler | Vertical stack of the same diagram; tap to expand |
| **V2** | **Scroll-driven progressive narrative.** As the visitor scrolls, the diagram assembles layer by layer: parent → Academy → Lab → Floor, then Mind appears across them, Desk appears set apart. | Order, depth and the "one system" idea; strong storytelling | Scroll-linked motion is easy to overdo; must never hijack scroll; needs careful reduced-motion design | CSS scroll-driven animations (`animation-timeline: view()`) with IntersectionObserver step fallback; sticky positioning | Same narrative in a single column; steps triggered by IntersectionObserver |
| **V3** | **Interactive node map / explorer.** A navigable map where each vertical is a node; selecting one transitions the whole view into that vertical's context. | Exploration; sense of a larger system | Highest design and a11y complexity; risk of "blockchain explorer" aesthetics; can obscure simple navigation | SVG + small JS state machine; possibly Canvas 2D for many nodes | Needs a list-based equivalent; a node map on 375px is rarely good |
| **V4** | **Contextual transitions between verticals.** No single diagram; instead, the *navigation itself* expresses the system — moving from Academy to Lab animates the shared frame, accent and motif so it feels like moving within one environment. | Coherence across the whole site, not just the homepage | Depends on View Transitions browser support; subtle — may go unnoticed | View Transitions API (React Router 7 supports a `viewTransition` prop on links); CSS fallback of an instant swap | Works identically on mobile |
| **V5** | **Layered depth model.** Verticals shown as stacked planes of increasing depth (extending the existing Academy "planes" motif), with Mind as a base layer and Desk as a separate structure. | Depth and "progression of increasing depth" literally | Pseudo-3D can look dated or heavy; must stay flat-rendered and crisp | CSS transforms on a few elements or pre-drawn SVG | Planes stack vertically |
| **V6** | **Rendered 3D/WebGL ecosystem scene.** | Maximum spectacle | Heavy JS and GPU cost, battery drain, poor low-end performance, accessibility burden, strong Web3 connotations — contrary to §7 and R-02 | Three.js or similar | Usually degraded |

Current working assumption [assumption, A-06]: a **combination of V1 or V2 on the homepage with V4 across the site** is the most promising route: a static-first SVG system diagram that can be progressively animated on scroll, plus contextual transitions that make the whole site feel like one environment. V6 is rejected for now (R-02). This must be validated with prototypes (§21.2).

### 8.4 Ecosystem registry (proposed) [assumption, A-07]

Vertical data is currently scattered: labels in `publicConfig.js` (`headerLinks`, `footerGroups`, `productRouteAccents`, `publicMetadata`), card copy hard-coded inside `ProductCard` as nested ternaries on boolean props (`floor`, `lab`, `mind`, `desk`), numbering in the same component (Mind and Desk both labelled "04"), and accents in CSS [repo].

Proposal: a single plain-JS ecosystem registry (e.g. `ecosystem.js`) as the source of truth for vertical identity, consumed by navigation, footer, cards, metadata, the future visualization and tests. Conceptual shape (illustrative only, not a schema commitment):

```js
{
  id: 'lab',
  name: 'WOLVS Lab',
  shortName: 'Lab',
  verb: 'Develop',            // v2 §38
  route: '/lab',
  accent: 'lab',              // maps to a CSS token set, never a raw hex here
  status: 'available',        // available | coming-soon | planned | internal
  audience: 'public',         // public | internal
  role: 'progression',        // progression | cross-cutting | internal | separate
  order: 2,
  relationships: [{ to: 'academy', kind: 'deepens' }, { to: 'floor', kind: 'optional-next' }],
}
```

Why this matters beyond tidiness: the visualization in §8.3 is *a rendering of this data*. If relationships live in data, the diagram, the navigation and the copy cannot drift apart, and adding Intelligence later is a data change plus design review, not a rewrite. This is the one piece of "architecture" that most directly serves the north star.

Keep it a plain module. It does not need a schema library, a CMS, or a package until a second application consumes it.

---

## 9. Information architecture

### 9.1 Current public routes [repo, `frontend/src/app/App.jsx`]

| Route | Purpose | In header | In footer |
|---|---|---|---|
| `/` | Ecosystem homepage | wordmark | wordmark |
| `/academy` | Academy | ✓ | Ecosystem |
| `/lab` | WOLVS Lab | ✓ | Ecosystem |
| `/floor` | Floor (coming soon) | ✓ | Ecosystem |
| `/mind` | Mind (coming soon) | ✓ | Ecosystem |
| `/desk` | Desk (planned internal) | ✓ | — (absent from footer) |
| `/about`, `/faq`, `/careers` | Brand pages | ✓ | Brand / Information |
| `/contact` | Enquiries (`#enquire`) | CTA only | Brand / Information |
| `/terms-and-conditions`, `/privacy-policy`, `/refund-policy`, `/risk-disclosure` | Legal drafts | — | Legal |
| `/login`, `/admin/*` | Admin (outside `PublicLayout`) | — | — |
| `*` (anything else) | **Redirects to `/login`** | — | — |

Observations:

- The header mixes ecosystem links (Academy…Desk) with brand links (About, FAQ, Careers) at equal weight: eight links plus a CTA, collapsing to a menu at ≤1100px [repo]. As the ecosystem becomes the navigation model, a clearer separation between *the system* and *the company* is worth researching (Q-05).
- Desk is in the header but not in the footer Ecosystem group or on the homepage. This may be intentional (v2 §30: visible but not marketed) and should be made explicit rather than accidental (Q-04).
- Unknown public URLs redirect to the admin login. `PublicLayout` contains a "Page not found" metadata fallback, but the router catch-all prevents it from ever rendering a public 404 [repo]. This is a UX, SEO and trust defect independent of any redesign (§10.3, F-03).

### 9.2 Future public IA (directional) [assumption]

Derived from the Academy specification (§6.1) and the dynamic-content list in the brief. None of these routes exist yet and none should be built before their product domains exist.

```text
/                                   Ecosystem home
/academy                            Academy overview
/academy/events                     Upcoming events           (Academy spec §6.1; backend data)
/academy/events/{slug}              Event detail + register   (backend data)
/academy/events/past                Past events/resources     (optional)
/lab                                Lab overview, methodology, membership
/lab/apply                          Application flow          (Phase 4)
/floor, /mind, /desk                Vertical overviews
/insights, /insights/{slug}         Articles, research        (only when content exists; §14)
/about, /careers, /careers/{role}, /contact, /faq
/legal/…                            Legal (current flat URLs are fine; do not rename without redirects)
/academy/me/…                       Authenticated participant  (Phase 5; Academy spec §6.2)
/admin/…                            Admin                      (separate application concern)
```

Principles: URLs are permanent public contracts; product-owned data lives under its vertical; editorial content is ecosystem-level (`/insights`), tagged by vertical rather than duplicated; authenticated areas are sub-trees of their vertical, not a separate domain, unless a later architecture decision says otherwise (Q-08).

---

## 10. Current frontend assessment

Verified against `dev` at `16382b2`.

### 10.1 Stack [repo]

| Area | Current |
|---|---|
| Framework | React 19.2 with `StrictMode` |
| Build | Vite 8, `@vitejs/plugin-react` 6, `appType: 'spa'`, strict port 5174, dev proxy `/api → :8000` |
| Routing | React Router DOM 7.18 in **declarative mode** (`<BrowserRouter>` + `<Routes>`); no data loaders, no framework mode |
| Styling | Plain CSS. Global `index.css` (admin-light token set), public scoped CSS under `.pub-site` in `Public.css`, `PublicPages.css`, `PublicMotion.css`; admin CSS in `styles/` and component folders |
| Fonts | `@fontsource-variable/inter` and `@fontsource-variable/dm-sans`, latin subset, `font-display: swap`, declared in `index.css` |
| Icons | `lucide-react` (public uses only `Menu`, `X`, `Mail`) plus a hand-built SVG `InteractionArrow` |
| State | Local component state; `AuthProvider` context wraps the whole app, including public routes |
| Lint | `oxlint` |
| Tests | `node:test` suites in `frontend/tests/*.test.mjs` that import content/config modules and assert on source text (e.g. route/nav/metadata consistency) |
| CI | `frontend-checks` job: `npm ci`, `npm run lint`, `node --test`, `npm run build` (Node 22) |
| Hosting | None configured. Requires SPA fallback to `index.html` for deep links |
| Animation libraries | None |
| Analytics | None found |

`apps/web` and `packages/ui` are README-only placeholders [repo]; there is no second frontend.

### 10.2 Measured baseline

Production build on `dev` at `16382b2` with the repository's non-live CI API fixture, measured for this document (Vite output):

| Asset | Raw | Gzip |
|---|---|---|
| `index.html` | 0.65 kB | 0.40 kB |
| JavaScript (single chunk, public + admin + auth) | 342.3 kB | 104.0 kB |
| CSS (single file, public + admin) | 69.2 kB | 13.8 kB |
| Inter Variable woff2 (latin) | 48.3 kB | — |
| DM Sans Variable woff2 (latin) | 36.9 kB | — |

No field or lab Core Web Vitals have been measured (no production host exists). These numbers are a starting reference, not a budget.

### 10.3 Findings

**Strengths [repo]**

- A coherent, restrained visual system already exists and matches v2 §49.
- Motion is centralized, token-based, gated for touch and reduced motion, paused when hidden, and free of libraries, loops, `transition: all`, custom cursors and scroll interception.
- Accessibility basics are unusually good for this stage: skip link, focus management on navigation, `aria-current`, accessible accordion, keyboard-operable menu with Escape handling, 44px+ targets, no nested interactive elements in cards.
- Progressive enhancement: content visible without IntersectionObserver; no layout shift from header state.
- Content already lives largely in plain JS modules (`academyContent.js`, `labContent.js`, `deskContent.js`, `careersContent.js`, `faqContent.js`, `legalContent.js`, `publicConfig.js`), which is the right seed for a content layer (§14).
- Small dependency surface.

**Structural gaps** (independent of visual redesign; referenced as F-nn)

| ID | Finding | Why it matters |
|---|---|---|
| F-01 | **Client-side rendering only.** `index.html` ships an empty `#root`; per-route titles and descriptions are set in a `useEffect`. | Crawlers and link-preview bots that do not execute JS see one generic title/description for every URL. LCP waits for the full JS bundle. No Open Graph, canonical or structured data exists. |
| F-02 | **One undivided bundle.** All public pages, the login page, the admin shell and the auth context are statically imported into a single ~104 kB gzip chunk; admin CSS ships to public visitors. | Public visitors pay for admin code. Every future feature (visualization, events, member areas) would add to the same critical chunk unless splitting is introduced. |
| F-03 | **Unknown URLs redirect to `/login`.** | A mistyped or stale public link lands a visitor on a staff sign-in screen; search engines see soft 404s pointing at an admin surface. |
| F-04 | **Two token systems.** `index.css` defines an admin-oriented light palette (`--wolvs-gold`, `--surface-page`, …); the public site defines its own under `.pub-site`, partly in hand-minified single-line CSS. Breakpoints are scattered (700, 1000, 1050, 1100, 1180, 1600px). | Hard to evolve consistently; minified source is difficult to review; inconsistent breakpoints produce uneven intermediate layouts. |
| F-05 | **Two accent-switching mechanisms.** `data-route-accent` on `.pub-site` and legacy `pub-cool` / `pub-mind` classes coexist. | Duplicated logic; easy to forget one when adding a vertical. |
| F-06 | **Vertical data scattered and boolean-prop driven** (§8.4). Mind and Desk share the "04" label. | Every vertical addition touches several files and a nested ternary; the ecosystem visualization would add another copy. |
| F-07 | **Heading font may not be the bundled Inter** (§4.4). | Possible silent divergence from the stated typography. Needs verification. |
| F-08 | **Unused assets likely present**: `src/assets/hero.png`, `react.svg`, `vite.svg`; `public/icons.svg`, `public/favicon.svg` (index uses `wolvstreet.svg`). No references found by search. | Minor hygiene; confirm before removal (not removed in this task). |
| F-09 | **No DOM, browser, visual-regression, accessibility or performance tests.** Existing tests are valuable but source-level. | Motion and responsive work cannot be safely evolved without them (§17). |
| F-10 | **Fonts are not preloaded**, and the woff2 files are discovered only after CSS loads. | Delays text rendering in the brand font; `swap` then causes a visible font change. |
| F-11 | **Documentation drift.** `README.md` / `frontend/README.md` still describe `POST /api/v1/leads` lead capture; the code now uses a `mailto:` fallback because the legacy Lead API was retired [Engineering State §6.2]. | Future agents may act on stale instructions. Documentation follow-up, out of scope here. |

**Content misalignment (not a frontend-architecture issue, but it constrains design)**

The Engineering State (§6.4) records that public Academy/Lab/Home/FAQ/legal copy still carries legacy positioning (a three-month paid Academy programme, an Academy-only "funded trader preparation" Lab, ₹4,999). Product Architecture v2 describes Academy as fundamentally free and open [v2 §3.2]. The redesign must not bake current copy into visual structures; copy replacement requires product and legal review (Lab LOQ-28) and is tracked separately.

---

## 11. Proposed frontend architecture

### 11.1 Stance

**Keep React, Vite and React Router. Evolve; do not rewrite** [assumption, A-01]. The stack is current, small, and capable of everything in this document. No reason found justifies replacing it. The one real architectural gap — server/prerendered HTML for public pages — can be closed within the existing React Router 7 dependency (Q-01).

### 11.2 Rendering strategy [open, Q-01 — the most important open question]

| Option | Description | Pros | Cons |
|---|---|---|---|
| **R1. Keep pure CSR** | Status quo, plus better static `index.html` metadata | Zero migration | F-01 remains: poor crawlability, JS-gated LCP, no per-URL social previews |
| **R2. Build-time prerender, same SPA** | A build step renders each public route to static HTML (e.g. using React 19's `react-dom/static` prerender APIs or a Vite prerender plugin) and hydrates | Fixes F-01 for static pages with minimal structural change | Custom build tooling to maintain; dynamic routes (events) need a separate answer |
| **R3. React Router framework mode** | Adopt React Router 7's framework mode (Vite plugin) with `prerender` for public routes and SPA/client rendering for admin and authenticated areas | Same library already in use; first-class per-route `meta`, loaders, code splitting, prerendering, and a path to server rendering later for dynamic content | Migration of routing and entry files; framework conventions to learn; hosting must serve prerendered HTML plus SPA fallback |
| **R4. Different framework** (Next.js, Astro, etc.) | Rewrite | Mature SSG/SSR ecosystems | A rewrite contradicts "evolve, do not rewrite"; not justified by any current need (R-09) |

Leaning [assumption, A-02]: **R3**, possibly reached via R2 if framework-mode migration proves disruptive. To be confirmed by a spike (§21.3) that measures migration cost, build output, hydration cost and hosting implications. Hosting choice (Q-02) interacts with this decision.

### 11.3 Application boundaries

- **Public, admin and future authenticated areas stay in one repository and, for now, one Vite application** [assumption, A-03], consistent with the modular-monolith direction and the placeholder status of `apps/web`. Extraction into `apps/web` only when a concrete need arises (separate deploy cadence, separate team, bundle isolation that splitting cannot achieve).
- **Separate at the route and bundle level instead** [assumption]: lazy-load admin and login; keep `AuthProvider` scoped to routes that need identity (today it wraps public routes too [repo]); keep admin CSS out of the public critical path.

### 11.4 Routing structure (proposed)

```text
<Root>
├── PublicLayout                      prerendered where possible; minimal JS
│   ├── marketing routes              /, /academy, /lab, /floor, /mind, /desk, /about, /careers, /faq, /contact, legal
│   ├── product-data routes           /academy/events, /academy/events/:slug     (Phase 3; data from backend)
│   ├── editorial routes              /insights, /insights/:slug                 (only when triggered, §14)
│   └── public 404                    real "not found" page with ecosystem navigation
├── Application flows                 /lab/apply, event registration             (Phase 4; lazy)
├── Authenticated member areas        /academy/me/*, /lab/me/*                   (Phase 5; lazy; AuthProvider here)
└── Admin                             /login, /admin/*                           (lazy; separate CSS)
```

Route-level code splitting (`React.lazy` in declarative mode, or route modules in framework mode) at each boundary above.

### 11.5 State management [assumption, A-08]

What state actually exists on the public site:

| State | Where it should live |
|---|---|
| Current route, hash, selected vertical, filters (e.g. event type) | The URL |
| Menu open, accordion open, hovered/focused diagram node | Local component state |
| Scroll-derived and pointer-derived visual values | CSS custom properties / refs; **never React state** |
| Reduced-motion and pointer-capability preferences | CSS media queries first; a tiny shared hook only where JS must branch |
| Backend data (events, programme availability) | Route loaders (if R3) or a small fetch helper with per-route caching |
| Identity/session | Auth context, scoped to authenticated route groups |

**No global state library** (Redux, Zustand, Jotai, etc.) and no server-cache library (TanStack Query, SWR) until a concrete, repeated need is demonstrated (R-07). Revisit when authenticated member areas with frequent mutations arrive (Phase 5).

---

## 12. Component architecture considerations

### 12.1 Layering (proposed)

```text
tokens        CSS custom properties: colour, type, space, radius, border, shadow, motion, z-index
primitives    Action (link/button + arrow), Eyebrow, Heading, Text, Surface/Panel, StatusChip, Rule, VisuallyHidden
patterns      ProductCard/VerticalCard, SectionHeading, PageIntro, Accordion, EnquiryPanel, StageList, LegalDocument
graphics      MarketGeometry, vertical motifs, EcosystemDiagram (future) — decorative or structural SVG components
sections      Home ecosystem section, product heroes, final CTA bands
pages         Route components; compose sections; own metadata
```

Rules [assumption]:

- **Composition over configuration.** Replace boolean-flag variants (`<ProductCard floor />`) with data-driven props from the registry (`<VerticalCard vertical={lab} />`).
- **Vertical theming by scope, not by prop.** A `data-vertical="lab"` attribute on any subtree remaps the accent tokens for everything inside it. This generalizes the existing `data-route-accent` mechanism so a Lab card on the homepage and the Lab page use identical theming logic (resolves F-05).
- **Graphics are components with a static-first contract.** Every graphic renders a complete, meaningful static SVG; motion is an enhancement layer applied by CSS or a small effect hook (§13).
- **Public components live under `src/pages/public/` until there is a second consumer** [repo convention]. Shared primitives are currently exported from `PublicLayout.jsx`; moving them into a `src/pages/public/components/` (or similar) folder is a reasonable Phase 0 step. **Do not create `packages/ui` until admin or another app genuinely shares public components** (R-08).
- No component library dependency (MUI, Chakra, shadcn-generated trees, etc.) for the public site; the visual language is bespoke and small [assumption].

### 12.2 Design tokens (proposed)

| Category | Current state [repo] | Proposed direction |
|---|---|---|
| Colour | `.pub-site` custom properties (base + 4 vertical sets of accent/soft/border/glow); separate admin palette in `index.css` | Three tiers: **primitive** (raw values) → **semantic** (`--pub-surface`, `--pub-text-muted`, `--pub-line`) → **vertical** (`--v-accent`, `--v-soft`, `--v-border`, `--v-glow` remapped per `data-vertical`). Admin palette stays separate. |
| Typography | Families as `--pub-font-*`; sizes as `--pub-*-size` in `PublicPages.css`; `clamp()` display sizes inline | One type scale file: families, sizes (fluid where appropriate), line heights, tracking, weights. |
| Spacing | Inline values (100px section padding, 42px heading gap, etc.) | A small spacing scale; section rhythm tokens. |
| Radii | Effectively 0 everywhere public; admin uses 6/8/10px | Document `0` as the public default; admin radii remain admin-only. |
| Borders | 1px lines using `--pub-line` and vertical border tokens | Keep; name widths explicitly. |
| Shadows / glows | Few, ad hoc | A two- or three-step elevation scale; glows limited to vertical tokens. |
| Motion | `--pub-fast`, `--pub-standard`, `--pub-reveal`, two easings | Extend with ambient/structural durations and distance tokens (§13.2). |
| Breakpoints | 700, 1000, 1050, 1100, 1180, 1600px scattered | A documented set (e.g. 4–5 values) used consistently; container queries for components (§15). Note: CSS custom properties cannot be used inside `@media` conditions, so breakpoints are a documented convention unless a build step is added. |
| Z-index | Ad hoc (`z-index: 30` header, etc.) | Named layers. |

**Implementation technology:** plain CSS custom properties in one or a few un-minified token files [assumption, A-09]. No token build pipeline (Style Dictionary, etc.), CSS-in-JS runtime, or utility framework migration unless a concrete need appears (for example, sharing tokens with native apps or a second web app). Whether to adopt CSS Modules, CSS cascade layers (`@layer`) or keep prefixed global classes is a Phase 0 decision (Q-14).

---

## 13. Animation architecture considerations

### 13.1 Technique ladder (use the first that works) [confirmed principle; ordering is an assumption]

1. **CSS transitions** on state changes (Level 1).
2. **CSS keyframes** for entrances and bounded ambient motion (Levels 2–3).
3. **CSS scroll-driven animations** (`animation-timeline: scroll()/view()`) for scroll-linked progress, where supported, with IntersectionObserver fallbacks (Levels 2–4). Support should be checked at implementation time; treat as progressive enhancement (Q-15).
4. **View Transitions API** for route and state transitions (Level 2), as progressive enhancement with an instant swap fallback.
5. **SVG** (static geometry, `stroke-dashoffset` drawing, CSS-animated groups) for structural graphics (Level 4). **Avoid SMIL** for maintainability and inconsistent control.
6. **Web Animations API / small vanilla JS** where sequencing or interruption needs imperative control.
7. **Canvas 2D** only when SVG DOM size or per-frame updates become a measured problem.
8. **WebGL** only for a justified Level 5 moment, lazily loaded, with a static fallback and budget approval.

A third-party animation library (GSAP, Motion, Lottie, etc.) is **not** adopted by default [confirmed: no animation dependencies now]. It becomes a candidate only if prototypes show that native techniques cannot achieve a *justified* effect at acceptable complexity, and its size is measured against the budget (§19).

### 13.2 Structure (proposed)

- **Motion tokens** extended from §6.3: add, for example, `--pub-ambient` (long, slow), `--pub-structural` (diagram steps), and distance tokens (`--pub-shift-sm` = the existing 10px reveal). Values to be decided in Phase 1.
- **One reveal mechanism.** Keep the single IntersectionObserver in `PublicLayout` that adds `pub-visible` to `[data-reveal]` elements, or replace it with CSS `view()` timelines where supported. Do not let components create their own observers ad hoc.
- **A tiny motion utility layer** (a few hooks, no dependency) if JS-driven motion grows: `usePrefersReducedMotion`, `useInView` (shared observer), `usePointerLight` (the current card logic, extracted). Only extract when a second consumer exists.
- **Reduced motion is designed, not bolted on.** Every Level 2–5 animation specifies its reduced-motion end state at design time (table in §6.2). The current blanket override in `PublicMotion.css` (`animation: none; transition: none`) is a good safety net but not a substitute for designed alternatives.
- **Pause everything non-essential** when hidden (existing `data-paused`) or off-screen.
- **No motion on the critical path:** animation code for Levels 4–5 is loaded after first render, and the static state of the graphic is part of the initial HTML.

### 13.3 Performance rules for animation

- Animate `transform` and `opacity`; use `will-change` only transiently, never globally.
- Bound the number of simultaneously animated elements (e.g. diagram steps animate as groups).
- No `requestAnimationFrame` loops that run while nothing changes; ambient motion prefers CSS so the browser can throttle it.
- Test every Level 3–5 animation on a low-end Android device with CPU throttling before merge (§18.4).

---

## 14. Content and data architecture

### 14.1 Two kinds of "dynamic content"

The brief lists future dynamic content. It helps to separate it by **owner**, because the answer differs:

| Kind | Examples | Owner / source of truth | Likely mechanism |
|---|---|---|---|
| **Product data** | Academy events, sessions, capacity state, registrations; Lab membership availability and pricing; programme updates tied to a product | The backend product domains (Academy V2, Lab V2), not a CMS | Backend API → route loaders or client fetch; prerender + revalidate where public and cacheable |
| **Structured marketing content** | Vertical descriptions, methodology, FAQs, risk framework copy, careers roles, legal documents | Product/legal owners; changes are reviewed | Version-controlled content modules in the repo (current approach) |
| **Editorial content** | Insights, research, articles, announcements, event write-ups | Editorial owners; potentially frequent | Repo-based Markdown/MDX first; a headless CMS only when triggered (§14.3) |

Much of what sounds like "CMS content" (Academy events, programme availability) is actually product data that must come from the backend, because registrations, capacity and status are enforced there [Academy spec §7–§9]. Putting it in a CMS would create two sources of truth.

### 14.2 Staged approach (proposed) [assumption, A-10]

| Stage | Mechanism | When |
|---|---|---|
| **S0 (now)** | Plain JS content modules per area (`*Content.js`, `publicConfig.js`) | Current |
| **S1** | Same, plus the ecosystem registry (§8.4); separate copy from component code; lightweight build-time or test-time validation of shape (existing `node:test` style is sufficient) | Phase 0–1 |
| **S2** | Product data from backend APIs for Academy events etc., with explicit loading/empty/error states designed as part of the visual system | When Academy V2 public APIs exist (Phase 3) |
| **S3** | Repo-based Markdown/MDX for editorial content, rendered/prerendered at build | When real editorial content exists and engineers can publish it |
| **S4** | Headless CMS (vendor not chosen) | Only when triggers in §14.3 are met |

### 14.3 When a CMS becomes justified [assumption]

Introduce a CMS only when **several** of these are true:

- Non-engineers need to publish or edit content without a code review cycle.
- Editorial cadence exceeds what repo-based publishing handles comfortably (e.g. multiple pieces per week).
- Editorial workflow is needed: drafts, scheduled publishing, previews for reviewers, roles.
- Content volume or localization makes repo-based files unwieldy.
- Legal/compliance review needs a tracked approval trail that Git review does not satisfy for the people involved.

Until then, a CMS adds hosting, cost, preview infrastructure, a security surface and a second source of truth without benefit (R-05). Any content claim published through any mechanism remains subject to the trust principles in §4.5.

---

## 15. Responsive strategy

**Mobile is designed first-class, not adapted later** [confirmed].

- **Contexts:** mobile (≈320–480px), large phone / small tablet (≈480–768px), tablet (≈768–1100px), laptop (≈1100–1440px), desktop/wide (≥1440px). The current public site already enforces a 320px minimum width and has been checked at 360, 390, 430, 768, 1024, 1280 and 1440px [repo, refinement reports]. Final breakpoint values are Q-06.
- **Consolidate breakpoints** (F-04) into a documented set, and **prefer container queries** for component-level adaptation (cards, diagram panels) so components respond to the space they are given rather than the viewport.
- **Fluid type and spacing** with `clamp()` (already used for display headings [repo]); extend to section spacing.
- **Every ecosystem visualization must define its mobile form at design time**, typically as a vertical, stepwise version of the same idea rather than a scaled-down desktop diagram (§8.3). A visualization without a good mobile form is not ready.
- **Touch is not hover.** Hover-only reveals are never the only way to access information. Current code gates hover effects behind `(hover: hover) and (pointer: fine)` [repo]; keep that pattern.
- **Viewport units:** use `dvh`/`svh` where full-height layouts are needed (the menu already uses `100dvh` [repo]) to avoid mobile browser-chrome jumps.
- **Performance is part of responsiveness:** mobile gets the same content but may receive lighter Level 3–5 treatments by design, not as an afterthought.
- **Landscape phones, split-screen tablets and 200% zoom** are part of the test matrix; 200% zoom and physical touch devices were not verified in previous milestones [repo, reports] and remain outstanding.

---

## 16. Accessibility strategy

Target [assumption, A-11]: **WCAG 2.2 Level AA** for all public pages, verified per release. (The previous reports measured specific contrast ratios but explicitly did not certify full-site conformance [repo].)

| Area | Current [repo] | Direction |
|---|---|---|
| Semantics | Landmarks (`header`, `nav` with labels, `main`, `footer`), heading hierarchy, lists | Keep; add a public 404; ensure every diagram has a text equivalent |
| Keyboard | Skip link; menu opens/closes with Enter/Space/Escape and restores focus; cards are single links; accordions operable | Every interactive diagram node must be reachable and operable by keyboard with visible focus, in a logical order |
| Focus | `:focus-visible` outlines in accent colour with offset | Ensure focus remains visible on every vertical accent against every surface; never animate focus indicators away |
| Route changes | Focus moves to `<main>` on path change; hash targets focused | Keep; consider announcing the new page title via the focused region; verify with screen readers |
| Reduced motion | Global and public-scoped overrides disable animation/transition; smooth scroll becomes instant | Design explicit reduced-motion states per animation (§6.2); verify with the real OS setting (not only harnesses, as prior reports note) |
| Contrast | Button states measured at 6.8:1–15.2:1 | Verify all text/accents, including violet/cyan/emerald on surfaces and muted text at small sizes |
| Screen readers | Decorative graphics `aria-hidden`; accordion regions labelled | Structural graphics (Level 4) are **not** decorative: provide an accessible name and an equivalent list/description of the relationships |
| Interactive components | Native elements used | Prefer native elements (`button`, `details`/`summary` where appropriate, `dialog`); follow WAI-ARIA Authoring Practices for anything custom |
| Motion safety | No flashing content | Nothing flashes more than three times per second; no large-area parallax; no auto-playing video with motion without controls |

Accessibility is an acceptance criterion for every phase, not a Phase 5 audit.

---

## 17. SEO strategy

Current state [repo]: client-rendered; single static `<title>` and `<meta name="description">` in `index.html`, updated per route in JS; no Open Graph/Twitter tags, canonical URLs, structured data, `robots.txt` or `sitemap.xml`; unknown URLs redirect to `/login`; domain `wolvstreet.com` not yet purchased; no host configured [publicConfig.js, public-brand-pages.md].

Direction:

1. **Crawlable HTML per public route** — resolved by the rendering decision (Q-01). This is the foundation for everything else.
2. **Per-route metadata** — title, description, canonical URL, Open Graph and Twitter card tags, generated from route data (the existing `publicMetadata` map is a good start). OG images: a small set of designed, static, per-vertical images (not generated at runtime) [assumption].
3. **Canonical URLs** once the production domain is confirmed; one canonical per page; trailing-slash policy decided once.
4. **Real 404 responses** for unknown public URLs (fixes F-03). With static hosting, this depends on host configuration (Q-02).
5. **`robots.txt` and `sitemap.xml`** generated at build from the route list; admin, login and authenticated routes excluded and `noindex`.
6. **Structured data** only where it is truthful and useful: `Organization` and `WebSite` site-wide; `Event` for real published Academy events (Phase 3); `FAQPage` markup has limited search benefit today but costs little if the FAQ is genuine. Never mark up reviews, ratings or offers that do not exist (§4.5).
7. **Semantic structure and performance** are ranking and quality signals in themselves; nothing in the visual system should hide primary content behind interaction.
8. **Stable URLs**; any rename ships with redirects.

---

## 18. Performance budget framework

> **Visual sophistication must operate within an explicit performance budget.** [confirmed]

Final targets are deliberately **not** set in v0.1 [deferred, D-01]. They should be set after the rendering decision (Q-01) and after baseline measurement on a real host. What follows is the framework: the metrics we will budget, how each is measured, and where a target will come from.

### 18.1 Metrics to budget

| Metric | Measured how | Current baseline | Target source |
|---|---|---|---|
| **LCP** (Largest Contentful Paint) | Lab (Lighthouse, WebPageTest) + field (RUM, if/when privacy-appropriate) | Not measured (no host) | Google's "good" threshold is ≤ 2.5 s at p75; we expect to aim tighter |
| **INP** (Interaction to Next Paint) | Lab (throttled) + field | Not measured | "Good" is ≤ 200 ms at p75; aim tighter given minimal JS |
| **CLS** (Cumulative Layout Shift) | Lab + field | Not measured; design already avoids known shifts | "Good" is ≤ 0.1; aim for effectively zero |
| **TTFB** | Lab + field | Depends on host/CDN (Q-02) | Set with hosting choice |
| **FCP** | Lab | Not measured | Derived from LCP target |
| **Initial JS (gzip) per public route** | Build output / bundle analysis in CI | ~104 kB for all routes (single chunk, includes admin) | Set after splitting; public routes should not carry admin code |
| **Total JS per route including lazy chunks** | Bundle analysis | Same as above | Budget per phase (e.g. the ecosystem visualization gets an explicit allocation) |
| **CSS (gzip)** | Build output | ~13.8 kB (includes admin) | Set after separating public/admin |
| **Fonts** | Build output + network waterfall | Inter 48 kB + DM Sans 37 kB woff2, latin subset, not preloaded | Number of families/weights/axes, preload policy, subset policy |
| **Images / video** | Asset pipeline checks | Essentially no raster imagery on public pages | Per-asset maximums by role (hero, card, OG) |
| **Initial page weight** (all transfer to first render) | WebPageTest | Not measured | Set per page type |
| **Request count on critical path** | WebPageTest | Not measured | Set per page type |
| **Animation smoothness** | Chrome DevTools Performance: dropped frames, long animation frames; manual on low-end device | Not measured | e.g. no dropped frames during Level 1–2 motion on the reference device |
| **Main-thread blocking** | Long tasks / Long Animation Frames during load and interaction | Not measured | Cap on long tasks during load |
| **Mobile performance** | Everything above on the reference device and network profile (§18.4) | Not measured | Mobile targets are the primary targets |
| **Network resilience** | Slow 3G/4G profiles, offline behaviour, failed-request states | Not measured | Content usable on slow profile; graceful error/empty states for product data |

### 18.2 Budget principles [assumption]

- Budgets are per **page type** (home, vertical page, content page, event detail) and per **phase**, not one global number.
- Every Level 4–5 feature receives an explicit allocation (JS, main-thread time, GPU cost) *before* it is designed in detail.
- Budgets are enforced in CI where mechanically possible (bundle size checks), and reviewed manually where not (smoothness on device).
- Exceeding budget requires a recorded decision in this document, not a silent merge.

### 18.3 Techniques already assumed available

Route-level code splitting; prerendered HTML; font preloading and subsetting; lazy loading of below-the-fold graphics and all Level 4–5 code; modern image formats (AVIF/WebP) with explicit dimensions; SVG optimisation (SVGO or equivalent) for any imported illustration; caching with hashed filenames (Vite already hashes assets [repo]).

### 18.4 Reference test conditions [open, Q-16]

To be decided: a named low/mid-range Android reference device (or CPU-throttle equivalent), a network profile (e.g. "Slow 4G"), and a desktop reference. Without named references, "fast on mobile" cannot be verified.

---

## 19. Technology evaluation

Initial, qualitative evaluation. Sizes are approximate and **must be measured** before any adoption decision (§21.3). "Fit" is for WOLVSTREET's public site specifically.

| Technology | Good for | Cost | Accessibility / reduced motion | Fit | Status |
|---|---|---|---|---|---|
| CSS transitions & keyframes | Levels 1–3 | Near zero; compositor-friendly when limited to transform/opacity | Easy to disable/replace via media query | Excellent | In use [repo] |
| CSS transforms (2D/3D) | Depth, tilt, planes | Near zero | Easy to neutralise | Good; keep 3D subtle | In use [repo] |
| CSS scroll-driven animations | Scroll-linked progress, diagram assembly | Near zero JS; runs off main thread where supported | Must pair with reduced-motion and fallbacks | Very promising | Research (Q-15) |
| View Transitions API | Route/state continuity between verticals | Near zero; progressive | Should be disabled under reduced motion | Very promising (V4) | Research (Q-15) |
| IntersectionObserver | Reveal triggers, pausing off-screen motion | Minimal | Neutral | Excellent | In use [repo] |
| Inline SVG | Diagrams, motifs, icons, drawn lines | Small; DOM cost grows with node count | Can carry titles/descriptions; stroke animations easy to disable | Excellent — primary structural medium | In use [repo] |
| Animated SVG via SMIL | Self-contained animations | Small | Harder to control/disable consistently | Poor | Avoid |
| Web Animations API | Imperative sequencing, interruption | No dependency | Controllable | Good for specific needs | Candidate |
| Canvas 2D | Many moving elements, data-dense visuals | Small library-free; CPU/GPU per frame | Needs a parallel accessible representation | Situational | Candidate only if SVG is insufficient |
| WebGL / Three.js | 3D scenes, shaders | Large library (typically well over 100 kB gzip for Three.js core), GPU and battery cost, device variance | Needs full alternative | Poor for current goals | Rejected for now (R-02) |
| GSAP | Complex timelines, scroll orchestration | Tens of kB gzip for core; plugins more | Manual | Possible if native techniques fail a justified case | Not adopted; evaluate only with evidence |
| Motion (formerly Framer Motion) | React-integrated animation, layout animations | Tens of kB gzip depending on features | `useReducedMotion` support | Possible; overlaps with CSS/View Transitions | Not adopted; evaluate only with evidence |
| Lottie | Designer-authored vector animation | Player is tens of kB gzip; JSON files can be large | Needs controls/alternatives | Poor fit for a restrained, code-native system | Not adopted |
| Smooth-scroll libraries | "Buttery" scroll feel | JS on every scroll; overrides native behaviour | Often harms accessibility and expectations | Poor | Rejected (R-03) |
| Video (MP4/WebM) | Real footage (future Floor space, events) | Heavy; must be lazy, muted, controlled | Must offer pause; no autoplay motion under reduced motion | Situational, for real content only | Future |
| Optimised raster (AVIF/WebP, responsive `srcset`) | Real photography when it exists | Moderate | Alt text | Good for genuine imagery | Future |

---

## 20. Research references

Reference sites were reviewed by the WOLVSTREET team before this document. They were **not** re-audited in a live browser for this v0.1; the observations below restate the team's findings and the principles to extract. A structured audit is part of the research roadmap (§21.1).

| Reference | What to study | What we explicitly do not take |
|---|---|---|
| **Sui** (sui.io) | Immersive storytelling; strong identity; sophisticated transitions; ecosystem visualization; interaction-driven exploration; dynamic presentation of technical concepts; the sense that the site represents an actual technological system. **Also a cautionary reference:** the team observed it can feel heavy or laggy depending on device and network. | Branding, visual identity, specific layouts, animations, graphics, Web3 aesthetics, any proprietary patterns [confirmed] |
| **Aptos** (aptosnetwork.com) | Information architecture; structured storytelling; content hierarchy; ecosystem presentation; clear navigation; purposeful interaction; balancing technical depth with approachable communication | Branding, layouts, Web3 aesthetics [confirmed] |

Principle: **extract principles, never copy** [confirmed]. Any future audit should record *why* a pattern works (the underlying principle) and *what it costs* (measured weight and interaction latency), not screenshots to replicate.

Additional categories to study (no specific sites selected yet): institutional finance, premium fintech, trading-technology firms, quantitative firms, enterprise software, premium SaaS, modern technology companies, high-quality product/portfolio sites (§21.1).

---

## 21. Research roadmap

Each area lists what we are trying to learn, why, candidate patterns/technologies, and unresolved questions. Research outputs should be recorded as amendments to this document (with a version bump), not as separate uncited notes.

### 21.1 Design research

| Area | Trying to learn | Why it matters | Patterns / sources | Unresolved |
|---|---|---|---|---|
| Institutional finance & quantitative firms | How serious financial organizations signal credibility with restraint | WOLVSTREET must read as an institution, not a course seller [v2 §2] | Asset managers, exchanges, research-led firms, quant funds | Which specific references; how far "institutional" can go before it feels cold |
| Premium fintech & trading technology | How technical products present complexity clearly and responsively | Lab and future Intelligence are technical products | Brokerage/infra/data-platform sites (for presentation, not positioning) | How to borrow data-visual language without implying trading signals |
| Enterprise software & premium SaaS | Product-architecture storytelling; platform diagrams; IA for multi-product companies | The ecosystem is a multi-product platform | Platform "how it fits together" pages | How much diagrammatic explanation visitors tolerate |
| High-quality product/portfolio sites | Craft: typography, rhythm, transitions, detail | Sets the bar for "unusually well engineered" | Award-level but performant sites | Separating genuine craft from expensive spectacle |
| Sui / Aptos structured audit | Principles, and measured cost of each (weight, INP, jank on mid-range device) | Turn inspiration into testable principles; confirm the "heavy" observation with data | WebPageTest, DevTools traces | Which of their effects can be matched at a fraction of the cost |
| Vertical identity | How five accents and motifs stay one brand (Q-09, Q-10) | Core to §4.2 | Multi-brand/sub-brand systems | Amber ownership; motif per vertical |

### 21.2 Interaction research

| Area | Trying to learn | Why | Patterns / tech | Unresolved |
|---|---|---|---|---|
| Ecosystem visualization | Which of V1–V5 (§8.3) best communicates "layers of one system" | The north star | SVG prototypes; hallway tests with 5–8 people asking "what is the relationship between Academy and Lab?" | Homepage-only vs site-wide; how to depict Mind and Desk honestly |
| Scroll experiences | How far scroll-linked storytelling can go without hijacking or fatigue | V2 depends on it | CSS scroll timelines, sticky sections | Maximum narrative length; mobile behaviour |
| Page transitions | Whether View Transitions make verticals feel like one environment | V4 depends on it | View Transitions API with React Router | Perceived value vs subtlety; behaviour on back/forward |
| SVG animation | Line drawing, grouped reveals, relationship highlighting at low cost | Level 4 medium | `stroke-dashoffset`, CSS on SVG groups | DOM size limits on low-end mobile |
| Lightweight motion & micro-interactions | Whether card tilt stays; hover light vs no hover | Level 1 language consistency (Q-12) | Current card implementation | — |
| Data visualization | How to show real, sourced information (event schedules, curriculum structure, learning loop) without implying trading performance | Trust (§4.5) and "alive because the architecture is alive" | Timelines, structure diagrams, stage maps | What real data exists at each phase |
| Interactive storytelling | Balancing exploration with direct navigation | Visitors must still find Academy in one click | Progressive disclosure | — |

### 21.3 Technical research

| Area | Trying to learn | Why | Candidates | Unresolved |
|---|---|---|---|---|
| Rendering strategy spike (Q-01) | Cost and benefit of R2 vs R3 | Blocks SEO, LCP and routing design | React Router 7 framework mode + `prerender`; React 19 static prerender APIs | Migration effort; hosting implications; hydration cost |
| Code splitting | Public/admin separation; per-route chunks | F-02 | `React.lazy`, route modules | Resulting per-route sizes |
| Animation library performance | Whether any library is ever needed | Avoid unnecessary dependencies | Measure GSAP/Motion vs native equivalents on reference device | — |
| CSS vs SVG vs Canvas vs WebGL | Where each breaks down for our diagrams | Technique ladder (§13.1) | Prototype the same diagram in SVG and Canvas | Node-count threshold |
| Browser compatibility | Current support for scroll-driven animations, View Transitions, container queries, `:has()` across our audience's browsers | Progressive enhancement design | Can I Use / MDN at implementation time; audience browser data once analytics (if any) exist | Minimum supported browser policy (Q-17) |
| Asset optimisation | Font preload/subset strategy; OG image pipeline; SVG optimisation | F-10, SEO | Vite asset handling, SVGO | Whether to keep two variable families |
| Mobile performance | Real cost of `backdrop-filter`, sticky elements, large SVGs on low-end Android | §7.2 | Device testing | Reference device (Q-16) |
| Accessibility with motion | Designed reduced-motion alternatives; screen-reader experience of diagrams | §16 | Manual testing with NVDA/VoiceOver/TalkBack | — |
| Testing tooling | Minimal toolchain for DOM, browser, visual, a11y and performance tests | F-09 | Vitest + Testing Library; Playwright; axe-core; Lighthouse CI; Playwright screenshots | Tool choice (Q-18); CI time cost |
| Hosting | Static + CDN vs server runtime; 404 handling; headers; caching | Q-02; affects R3 | Static hosts, CDN-backed platforms | Requires business decision on domain and provider |

### 21.4 Testing strategy (to be decided, Q-18)

Current: `node:test` source-level checks in CI [repo]. Candidate additions, introduced incrementally and only as each becomes useful:

| Layer | Purpose | Candidate |
|---|---|---|
| Component tests | Primitives/patterns render correct semantics and states | Vitest + Testing Library (Vite-native) |
| Integration / E2E | Navigation, menu, focus management, forms, route transitions | Playwright |
| Visual regression | Guard the visual system across breakpoints and verticals | Playwright screenshots at a fixed viewport set |
| Accessibility | Automated checks per route plus manual screen-reader passes | axe-core via Playwright |
| Responsive | Fixed viewport matrix (§15) in E2E | Playwright projects |
| Performance | Bundle-size budget in CI; Lighthouse CI against a preview build; manual device checks | Size check script; Lighthouse CI |
| Reduced motion | Emulated `prefers-reduced-motion` in E2E; manual OS-level check | Playwright `reducedMotion` emulation |

Existing source-level tests should be kept; they are cheap and have caught real drift (e.g. navigation/route/metadata consistency).

---

## 22. Confirmed decisions

Agreed in the brief that commissioned this document or established by v2/the repository. Changing any of these requires an explicit, recorded decision.

| ID | Decision | Source |
|---|---|---|
| C-01 | The public site's purpose is to make the WOLVSTREET ecosystem visible through interaction, IA, motion and visual storytelling — not static pages decorated with animation. | confirmed |
| C-02 | Performance is a first-class design constraint; visual sophistication operates within an explicit performance budget. | confirmed |
| C-03 | Use the lightest technology capable of producing the intended experience; do not prohibit advanced technology, but require justification. | confirmed |
| C-04 | Motion follows the Level 0–5 hierarchy; nothing moves without a reason. | confirmed |
| C-05 | Sui and Aptos are references for principles only; no copying of branding, identity, layouts, animations, graphics, Web3 aesthetics or proprietary patterns. | confirmed |
| C-06 | Preserve and evolve the existing identity: dark base, rectangular language, restraint, Inter wordmark, DM Sans body, no gimmicky hover zoom. | confirmed, v2 §49 |
| C-07 | Vertical accents (Academy amber, Lab violet, Floor cyan, Mind emerald, Desk amber-oriented) function as one coherent system. | confirmed, repo |
| C-08 | Anti-hype rules in §4.5 are absolute: no fake testimonials, numbers, results, P&L, dashboards, scarcity, timers, wealth imagery or guarantees. | confirmed, v2 §41 |
| C-09 | Academy → Lab → Floor is optional increasing depth, not a funnel; Mind supports across; Desk is internal and not marketed as a product. | v2 §1, §30, §40 |
| C-10 | Mobile is designed first-class. | confirmed |
| C-11 | No CMS, global state library, animation library, rendering engine, microservice or speculative design system is introduced prematurely. | confirmed |
| C-12 | The architecture must allow progression from the current foundation through Phases 1–5 without a rewrite at each stage. | confirmed |
| C-13 | This phase is documentation only; no implementation, redesign, dependency or animation changes. | confirmed |
| C-14 | Public content is visible without JavaScript-driven animation; reveals are enhancement only. | repo (existing behaviour), reaffirmed |
| C-15 | Reduced-motion preferences are honoured across the public site. | repo, reaffirmed |

---

## 23. Current working assumptions

Believed but not validated. Research may overturn any of these.

| ID | Assumption | How to validate |
|---|---|---|
| A-01 | React + Vite + React Router remain the right stack; no framework replacement is needed. | Rendering spike (Q-01) |
| A-02 | React Router 7 framework mode with prerendering (R3) is the best route to crawlable public HTML. | Spike comparing R2/R3 |
| A-03 | Public, admin and member areas stay in one Vite app for now, separated by lazy route boundaries. | Bundle analysis after splitting |
| A-04 | CSS + SVG + IntersectionObserver + (progressively) scroll timelines and View Transitions can deliver Phases 1–2 without an animation library. | Prototypes on reference device |
| A-05 | An ecosystem visualization can be static-first and still feel sophisticated. | Prototype + hallway tests |
| A-06 | V1/V2 on the homepage plus V4 site-wide is the most promising visualization combination. | Prototype comparison |
| A-07 | A single plain-JS ecosystem registry should drive nav, cards, metadata and visualization. | Phase 0 refactor proposal review |
| A-08 | The public site needs no global state or server-cache library through Phase 4. | Revisit at Phase 5 |
| A-09 | Plain CSS custom properties are sufficient for tokens; no token pipeline or CSS-in-JS. | Revisit if a second consumer appears |
| A-10 | Content can progress S0 → S3 without a CMS; product data comes from the backend, not a CMS. | Revisit when editorial cadence is known |
| A-11 | WCAG 2.2 AA is the appropriate accessibility target. | Product/legal confirmation |
| A-12 | A working accent budget of at most one saturated accent surface per viewport keeps the palette restrained. | Design research |
| A-13 | The motion-level budget (≤1 ambient and ≤1 structural element active per viewport) prevents overload. | Prototype review |

---

## 24. Open architectural questions

| ID | Question | Notes |
|---|---|---|
| Q-01 | **Rendering strategy for public pages:** R1 CSR, R2 build-time prerender, R3 React Router framework mode, or R4 other? | Highest priority. Blocks SEO (§17), LCP, routing (§11.4) and content S2–S3. |
| Q-02 | Hosting platform and its capabilities (static vs server runtime, real 404s, headers, caching, preview deployments). | Depends on business decisions (domain purchase pending [repo]). |
| Q-03 | Which ecosystem visualization approach (V1–V6), and is it homepage-only or site-wide? | §8.3 |
| Q-04 | How and where Desk appears publicly (header only? homepage? diagram set apart?) and in what order the verticals are presented. | v2 §30 permits nav visibility but not product marketing. |
| Q-05 | Should navigation separate "the ecosystem" (verticals) from "the company" (About, Careers, FAQ)? | §9.1 |
| Q-06 | Final breakpoint set and container-query strategy. | F-04 |
| Q-07 | How Intelligence (v2 §31) eventually appears, and whether the IA should reserve a place for it now. | Not on the site today. |
| Q-08 | Do authenticated member areas live under vertical paths on the main domain, or on a subdomain/separate app? | Affects cookies, CSP, bundle strategy. |
| Q-09 | Should the parent brand and Academy share amber, or should one be differentiated? | §4.2 |
| Q-10 | One distinct structural motif per vertical — which motifs? | §4.3 |
| Q-11 | Are headings actually rendering in bundled Inter? Should the Georgia italic accent persist across the system and editorial content? | §4.4, F-07 |
| Q-12 | Does product-card tilt remain part of the long-term interaction language? | §6.4 |
| Q-13 | Measured cost of the sticky header's `backdrop-filter` on low-end mobile; keep, reduce or replace? | §7.2 |
| Q-14 | CSS organisation: prefixed global classes (current), CSS Modules, and/or `@layer`? | §12.2 |
| Q-15 | Current browser support and fallback design for CSS scroll-driven animations and View Transitions. | Check at implementation time. |
| Q-16 | Named reference device(s) and network profile for performance testing. | §18.4 |
| Q-17 | Minimum supported browser policy. | Informs progressive-enhancement boundaries. |
| Q-18 | Testing toolchain additions and their order. | §21.4 |
| Q-19 | Analytics: is any needed, and if so what privacy-preserving option, and does it require a consent mechanism? | None exists [repo]; privacy policy and law must be reconciled first [public-brand-pages.md]. |
| Q-20 | Does the public site need internationalisation (e.g. Hindi) at any phase? | Affects content structure, fonts and layout. |

---

## 25. Future decisions

To be made closer to implementation, not now.

| ID | Decision | Decide when |
|---|---|---|
| D-01 | Exact performance budget numbers per page type and phase. | After Q-01, Q-02, Q-16 and baseline measurement on a real host |
| D-02 | Exact colour values for any accent adjustments; final type scale values. | Phase 1 design |
| D-03 | Exact motion durations/easings beyond existing tokens. | Phase 1 design |
| D-04 | Visualization design details, copy and final interaction model. | After Q-03 prototypes |
| D-05 | Whether any animation library is adopted. | Only if a justified effect fails with native techniques |
| D-06 | CMS vendor (if ever). | When §14.3 triggers are met |
| D-07 | Data-fetching pattern for backend product data (loaders vs client fetch; caching). | When Academy V2 public APIs exist; depends on Q-01 |
| D-08 | Extraction into `apps/web` / `packages/ui`. | When a second consumer or separate deployment need exists |
| D-09 | OG image design and generation approach. | With SEO work after Q-01 |
| D-10 | Public copy for each vertical. | After product and legal review (Engineering State §6.4, Lab LOQ-28) |

---

## 26. Rejected approaches

| ID | Rejected | Reasoning |
|---|---|---|
| R-01 | Copying Sui, Aptos or any reference's branding, layouts, animations or graphics; Web3/crypto aesthetics (neon gradients, glowing orbs, token-style visuals). | Inspiration only (C-05); Web3 aesthetics carry exactly the speculative connotations WOLVSTREET must avoid. |
| R-02 | WebGL/Three.js ecosystem scene or 3D hero as a default. | Heavy JS and GPU cost, device variance, battery drain, accessibility burden, Web3 connotation; contradicts C-02/C-03. Reconsider only for a justified, budgeted Level 5 moment. |
| R-03 | Scroll hijacking, scroll-jacked "slides", and smooth-scroll libraries that replace native scrolling. | Breaks user expectations, accessibility and input responsiveness; runs JS on every scroll. |
| R-04 | Preloaders, splash screens and loading-screen intros. | The site should render immediately; a loading screen is a performance failure made visible. |
| R-05 | Introducing a CMS now. | No editorial cadence or non-engineer publishing need yet; product data belongs in the backend (§14). |
| R-06 | Fake or unverifiable metrics, testimonials, results, P&L, scarcity, countdowns, fake live tickers/dashboards, animated vanity counters. | Trust principles (C-08, v2 §41). |
| R-07 | Global state or server-cache libraries now. | No state exists that needs them (§11.5). |
| R-08 | A formal shared design-system package (`packages/ui`) or component library now. | Only one consumer; speculative abstraction (C-11). |
| R-09 | Rewriting in a different framework now. | Current stack is capable; the real gap (prerendering) can be closed within it (§11.2). |
| R-10 | Micro-frontends or splitting the public site into separate deployable apps now. | No team or deployment need; contradicts the modular-monolith direction. |
| R-11 | Particle fields, custom cursors, cursor-following blobs, perpetual looping background animation, heavy parallax. | Decoration without information; cost without meaning (v2 §50). The current site already avoids custom cursors and loops [repo]. |
| R-12 | Autoplaying video backgrounds with motion by default. | Weight, distraction, reduced-motion conflicts; video only for real content with controls. |
| R-13 | Hover zoom on cards and images. | Confirmed as gimmicky for this identity (C-06). |
| R-14 | Stock-photo traders, luxury imagery, "trading lifestyle" visuals. | v2 §41, §49. |

---

## 27. Implementation roadmap

Phases are capability stages, not dates. Each must be possible without rewriting the previous one (C-12). **None of this is approved for implementation by this document.**

### Current — professional static/public foundation [repo]
Coherent identity, restrained motion system, accessible basics, content modules, one SPA shared with admin.

### Phase 0 — Foundation hygiene (proposed prerequisite; no visual redesign)
Architecture work that makes every later phase cheaper and does not change the visible design:
- Resolve Q-01 via a spike; adopt the chosen rendering approach for public routes.
- Public 404 page (F-03); route-level splitting of admin/login; scope `AuthProvider` (F-02).
- Consolidate public tokens into readable files; unify accent switching (F-04, F-05); document breakpoints.
- Introduce the ecosystem registry and data-driven vertical cards (F-06).
- Verify heading font (F-07); font preload (F-10); confirm and remove unused assets (F-08).
- Add minimal browser tests and a bundle-size check (F-09).
- Per-route metadata, canonical/OG scaffolding pending domain.
*Exit criteria:* no visual regressions; public routes ship without admin code; crawlable HTML per public route (if R2/R3 chosen); budget baseline measured.

### Phase 1 — Polished interaction and motion
- Finalize motion tokens and the level budget; designed reduced-motion states.
- Refine micro-interactions and section transitions; evaluate View Transitions between verticals (V4).
- Vertical motifs and accent refinements (Q-09, Q-10).
*Exit criteria:* all Level 1–2 motion within budget on the reference device; accessibility checks pass.

### Phase 2 — Ecosystem visualization
- Prototype V1/V2/V5 (and V4 continuity) against hallway tests and performance budget; choose one.
- Implement static-first SVG system diagram driven by the registry, with a first-class mobile form and a full text equivalent.
*Exit criteria:* visitors can explain the Academy/Lab/Floor/Mind/Desk relationship after viewing; no budget breach; works with motion disabled.

### Phase 3 — Dynamic content
- Academy events and programme information from Academy V2 public APIs (S2), with designed loading/empty/error states.
- Editorial content via repo-based Markdown/MDX (S3) if real content exists.
- Structured data for real events.
*Entry dependency:* Academy V2 public API and approved public copy (D-10).

### Phase 4 — Application and enrolment experiences
- Event registration; Lab application; any future neutral enquiry capability (a V2 Lead design is open [Engineering State §6.2]).
- Forms designed within the same visual and motion system; lazy-loaded flows.
*Entry dependency:* backend domains and legal review.

### Phase 5 — Authenticated member experiences
- `/academy/me/*` and Lab member areas as lazily loaded route groups with scoped auth.
- Revisit A-08 (state/data libraries) and Q-08 (domain/app boundary).
*Entry dependency:* identity and product domain readiness.

---

## 28. Risks and trade-offs

| Risk | Likelihood / impact | Mitigation |
|---|---|---|
| **Spectacle creep** — each phase adds "just one more" effect until the site is heavy | High / High | Motion-level budget (§6.2), performance budget with CI enforcement (§18), written justification for Level 5 |
| **Sophistication reads as hype** — accents glow, numbers animate, the site starts to look like a trading funnel | Medium / Very high (trust) | §4.5 rules, accent budget, review every visual against R-01/R-06/R-11 |
| **Visualization misrepresents the product** — implies a mandatory funnel, or Desk as a customer stage | Medium / High | Registry-driven relationships reviewed against v2 §1/§30/§40; product review of every diagram |
| **Visualization outruns reality** — a grand ecosystem diagram when only Academy and Lab have substantive offerings | Medium / Medium | Honest status is part of the diagram; design for "planned" and "internal" states explicitly |
| **Framework-mode migration disrupts admin or dev workflow** | Medium / Medium | Spike first; migrate public routes incrementally; keep admin in SPA mode |
| **Progressive-enhancement features unsupported in some browsers** | Medium / Low | Treat as enhancements with designed fallbacks; minimum browser policy (Q-17) |
| **Performance regressions go unnoticed without a host or field data** | High / Medium | Lab testing on reference device; bundle budgets in CI; preview deployments once hosting exists |
| **Accessibility regressions in interactive graphics** | Medium / High | Text equivalents required; automated + manual checks per phase |
| **Over-engineering** — tokens pipelines, packages, libraries added "for later" | Medium / Medium | C-11; D-08 triggers; this document's rejected list |
| **Under-engineering** — skipping Phase 0, layering visual work onto CSR and a single bundle | Medium / High | Phase 0 exit criteria as a gate for Phase 2 |
| **Content lag** — design ready before approved copy (legacy positioning still live) | High / Medium | Design with structural placeholders; do not bake copy into graphics; D-10 dependency |
| **Documentation drift** — this document diverges from code | Medium / Medium | Version bumps with each research amendment; cite IDs in PRs |

Key trade-offs acknowledged:

- **Prerendering vs simplicity.** Prerendering adds build and hosting complexity but is the only way to fix crawlability and JS-gated LCP (F-01).
- **Native platform features vs universal consistency.** Scroll timelines and View Transitions give the best cost/benefit but may behave differently across browsers; we accept graceful variance over shipping a library to every visitor.
- **Restraint vs memorability.** A restrained site risks being forgettable; memorability should come from clarity of the ecosystem idea and quality of craft, not from effects.

---

## 29. Definition of success

The future public frontend succeeds when:

1. **Understanding.** A first-time visitor can explain, unprompted, that WOLVSTREET is one institution with distinct layers — and roughly how Academy, Lab, Floor, Mind and Desk relate — after a single visit (validated by hallway/usability tests).
2. **Trust.** Reviewers consistently describe the site as serious, professional and non-hype; nothing on the site violates §4.5.
3. **Performance.** Every public page type meets the budget set under D-01 on the reference mobile device and network, and in field data once available. No one describes the site as "beautiful but slow."
4. **Responsiveness of interaction.** Input feels instant; no perceptible jank during scrolling or transitions on the reference device.
5. **Accessibility.** Public pages meet the chosen conformance target (A-11), including the ecosystem visualization's text equivalent and designed reduced-motion states.
6. **Discoverability.** Every public route serves crawlable HTML with correct metadata; unknown URLs return a real 404.
7. **Maintainability.** Adding a vertical (e.g. Intelligence) is a registry entry, tokens and design review — not a rewrite of navigation, cards and diagrams.
8. **Evolvability.** Phases 3–5 are added as new route groups and data sources without replacing the Phase 0–2 foundation.
9. **Restraint preserved.** At any moment, most of the screen is still.

---

## Document history

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-09-27 | Initial draft: repository assessment at `16382b2`, principles from the commissioning brief, proposed architecture, research roadmap, and separated decisions/assumptions/questions. |
