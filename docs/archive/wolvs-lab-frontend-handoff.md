> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# WOLVSTREET Academy, Lab, Floor, Desk and Careers frontend handoff

The coordinated public-frontend release was prepared on `feat/academy-funded-trading`. Existing Academy work was preserved and revised. No merge, deployment, backend change or payment integration was performed.

## Expanded public-site architecture

- `/desk` presents **WOLVS Desk** as WOLVSTREET’s planned internal proprietary trading operation. It covers purpose, exclusions, operating principles, a conditional trader lifecycle, risk governance, salaried employment with a possible conditional performance incentive, its separation from Academy and Lab, FAQs and a visible disclaimer. It does not solicit investment, deposits, account opening or customer-fund management.
- `/careers` presents three planned openings: **WOLVS Academy Trading Instructor**, **WOLVS Floor Manager**, and **WOLVS Desk Trader**. Each includes purpose, responsibilities, requirements, preferred redacted evidence and an early expression-of-interest CTA. No résumé upload, interview scheduling, applicant account or hiring promise is exposed.
- The shared header order is Academy, Lab, Floor, Desk, About, FAQ, Careers, followed by the unchanged Enquire CTA. The shorter `Desk` label is used in desktop and mobile navigation; full product references use `WOLVS Desk`. Contact was removed from both menus but remains a valid route and footer destination.
- Home and About present Academy, Lab, Floor and WOLVS Desk as a four-part ecosystem in a two-column desktop/tablet grid and a one-column mobile stack. The WOLVS Desk card is visibly labelled `Planned / Internal`, states that it is not a customer product and links to the unchanged `/desk` route.
- WOLVS Desk inherits the parent WOLVSTREET amber palette rather than defining a separate product colour. WOLVS Floor uses scoped cyan tokens: primary `#22c7d6`, accessible highlight `#43d5df`, soft surface `#22c7d614`, and border/glow `#43d5df55`. Academy and the neutral/shared routes retain the same approved amber palette, while Lab remains violet.
- Measured WCAG contrast is 10.90:1 for the Floor highlight on the page background, 10.16:1 on product surfaces, 10.90:1 for dark button text on the highlight, and 9.41:1 for the primary cyan on the page background.
- The latest typography refinement replaces Manrope Variable with locally bundled **DM Sans Variable** (`@fontsource-variable/dm-sans` 5.3.0, SIL Open Font License 1.1, `font-display: swap`). A local `@font-face` loads only `dm-sans-latin-wght-normal.woff2`; no runtime font CDN is used. The body stack is `"DM Sans", "Segoe UI", sans-serif`. Display headings retain their separate Inter/Segoe UI stack and serif emphasis. General body copy remains 16px/1.68, prominent supporting copy 18px, footer navigation/contact 14px, footer legal/copyright copy 13px, and form controls 16px.
- `PublicLayout` classifies `location.pathname` once through `publicRouteAccent()` and exposes the result as `data-route-accent` on the public shell. Central CSS tokens then drive the active `aria-current="page"` navigation text and underline plus the header wordmark dot. Academy and Desk use `#d7b56d`, Lab uses `#bfa3ff`, and Floor uses its established `#43d5df` highlight. Home, About, FAQ, Careers, Contact, legal and unknown paths also use the default amber. Query strings and hash fragments cannot affect classification because only `location.pathname` is supplied.
- Active navigation contrast against the page background (`#0b0e10`) is 9.88:1 for Academy/Desk amber, 9.13:1 for Lab violet and 10.90:1 for Floor cyan. Against the opaque header base (`#0c1013`) the corresponding ratios are 9.75:1, 9.01:1 and 10.76:1.
- The latest brand refinement retains DM Sans for public page text and introduces locally bundled **Inter Variable** exclusively for the shared header/footer `WOLVSTREET.` wordmarks (`@fontsource-variable/inter` 5.3.0, SIL Open Font License 1.1, `font-display: swap`). Only `inter-latin-wght-normal.woff2` is loaded. Both wordmarks reuse `BrandWordmark` and `--pub-font-wordmark`, retaining the earlier 800 weight, 21px desktop/19px narrow-mobile size, `.015em` tracking, uppercase text, no-wrap behavior and route-coloured dot. Navigation, buttons and page copy remain on DM Sans; display headings keep their existing separate stack.
- The route shell exposes centralized accent, highlight, soft, border and glow variables. Academy, Desk and neutral/shared routes use the single parent amber palette: `#d7b56d`, `#d7b56d14`, `#d7b56d55`, `#d7b56d24`; Lab uses `#bfa3ff`, `#bfa3ff14`, `#bfa3ff55`, `#bfa3ff24`; Floor preserves `#22c7d6`, `#43d5df`, `#22c7d614`, `#43d5df55`. The shared header uses this palette for inactive navigation hover/focus text, underlines, active state, focus outlines, the Enquire border and both wordmark dots. This removes the former cascade mismatch where the base navigation hover read the amber content token on Lab and Desk.
- A semantic `.pub-route-card` treatment applies the shared route soft overlay, border and glow to Academy curriculum/journey/reward cards, Lab service/process/ownership/pricing cards, Floor experience cards and Desk purpose/principle/lifecycle cards. Hover and `:focus-within` share the treatment, transitions are removed by the existing reduced-motion rule, and static cards retain the normal cursor. Disclaimers, prose, forms and Careers cards are excluded.
- Shared FAQ, metadata, Terms, Privacy and Risk Disclosure address WOLVS Desk and Careers. The legal drafts retain the existing no-deposit, customer-fund, provider-permission, allocation, incentive, expression-of-interest and credential-safety boundaries.

## Careers lead behavior

The existing lead API remains unchanged. The Careers form includes a role selector and maps submissions to `interested_in: null`, prefixing the message with `[Career: <visible role name>]`. The role query string from each CTA selects the matching role and the `#apply` fragment focuses the shared form. The optional experience summary reserves space for the prefix within the existing message limit. There are no public uploads. Success states say the team may contact suitable candidates and promise no deadline or interview.

Credential safety warning shown on the page and beside the form:

> Do not submit trading passwords, OTPs, API keys, recovery codes or unrestricted account access. Any performance evidence should be redacted to protect personal and financial information.

Careers disclaimer:

> These are planned openings and this page invites early expressions of interest. Submission does not create an employment offer, interview guarantee, salary entitlement, capital allocation or performance-incentive entitlement. Final roles remain subject to business launch, verification, employment terms, risk approval and applicable law.

WOLVS Desk disclaimer:

> WOLVS Desk is a planned internal WOLVSTREET operation and is not currently offered as a public investment or account-management service. WOLVSTREET does not accept public trading deposits or manage customer funds. Roles, account structures, capital allocations and performance incentives remain subject to employment terms, risk approval, legal review and applicable third-party provider rules.

## Product and implementation

- `/lab` is registered in the existing public SPA route tree with page metadata, desktop/mobile navigation and footer links. The shared NavLink active indicator and menu behavior are retained.
- Home and About show Academy, Lab, Floor and WOLVS Desk in that order. The current four-card layout uses two columns at desktop/tablet widths and stacks on mobile. Floor remains Coming Soon and WOLVS Desk remains Planned / Internal.
- Lab uses scoped violet tokens (`#bfa3ff` on the existing dark palette). The global header/footer retain their existing accent. Filled Lab buttons explicitly retain dark text on hover.
- The Lab page includes a hero, product explanation, Academy-only eligibility, ten services, five grouped process steps, account ownership, pricing, eight FAQs, disclaimer and enquiry form. The former reward pathway was removed because Lab membership is not payout- or reward-linked.
- Services: evaluation rule mapping, personal risk framework, position-size planning, readiness assessment, trading journal system, historical trade review, weekly performance review, psychology/accountability, payout-readiness review, and platform/rule orientation.
- Price is exactly **₹4,999 per month**, defined once in `labContent.js` and reused in the hero, pricing card, product card, Academy bridge, FAQ and terms. No renewal, cancellation, minimum term, discount or refund promise was added.
- Academy now links to Lab through a short separate-product bridge, without duplicating the full service catalogue.
- Shared FAQ, About, Contact, metadata, terms, refund and risk language align with the standalone membership. No third-party provider branding, affiliate links or discount codes were added.

## Accounts, payouts and rewards

Membership is exclusively for current Academy students and Academy graduates, subject to foundational readiness, screening and availability. Outside admission is not offered.

Students independently choose and pay external providers, use their own legal identity/email/KYC/payment method, retain exclusive access and execute every trade themselves. WOLVS never holds or uses credentials, operates accounts, provides live signals or trade-by-trade instructions, or receives/divides provider payouts.

Lab membership is not connected to qualifying payout milestones or WOLVS rewards. Any Academy reward policy is separate from Lab eligibility, membership, service delivery and fees.

## Exact visible Lab disclaimer

> For education and skill development only. WOLVS Lab is not a broker, investment adviser, portfolio manager or funded-account provider. WOLVS does not access or operate student accounts, provide live trade instructions, or guarantee evaluation passes, payouts or income. Students independently select, purchase and operate any third-party account and remain responsible for verifying its legality, eligibility, rules and regulatory status.

## Enquiry

The existing form and lead API are reused. Lab enquiries now map to the supported `interested_in: lab` classification while retaining `[WOLVS Lab enquiry]` message context. The Contact selector uses the same mapping. Message input reserves space for the prefix within the API limit. Validation, busy guard, loading, success and error handling remain in the shared form. There is no checkout or automatic admission.

## Verification

- Footer regression fix: all footer anchors now use the pathname-derived `--pub-route-highlight` for hover text and focus treatment. This replaces the former navigation-link hover rule that read the global `--pub-accent`, which appeared correct on Floor only because Floor also reassigned that content token. Academy, Desk and neutral routes remain amber; Lab is violet; Floor remains cyan. The footer wordmark dot continues using `--pub-route-accent`, and normal footer copy is unchanged.

- `npm run lint`: passed.
- `node --test tests/*.test.mjs`: all 20 passed. Vite test servers use independent ignored caches and disable WebSockets, resolving Windows cache and port collisions.
- `npm run build`: passed with `VITE_API_BASE_URL=https://api.example.invalid/api/v1`. Vite emitted a non-failing warning that the main minified JavaScript chunk is above 500 kB.
- The final build emits `dm-sans-latin-wght-normal` (36.93 kB) and `inter-latin-wght-normal` (48.25 kB). Against the preceding DM-Sans-only build, CSS changed from 153.21 kB / 24.78 kB gzip to 155.23 kB / 25.06 kB gzip and JavaScript from 506.88 kB / 137.81 kB gzip to 507.27 kB / 137.83 kB gzip. Inter and the shared route interaction rules add a 48.25 kB font request; CSS grows 2.02 kB uncompressed/0.28 kB gzip and JavaScript 0.39 kB uncompressed/0.02 kB gzip. The existing non-failing 500 kB chunk warning remains.
- `git diff --check`: passed. No separate formatter is configured.
- Complete tracked diff and new source/test files reviewed. Build output and test caches are ignored; no secrets, environment files, dependencies or generated output are included.
- Browser checks at 1440×900, 820×1180 and 390×844: homepage layouts, Lab direct load/refresh, hero/pricing, active navigation, mobile menu, Tab/Escape, FAQ Enter/Space, visible focus, Academy-to-Lab navigation and no horizontal overflow.
- The initial Desk/Careers expansion was checked in the connected browser at 1280×720 and 752×698. Naming, Floor colour and typography refinements require the additional browser results recorded below. Exact viewport and reduced-motion limitations are reported rather than inferred.
- The DM Sans and route-accent refinement was checked at 1280×720 and 752×698. Computed styles confirmed DM Sans on the public shell, supporting paragraphs, cards and footer; Inter remained the display-heading stack. Homepage supporting copy remained 18px/30.24px, card/body copy 16px/26.88px, footer navigation 14px, footer legal copy 13px and form inputs 16px. `document.fonts.check('16px "DM Sans"')` returned true. The local build and loaded stylesheet contain no runtime external-font URL. No visible font flash, new wrapping, card-height problem, navigation wrap or paragraph overflow appeared.
- At 1280×720, client navigation was explicitly checked through Academy → Lab → Floor → Desk → Careers → Home. Active text, underline and wordmark dot changed together to amber, violet, cyan, amber, amber and amber. About remained amber. Direct `/lab?source=academy`, refresh, `/desk#principles` and `/careers?role=WOLVS%20Desk%20Trader` retained pathname-derived accents. The Floor presentation remained visually unchanged and no checked route had horizontal overflow. The application redirects an unknown URL to `/login`; the route-classifier unit test verifies its safe default before that app-level redirect.
- At 752×698, the responsive menu showed the amber Academy active label and underline, retained the amber wordmark dot, opened without overflow, closed with Escape, restored focus to the menu button and showed its focus outline. The connected browser did not expose a 390px viewport, so a new narrow-mobile check is not claimed. Reduced-motion emulation and a numeric CLS trace remained unavailable.
- The Inter/card/header refinement was checked at 1280×720 and 752×698. `document.fonts.check()` returned true for both DM Sans and Inter Variable. Computed header and footer wordmarks used Inter Variable at weight 800, 21px and `.015em`, remained no-wrap, and shared the correct route-coloured dot; public body, navigation and cards remained DM Sans, inputs remained 16px, and headings retained their existing display stack. Academy, Lab, Floor and Desk active text/underline were checked along with two inactive keyboard focus states and the Enquire focus border per route; all resolved to the current route palette. The automation surface did not provide a non-activating pointer-hover operation, so the identical grouped hover selectors were verified through CSS regression tests while representative card hover was exercised with pointer placement on all four product pages.
- Representative route cards rendered amber, violet, cyan and amber overlays/borders/glows with no pointer cursor or layout movement. Lab’s pricing card also exposed the violet state through keyboard `:focus-within`. The strongest 8% tinted surfaces retain at least 13.03:1 contrast for primary text and 7.04:1 for muted text. Floor’s existing base cyan gradient remained unchanged. Desk, Careers and Home all use the parent amber palette; no stale violet or cyan state remained after route transitions. The four-card homepage remained two columns at 1280×720, FAQ expansion worked, and no checked route overflowed horizontally.
- The final Desk-amber release audit used 1280×720, 752×698 and 390×844. On `/desk`, computed route accent/highlight/soft/border/glow values were `#d7b56d`, `#d7b56d`, `#d7b56d14`, `#d7b56d55` and `#d7b56d24`; active text/underline, inactive keyboard focus, Enquire focus border, both wordmark dots, eyebrows, buttons and card hover all resolved to amber, and no element exposed the removed Desk colour. Academy → Lab → Floor → Desk → Careers → Desk → Home produced amber, violet, cyan, amber, amber, amber and amber without stale route state. The narrow viewport retained four one-column ecosystem cards, all audited pages had zero horizontal overflow, the Careers query selected WOLVS Desk Trader, FAQ keyboard expansion worked and empty enquiry validation focused the name field without submitting data.
- Browser console review for Home, Desk and Careers showed only Vite connection messages and the React development-tools information notice, with no warnings or errors. Success/error UI was reviewed in source and automated behavior tests; the connected browser could not safely intercept the API request, so those states were not triggered with populated data. Reduced-motion emulation remained unavailable.
- Enquiry CTA reaches `/lab#enquire`; empty-form validation focuses the name field and reports all required fields. Contact's Lab option was visibly selected. No populated enquiry was submitted; backend delivery and browser success/error states were not exercised. Payload mapping and API errors are covered by automated tests.
- Measured violet-on-card contrast 8.51:1 and dark-on-violet button contrast 9.13:1. Hover colour preservation was reviewed in CSS; an active hover state was not captured reliably in the browser.
- No application console warnings/errors were captured in completed browser checks. Some browser automation calls timed out; successful subsequent state checks were used for the claims above.
- Reduced-motion CSS remains intact. The connected browser exposes no reduced-motion emulation, so that mode was not browser-tested.

## Files

New in the Academy/Lab/Desk/Careers revision:

- `frontend/src/pages/public/Lab.jsx`
- `frontend/src/pages/public/labContent.js`
- `frontend/src/pages/public/Desk.jsx`
- `frontend/src/pages/public/deskContent.js`
- `frontend/src/pages/public/Careers.jsx`
- `frontend/src/pages/public/careersContent.js`
- `frontend/src/pages/public/publicLeadContext.js`
- `frontend/tests/labContent.test.mjs`
- `frontend/tests/deskCareers.test.mjs`
- `docs/wolvs-lab-frontend-handoff.md`

Updated (including prior uncommitted Academy files):

- `frontend/README.md`
- `frontend/package.json`
- `frontend/package-lock.json`
- `frontend/src/app/App.jsx`
- `frontend/src/index.css`
- `frontend/src/pages/public/About.jsx`
- `frontend/src/pages/public/Academy.jsx`
- `frontend/src/pages/public/academyContent.js`
- `frontend/src/pages/public/Contact.jsx`
- `frontend/src/pages/public/EnquiryForm.jsx`
- `frontend/src/pages/public/FAQ.jsx`
- `frontend/src/pages/public/faqContent.js`
- `frontend/src/pages/public/Home.jsx`
- `frontend/src/pages/public/PublicLayout.jsx`
- `frontend/src/pages/public/Public.css`
- `frontend/src/pages/public/PublicMotion.css`
- `frontend/src/pages/public/PublicPages.css`
- `frontend/src/pages/public/legalContent.js`
- `frontend/src/pages/public/publicConfig.js`
- `frontend/tests/academyContent.test.mjs`
- `frontend/tests/deskCareers.test.mjs`
- `frontend/tests/publicNavigation.test.mjs`

## Backend and documentation mismatches left unchanged

- `backend/app/core/evaluation_policy.py` still defines ₹15,000 evaluation fees.
- `backend/app/models/academy_flow.py` and `backend/app/services/evaluation_lifecycle.py` still implement paid milestones, WOLVS PRE/FINAL phases and early-completion eligibility.
- Reward creation in `backend/app/api/routes/rewards.py` still depends on passed WOLVS evaluation phases. The model retains a ₹50,000 default, retained amount, receipt and disbursement fields. These do not implement the new independent-provider-payout/separate-WOLVS-reward model.
- Existing admin/finance/consent workflows and historical acceptance documentation reflect those structures. No membership billing, graduate eligibility verification or new reward evidence flow was implemented.
- Historical public implementation documents and the root README still describe the earlier product architecture; the active frontend README and public site were updated. Historical acceptance reports were not rewritten.
- Public legal drafts were aligned at the content level; final membership and reward terms remain unresolved and require business/legal review.
- Careers still uses a generic lead record. Future backend work includes dedicated career classification, job-opening management, application status, secure résumé/evidence uploads, interview scheduling, applicant consent/privacy records and retention, and hiring audit history.
- WOLVS Desk has no operational backend. Future work includes trader onboarding and employment records, configurable risk policy, authorised account/allocation assignment, trade/performance ingestion, incident and rule-breach tracking, compensation/incentive calculation, student-to-employee separation, role-based access control and audit logging.

## Open decisions

Membership renewal mechanics; cancellation policy; refund policy; minimum duration if any; readiness-screening criteria; service-delivery limits and exact review arrangements beyond the stated weekly reviews; tax and legal treatment. Payout-milestone and reward mechanics are outside Lab scope.

Desk and Careers decisions remain: Desk launch timeline; permitted instruments; company-capital versus third-party-funded structure; provider approval requirements; Desk risk limits; salary bands; performance-incentive percentage and calculation; employment location and working model; Academy Instructor compensation; Floor Manager compensation; hiring stages; evidence-verification process; recruitment privacy and retention policy; whether external non-Academy traders can later apply; and whether WOLVS Desk should become a separate internal software domain. Final employment contract, recruitment privacy notice, compensation policy and proprietary-trading agreement require business/legal drafting outside this frontend milestone.
