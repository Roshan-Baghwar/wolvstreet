> **RETIRED — HISTORICAL RECORD ONLY. NOT A SOURCE OF TRUTH. NOT A DESIGN INPUT.**
> This document describes retired legacy architecture, code or product concepts.
> WOLVSTREET's current implementation is the v2 backend and the C3 frontend foundation.
> Do not derive requirements from this document. See [the archive index](README.md)
> and [the current documentation hierarchy](../WOLVSTREET_VISION.md#12-documentation-hierarchy).

# Admin UI design system — Batch UI-1

## Scope and principles

Batch UI-1 establishes the final visual foundation for the existing unified admin application and applies it comprehensively to the shell, navigation, top bar, login and Dashboard. Operational workspaces retain their routes and workflows and receive only the inherited font, semantic colour and compatibility-token baseline; their page-level restructuring is intentionally deferred.

The system is calm, operational and information-first: dark WOLVSTREET navigation, neutral application surfaces, restrained amber emphasis, modest radii and shadows, readable labels, and status colour only when it carries meaning. Cards are not nested for decoration and charts are not added without an analytical purpose.

## Baseline audit

The audit used a disposable SQLite development database, synthetic admin and synthetic Academy/Lab records. The real FastAPI and Vite applications were inspected at 1440×900, 1280×720, 768×900 and 390×844. No repository database, live API, public enquiry, payment or document was used. Screenshots were temporary browser observations and are not tracked.

Routes inspected: login, Dashboard, Students, Leads, Cohorts, Products, Enrollments, Finance overview/payments/subscriptions, Consent Templates, Operations overview/sessions, and the legacy evaluation/reward archives. Academy enrollment detail was inspected through the synthetic Student workspace. There is no standalone Appointments frontend route: appointment status is represented in the Leads admission pipeline, so a separate page could not be audited.

The claustrophobic appearance had objective causes:

- The admin inherited global Inter rather than the already-bundled DM Sans face.
- Sidebar links computed to 39px high and 13px text; section labels were 9px before later overrides.
- Most support, card, table and action copy was 12–13px. The Sessions search control computed to 11px.
- Several operational buttons and controls were 34–40px high.
- Dashboard labels and help text were 13px, with nine unrelated metrics in one uninterrupted grid.
- Page headers varied between 28, 29 and 31px, and line heights varied from 1.25 to 1.5 without a shared scale.
- Page-level CSS repeats `.page-kicker`, `.primary-button`, filter, state and badge concepts. Because component CSS is bundled globally, generic admin class names such as `.primary-button` and `.page-kicker` can influence another admin route.
- `--font-serif` was referenced by Operations without a declared root value. Batch UI-1 maps it to the admin body face rather than introducing another display font.
- Global reset/focus rules and dense legacy page rules remain intentionally unchanged because public-site and operational-page migration belongs to later batches.

### Before/after computed values

| Element/property | Before | Batch UI-1 |
| --- | --- | --- |
| Admin computed body font | Inter | DM Sans Variable |
| WOLVSTREET wordmark | mixed/inherited Inter | Inter Variable only |
| Desktop content gutter | 32px | 36px |
| Intermediate content gutter | 26px | 28px |
| Mobile content gutter | 16px | 16px |
| Desktop sidebar width | 252px | 272px |
| Collapsed sidebar width | 76px | 84px |
| Mobile drawer width | 280px | min(300px, viewport − 44px) |
| Sidebar link | 39px high / 13px text | 44px high / 14px text |
| Header | 78px desktop / 68px mobile | 80px desktop / 72px mobile |
| Header desktop gutter | 32px | 36px |
| Dashboard page title | 28px desktop / 24px mobile | clamp(28px, 3vw, 34px) |
| Dashboard section heading | 15px | 19px |
| Metric value | 29px desktop / 27px mobile | clamp(30px, 3vw, 38px) |
| Metric label/supporting copy | 13px | 14px |
| Metric card padding | 19×20px desktop / 17px mobile | 24px desktop / 20px mobile |
| Metric grid gap | 16px desktop / 12px mobile | 20px desktop / 12px mobile |
| Shared action baseline | 34–40px on audited pages | 44px for `.admin-button` |
| Shared field text | 11–14px on audited pages | 16px for `.admin-field` controls |
| Card radius | mostly 8px | 9px shared surface |

Existing page-specific buttons and fields that do not yet use the shared classes remain for UI-2/UI-3. Compatibility variables raise common legacy meta/body/control tokens to 14/15/16px without forcing a blind rewrite.

## Typography

Both fonts remain locally bundled through `@fontsource-variable/dm-sans` and `@fontsource-variable/inter`, with one `@font-face` per family and `font-display: swap`. No CDN or runtime font request exists.

- `DM Sans Variable`: all admin body copy, navigation, headings, tables, forms, buttons and supporting text.
- `Inter Variable`: only elements carrying the `.admin-wordmark` class and the compact `W` brand mark.
- System fallback: `"Segoe UI", sans-serif`.

The public application continues to use the same DM Sans bytes for body copy and Inter Variable for its wordmark. The local DM Sans face name was made explicit as `DM Sans Variable`; public selectors were updated to that name without changing sizes, spacing, colour, layout or emitted font assets.

## Semantic tokens

Tokens live under `:where(.admin-layout, .login-page)` in `frontend/src/styles/admin.css`; they do not match `.pub-site`.

- Type: `--admin-text-xs`, `--admin-text-sm`, `--admin-text-supporting`, `--admin-text-base`, `--admin-text-section`, `--admin-text-page-title`, `--admin-text-metric`.
- Space: `--admin-space-1` through `--admin-space-9` (4–36px).
- Surfaces: `--admin-bg-app`, `--admin-bg-sidebar`, `--admin-bg-header`, `--admin-surface`, `--admin-surface-elevated`.
- Borders/effects: `--admin-border-subtle`, `--admin-border-strong`, three restrained radii and `--admin-shadow-surface`.
- Text/brand: primary, supporting and muted text; amber accent and focus ring.
- Status: success, warning, error and information.

Compatibility aliases preserve current operational pages until their page-level migration.

## Shared structures

- `.admin-page`, `.admin-page-header`, `.admin-page-title-block` and page title/supporting classes.
- `.admin-section` and `.admin-section-header`.
- `.admin-surface`.
- `.admin-button` with primary, secondary, quiet and destructive variants; disabled styling uses distinct border, surface, text and cursor—not opacity alone.
- `.admin-field`, help and validation text, with 16px controls.
- `.admin-status-badge` with neutral, pending, success, warning, error, historical and information variants. Labels remain required; colour is not the sole signal.

These are intentionally small structural primitives, not a component-library replacement.

## Shell, navigation and header

The desktop sidebar is sticky and viewport-height constrained; its navigation area independently scrolls and uses overscroll containment. The active route has `aria-current="page"`, amber text, an amber edge marker and a distinct dark surface. Touch targets are 44px. At 1180px it becomes an 84px icon rail; at 760px it becomes a drawer.

The mobile drawer locks background scrolling, makes the obscured main region inert, closes with its close control, backdrop, route selection or Escape, and restores focus to the menu trigger. Long navigation remains scrollable. The top bar is sticky, route-aware, 80px desktop/72px mobile, and exposes the WOLVSTREET wordmark, current context, notification status and admin profile without changing authentication actions. A skip-to-content link was added.

## Dashboard reference page

The Dashboard now separates:

1. Operational counts.
2. Purpose-aware billing and gross collections.
3. Academy term lifecycle.
4. Recent actionable activity and common actions.

Academy and Lab gross collections have distinct restrained accents; pending orders and finance-review-required records are visually separate. The UI still uses backend calculations and never relabels gross collections as revenue or profit. Metric numerals use tabular figures. Skeletons retain card geometry; summary and activity errors have explicit retry actions. Desktop grids never exceed four operational or three finance cards per row and reflow to two and then one column.

## Responsive and accessibility expectations

- Desktop: 36px gutters and full navigation at 1440×900/1280×720 where space permits.
- Intermediate: navigation collapses at 1180px; gutters are 28px and tables keep their existing internal scrollers.
- Mobile: 16px horizontal gutters, one-column metrics, wrapped actions, viewport-bounded drawer and dialogs managed by existing page CSS.
- Body/supporting line height is approximately 1.55–1.65, controls 1.4 and headings 1.16–1.3.
- Keyboard focus uses a visible amber 2px ring with 3px offset. Active navigation also has non-colour surface and edge cues.
- Existing `aria-live`, status and alert roles are preserved. Reduced-motion rules bound animation and transitions inside admin and login roots.

Browser checks cover the target viewport layouts, active navigation, Escape/focus restoration, background lock, long names, monetary labels, internal table containment and console output. This batch is not a full assistive-technology certification; 200% browser zoom and platform-specific screen-reader behavior remain release QA responsibilities.

## UI-2 coverage and deferred UI-3 work

## UI-2 operational patterns

Batch UI-2 applies the foundation to Students, Leads, Admission Appointments, Cohorts, Products and Enrollments. `frontend/src/styles/admin-patterns.css` contains only cross-page operational patterns; unique drawers, cards and workflow layouts remain in page CSS.

- Data surfaces use a single bordered surface with 14px table text, 12px uppercase column labels, at least 60px row geometry, 14–16px cell padding, tabular financial numerals and a restrained row hover. Narrow screens retain essential columns inside a named, keyboard-focusable horizontal scroll region; Students, Leads and Enrollments keep their purposeful mobile record cards.
- Filter toolbars use 44px controls, visible labels where space permits, responsive two/one-column reflow and an explicit reset action. Existing client/API behavior is preserved; no artificial server pagination was added. Appointments uses the backend's real 25-row pagination.
- Forms use 16px control text, 44px minimum controls, visible labels, inline and summary errors, guarded submission, retained input after failure and consistent primary/secondary ordering. Native `dialog` continues to provide containment and opener focus restoration.
- Loading states reserve data-surface geometry; empty states explain what is absent and the permitted next action; error states use bounded backend messages and safe retry actions.
- Status pills always include readable text. Active/in-progress states use information or pending tones; completed uses success; cancelled/error states use error; historical/rescheduled states use neutral historical styling. Backend enum values remain unchanged.
- Academy is one-time/cohort-based; WOLVS Lab is ₹4,999 monthly, Academy-eligibility-gated and cohort-free; WOLVS Floor is explicitly planned/lead-only with enrollment, billing and subscriptions unavailable. Unknown values render an explicit safe fallback.
- Admission Appointments is now a first-class frontend route backed only by the existing authenticated API. It shows the record's IANA timezone, preserves UTC instants, supports offline/phone/video modes, terminal transitions, append-only rescheduling and server pagination.

The pre-change audit found 24–29px page-title variation, controls with 25–28px rendered boxes, repeated toolbar/table/state rules and no Appointments route. The UI-2 shared treatment standardizes page titles to the UI-1 `clamp(28px, 3vw, 34px)`, body/forms to 16px, supporting/table text to 14–15px, 44px controls and 20–24px principal surface spacing.

## UI-3A catalogue, finance and archive patterns

Batch UI-3A keeps the frontend on the existing authenticated APIs and introduces three information-architecture patterns:

- Consent Templates are catalogued as separate Academy required, Lab required and Historical documents groups. Every document version table uses the same fixed `colgroup` order: Version, Status, Security, Effective, Lifecycle history and Actions. Lifecycle history is disclosed with native keyboard-accessible `details` controls so long actor/date history cannot resize the catalogue columns. The historical Evaluation Terms row remains downloadable and read-only; it exposes no Create Draft or Publish action. Narrow screens retain a named horizontal table region and 44px lifecycle action targets.
- Finance Overview retains all fourteen existing visible projection fields. Current gross collections receive the primary group, billing pipeline is separate from collected money, operational attention uses a restrained review surface, and legacy evaluation collections are isolated as retired context. No totals are recalculated in the frontend and pending billing orders are never described as collections. Compatibility-only response fields remain backend/API concerns and are not promoted into current UI cards.
- Archived Records consolidates Historical Evaluations and Historical Rewards under `/admin/archives?view=evaluations` and `/admin/archives?view=rewards`. The area is explicitly retired and read-only, loads only the selected archive dataset, and keeps existing filters, pagination and authenticated detail links. `/admin/evaluations` and `/admin/rewards` redirect with their query strings preserved; the enrollment legacy-detail URL remains available and read-only.

UI-3A deliberately leaves Operations/Sessions and Attendance for UI-3B. It does not alter finance calculations, consent security/quarantine rules, retention policy, backend APIs, public styling or active Academy/Lab workflows.

UI-3B remains responsible for Operations/Sessions, Attendance, Academy enrollment detail migration and any further legacy compatibility cleanup.

## UI-3C operations, sessions and attendance patterns

Batch UI-3C resolves the admin operations information architecture without changing the backend API surface or business rules. The session and attendance modules now sit under a single operations axis in the admin sidebar and route headers, with the attendance page acting as the review and recording workspace for the current session roster.

- Sidebar and route labels stay in the existing admin pattern: Operations, Sessions and Attendance.
- The route-aware header continues to reflect the current page and preserves browser refresh and direct deep links.
- Session views continue to use backend-supported filters for search, session status, attendance state and date windows, and only display real pagination when the response includes it.
- Attendance work is intentionally limited to backend-supported status enum values and roster-backed recording. No fabricated attendance percentages, capacity figures, reminders or instructor metadata are introduced.
- Empty, loading, retry and read-only states explain the next valid action without implying unsupported automation.
- Mobile layouts keep filters stacked, tables in scrollable containers and dialogs within the viewport. Focus rings and keyboard flow stay visible throughout the session and attendance interactions.

This remains a frontend refinement batch. It does not broaden the scope into backend feature work, product operations or new public-site content.

## UI-3B enrollment workspace pattern

Batch UI-3B refines the Student Enrollment Workspace without changing its authenticated API calls or backend enforcement:

- Student context remains first: the student name is primary, contact details are secondary, and Students remains the clear return path. Each enrollment identifies its product, status, price, cohort context and whether it is an active Academy course, paid Lab membership or historical Floor record.
- Every enrollment begins its operations area with one authoritative readiness band. It consumes the existing readiness projection and prioritizes missing, pending or rejected consent, payment state, activation state and reconciliation warnings. It gives a concise next administrative step without introducing a bypass or generic status mutation.
- Academy and Lab workflows remain separate. Academy presents required consent, purpose-aware full course billing, authoritative term lifecycle and guarded completion/withdrawal. Lab presents Lab-specific consent, eligibility, initial/renewal membership billing, paid-period access, cancellation-at-period-end and expiry/reconciliation state. Academy consent is never silently reused for Lab.
- Dense lifecycle and payment history stays below current blockers and actions. Existing authenticated downloads, verification/rejection, manual settlement, payment-link, renewal, cancellation and reconciliation operations remain wired to their existing APIs. Security-blocked artifacts remain unavailable for verification/download.
- Workspace controls use the admin 16px field baseline and approximately 44px touch targets. At intermediate widths operation columns collapse before becoming cramped; at mobile widths the readiness band, consent actions and workflow controls stack without page-level overflow.
- Historical Floor enrollments remain read-only and explain the planned/lead-only boundary. Evaluation, Reward, payout, retry-fee and early-completion workflows are not reintroduced.

Sessions and Attendance are intentionally deferred to UI-3C; this batch changes workspace information hierarchy and presentation only.

No backend business behavior, API, database migration, public-site design, component library, Tailwind migration, PR, merge or deployment is part of Batch UI-1.
