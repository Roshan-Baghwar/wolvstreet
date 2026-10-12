# C3 frontend foundation

**Status:** Canonical frontend base, September 2026.
**Source:** C3 — WOLVSTREET Experimental, from `task/visual-dna-lab` at `f166d1a` (`frontend/src/prototype/visual-dna/`: `c3.css`, the shared rules in `dnaLab.css`, `primitives.jsx` `Wordmark`, the C3 branches of `DnaSite.jsx`, and `content.js`). C3 Refined (`task/c3-refinement-lab`) was rejected and is not a source.

This note records what was recovered, what was deliberately changed and why, and the rules for building further pages. **The C3 foundation is the canonical frontend architecture and visual system.** It supersedes the retired [v0.1 architecture draft](../archive/frontend/01-public-frontend-architecture-v0.1.md) and every earlier frontend visual system (the legacy site, the five-hue product colours, and the Inter/DM Sans dark direction). Where the [Frontend Design & UX Specification](02-wolvstreet-frontend-design-and-ux-architecture-v1.md) conflicts with this note, this note wins.

## Recovered as-is

- **Palette.** Bone `#eae8e2`, ink `#0c0c0e`, secondary ink `#3d3e42`, rule `#bebbb3`, ultramarine `#1e2bd6` (the canonical WOLVSTREET blue), deep ultramarine `#0e1566`, and on-blue `#f1f0eb`. The ink-plane greys are also recovered. All are in `styles/tokens.css`.
- **Typography.** Archivo alone. Width carries hierarchy:
  - 125: institution (wordmark, mark, environment names)
  - 118: headings
  - 100: voice
  - 72: actions
  - 62: information (condensed uppercase labels)
- **Wordmark.** SVG text at weight 900, size 115, fitted with `textLength`. Its viewBox is cropped to cap height (0.715), so it spans the content margins at every width.
- **Composition.**
  - The opening is the wordmark, then the definition starting at the S, then the button.
  - The organisation overview has five columns under the letter pairs WO·LV·ST·RE·ET. Desk is the ink plane.
  - Environment planes set the name wide beside its line and a facts table.
- **Header.** One quiet tier: mark · Academy Lab Floor Mind · Desk About · [Access]. Access is the C3 button at the header's 44px height: ink, ultramarine on hover and on the Access page. Under 900px the navigation folds behind Menu; opened, it is a second row beneath the mark, Access and Menu, which do not move.
- **Buttons and links.**
  - Buttons are solid ink rectangles that turn ultramarine on hover. On ink they are ultramarine and invert on hover.
  - Text links are condensed caps over a 2px ultramarine rule.
- **Footer.** The ink footer with the mark and the conduct note.
- **Motion.** One-time reveals. Planes slide 4% into place and the wordmark rises through its rule. Content is visible without JavaScript and under reduced motion.
- **Breakpoints.** At 1000px the overview becomes rows. At 900px the menu appears. At 720px the S offset is dropped.

## Deliberately changed (engineering, not identity)

| Change | Why |
|---|---|
| Letter positions are measured once and stored in `components/brand/wordmarkGeometry.js`, not measured at runtime | The lab measured `getExtentOfChar` on `document.fonts.ready`, before the web font had loaded. That set the columns and the S offset from fallback-font metrics, several percent off the real letters. The stored values are measured with the self-hosted font, so columns now start exactly at WO, LV, ST, RE and ET, and the definition starts exactly at the S. There is also no layout shift and no JavaScript dependency. |
| Archivo is self-hosted (`@fontsource-variable/archivo`, latin, `wdth` axis) and its width is set with `font-stretch` | The lab loaded Google Fonts. The rendering was verified identical to the lab's `font-variation-settings`. |
| Information grey is `#65666a` instead of `#7a7b7f` | 4.5:1 contrast for 12px labels on bone. |
| Blue marks the current page, hover and focus in navigation, the environment names and text links. Ultramarine `#1e2bd6` (`--ws-blue`) is the interaction and state colour everywhere it has the contrast. The one exception is `#9aa2ff` (`--ws-blue-on-ink`), used only for the 2px focus ring on ink, where ultramarine is 2.2:1 and `#9aa2ff` is 8.4:1. Everything else on ink stays ultramarine: filled buttons, the rule under a hovered link, and Desk's letter pair on hover. Hover text on ink stays bone. | C3 had anchor links with no current state. Blue is used for state only, never for decoration or products. |
| 44px minimum targets on the mark, nav links, Access, Menu, text links and skip link | Touch accessibility. The visual size of each is unchanged. |
| Overview descriptions reserve three lines; below 1000px the pair column is 5.4rem at a fixed 2.4rem | Names share one baseline, and a pair never collides with its name at tablet width. |
| Menu: `aria-controls`, Escape closes it and returns focus, and it closes on navigation. The site also has a skip link and a focusable `main`. | Keyboard use. |

**Not recovered, by decision:**

- the oversized cropped environment numerals;
- the philosophy blue planes;
- the photograph seen through the wordmark;
- the specimen and lab-note sections.

These are either C3R-adjacent effects the brief excluded or lab scaffolding, not foundation.

## Rules for new pages

- Use the tokens. There are no product colours, shadows, radii or gradients. `tests/foundation.test.mjs` enforces the palette.
- Blue means interaction or state: hover, focus, current, links and buttons. Use `var(--ws-blue)`; never use `var(--ws-blue-on-ink)` outside the focus ring on ink. Put ink surfaces under `.ws-on-ink`, which switches focus automatically.
- Align to the wordmark using `var(--ws-s-offset)` and `var(--ws-pair-columns)`, which are set on `.ws-site`.
- Page content goes in `content/`. Sections use `.ws-section` for the margins.
- Mark an element with `data-reveal` to give it the one-time reveal.
- If the wordmark's font, weight or width changes, re-measure `LETTER_X`: `getExtentOfChar(i).x / 10` for each of the ten glyphs, after `document.fonts.load("900 115px 'Archivo Variable'")`.

## Application host pages (Issue #98)

The application host (`app.wolvstreet.com`) uses the same foundation with its own shell.

- **Two layouts, one build.** Public pages render in `SiteLayout`: the public header, navigation and footer. The authentication and application pages render in `AppLayout`: an operational header with the mark and, once signed in, the identity and Sign out (UX DD-18), with no public navigation or footer. Signed out, the header offers a Sign in link, except on the Access screen. Only `AppLayout` holds the session view; public pages never read authentication state. Application pages are `noindex`.
- **The Access screen** (Issue #106). `AccessLayout` wraps `/auth/sign-in` and `/auth/register`: a threshold statement, the four environments with their descriptions and no rollout or availability state, and a two-link switch (Sign in | Create WOLVSTREET ID, `aria-current="page"`). It is the **one application surface on the ink plane**: `AppLayout` adds `.ws-on-ink` on these routes only, header included, and every other application page stays on bone. No new colour, font, radius or shadow. Its header shows "Back to WOLVSTREET ↗" ("Back ↗" on a phone, with the full accessible name).
- **Links between the hosts** take fixed internal paths only and follow build-time origins; the app never detects its host. Into the application: `appUrl()` or `AppTextLink`, with `VITE_APP_ORIGIN`. Back to the public site: `siteUrl()`, with `VITE_SITE_ORIGIN`. Unset, both stay on the current origin. Which host serves which paths is a hosting rule. The API is always the relative `/api/v1`.
- **Forms.**
  - Fields are ink-ruled rectangles with a visible label and a 52px height.
  - A field in error gets the 2px ultramarine rule and its message in words, linked by `aria-describedby`. On the ink plane the rule is bone: there the lighter blue is the focus ring only (`tokens.css`), and control borders use `--ws-ink-quiet`.
  - After a failed submission, focus moves to the form's message (a 2px ink frame).
  - A wait shows its remaining seconds. Nothing retries by itself.
  - There is no red: errors are never shown by colour alone.
- **Session states.** A neutral "Checking your session" while `/auth/me` is first in flight; a retryable "Not available" when the session can't be checked. An outage never redirects to sign-in.
