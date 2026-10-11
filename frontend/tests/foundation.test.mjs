import assert from 'node:assert/strict'
import { readdir, readFile } from 'node:fs/promises'
import { test } from 'node:test'
import { pathToFileURL } from 'node:url'
import { LETTER_X, PAIR_COLUMNS, S_OFFSET } from '../src/components/brand/wordmarkGeometry.js'
import { ACCESS, ENVIRONMENTS, PRIMARY_NAVIGATION } from '../src/content/site.js'

const src = new URL('../src/', import.meta.url)

async function files(dir, ext) {
  const entries = await readdir(dir, { withFileTypes: true, recursive: true })
  return entries.filter(entry => entry.isFile() && entry.name.endsWith(ext)).map(entry => pathToFileURL(`${entry.parentPath}/${entry.name}`))
}

test('the ecosystem is five environments, one of them internal', () => {
  assert.deepEqual(ENVIRONMENTS.map(({ name, verb, pair, path, status }) => [name, verb, pair, path, status]), [
    ['Academy', 'Learn', 'WO', '/academy', 'Open'],
    ['Lab', 'Develop', 'LV', '/lab', 'In development'],
    ['Floor', 'Practice', 'ST', '/floor', 'Planned'],
    ['Mind', 'Sustain', 'RE', '/mind', 'Planned'],
    ['Desk', 'Operate', 'ET', '/desk', 'Internal'],
  ])
  assert.deepEqual(ENVIRONMENTS.filter(item => item.internal).map(item => item.id), ['desk'])
  assert.ok(Object.isFrozen(ENVIRONMENTS) && ENVIRONMENTS.every(Object.isFrozen))
  for (const item of ENVIRONMENTS) assert.equal(Object.keys(item).some(key => /colou?r|accent/i.test(key)), false, `${item.id} has no product colour`)
})

test('navigation groups environments, then the organisation, then a quiet Access', () => {
  assert.deepEqual(PRIMARY_NAVIGATION.map(group => group.links.map(([, label]) => label)), [['Academy', 'Lab', 'Floor', 'Mind'], ['Desk', 'About']])
  assert.deepEqual(PRIMARY_NAVIGATION[0].links.map(([path]) => path), ENVIRONMENTS.slice(0, 4).map(item => item.path))
  assert.deepEqual(ACCESS, { to: '/access', label: 'Access' })
})

test('the grid is derived from the wordmark letters', () => {
  assert.equal(LETTER_X.length, 10)
  assert.ok(LETTER_X.every((x, i) => i === 0 || x > LETTER_X[i - 1]), 'letters advance')
  assert.equal(S_OFFSET, `${LETTER_X[4]}%`)
  const columns = PAIR_COLUMNS.split(' ').map(value => Number.parseFloat(value))
  assert.equal(columns.length, 5)
  assert.ok(Math.abs(columns.reduce((sum, value) => sum + value, 0) - 100) < 0.01)
  // Each column starts where its pair starts: WO · LV · ST · RE · ET.
  let start = 0
  for (const [i, width] of columns.entries()) {
    if (i > 0) assert.ok(Math.abs(start - LETTER_X[i * 2]) < 0.01, `column ${i}`)
    start += width
  }
})

test('colour is bone, ink and one ultramarine; no product accents', async () => {
  const css = (await Promise.all((await files(src, '.css')).map(file => readFile(file, 'utf8')))).join('\n').replace(/\/\*[\s\S]*?\*\//g, '')
  const allowed = new Set(['#eae8e2', '#0c0c0e', '#3d3e42', '#65666a', '#bebbb3', '#1e2bd6', '#0e1566', '#f1f0eb', '#9aa2ff', '#2e2e32', '#b3b2ad', '#9d9c98', '#8d8c88', '#2a2a2d'])
  const used = new Set(css.match(/#[0-9a-f]{3,8}\b/gi).map(hex => hex.toLowerCase()))
  assert.deepEqual([...used].filter(hex => !allowed.has(hex)), [])
  assert.doesNotMatch(css, /rgba?\(|hsla?\(/, 'colours come from the palette')
  assert.doesNotMatch(css, /box-shadow|border-radius|linear-gradient/, 'sharp rectangles, no SaaS cards')
  assert.doesNotMatch(css, /--ws-(academy|lab|floor|mind|desk)/)
})

test('Archivo is self-hosted and width carries hierarchy', async () => {
  const [fonts, tokens, html, pkg] = await Promise.all([
    readFile(new URL('styles/fonts.css', src), 'utf8'),
    readFile(new URL('styles/tokens.css', src), 'utf8'),
    readFile(new URL('../index.html', import.meta.url), 'utf8'),
    readFile(new URL('../package.json', import.meta.url), 'utf8'),
  ])
  assert.match(fonts, /font-stretch: 62% 125%;[\s\S]*@fontsource-variable\/archivo\/files\/archivo-latin-wdth-normal\.woff2/)
  assert.match(fonts, /font-display: swap/)
  for (const [role, width] of [['institution', 125], ['heading', 118], ['voice', 100], ['action', 72], ['information', 62]]) {
    assert.match(tokens, new RegExp(`--ws-width-${role}: ${width}%;`), role)
  }
  assert.doesNotMatch(html, /fonts\.googleapis|fonts\.gstatic/)
  const { dependencies } = JSON.parse(pkg)
  // No animation, chart, image or data-fetching libraries: the homepage is React and CSS.
  // The one exception is the admin console's Temporal polyfill (Issue #106 B-2a), pinned
  // exactly and loaded only in the lazy admin chunk (scripts/check-production-bundle.mjs).
  assert.deepEqual(Object.keys(dependencies).sort(), ['@fontsource-variable/archivo', 'react', 'react-dom', 'react-router-dom', 'temporal-polyfill'])
  assert.equal(dependencies['temporal-polyfill'], '1.0.5', 'pinned exactly')
})

test('under 900px the open menu is a second header row, so the top row never reflows', async () => {
  const header = await readFile(new URL('components/navigation/SiteHeader.css', src), 'utf8')
  const mobile = header.match(/@media \(max-width: 900px\) \{([\s\S]*?)\n\}/)[1]
  assert.match(mobile, /\.ws-header \{ display: grid; grid-template-columns: minmax\(0, 1fr\) auto 3rem; grid-template-rows: 64px;/)
  for (const [item, area] of [['mark', '1 / 1'], ['access', '1 / 2'], ['menu-button', '1 / 3'], ['nav', '2 / 1 / 3 / -1']]) {
    assert.match(mobile, new RegExp(`\\.ws-${item} \\{[^}]*grid-area: ${area};`), item)
  }
  assert.doesNotMatch(header, /flex-wrap|order: 3|flex-basis: 100%/, 'the navigation never joins the top row')
  assert.match(header, /@media \(min-width: 901px\) \{\s*\.ws-nav \.ws-ledger > li \{ padding-block: 0; border-top: 0; \}/, 'in one row the navigation draws no rules')
})

// One separator model: every list of the environments is a ledger, whose rows
// own only their top rule, and Desk's row owns the one strong rule. No page
// may draw its own row-closing rule or its own Desk boundary again.
test('the Mind → Desk boundary has one owner: the ledger group start', async () => {
  const base = await readFile(new URL('styles/base.css', src), 'utf8')
  assert.match(base, /\.ws-ledger > \* \+ \* \{ border-top: 1px solid var\(--ws-rule\); \}/, 'rows own only their top rule')
  assert.match(base, /\.ws-ledger > \.ws-ledger-group-start \{ padding-top: var\(--ws-group-space\); border-top: 2px solid var\(--ws-ink\); \}/, 'the group start owns the strong rule')
  assert.match(base, /\.ws-ledger > :has\(\+ \.ws-ledger-group-start\) \{ padding-bottom: var\(--ws-group-space\); \}/, 'the same space either side')
  const { ledgerRow } = await import(new URL('components/ledger/ledger.js', src))
  assert.deepEqual(ENVIRONMENTS.map(item => ledgerRow(item.id)), [undefined, undefined, undefined, undefined, 'ws-ledger-group-start'])
  assert.equal(ledgerRow('/desk'), 'ws-ledger-group-start')
  for (const file of [...await files(src, '.css'), ...await files(src, '.jsx')]) {
    if (file.href.endsWith('styles/base.css')) continue
    const code = await readFile(file, 'utf8')
    assert.doesNotMatch(code, /ws-ledger-group-start[^{}]*\{[^}]*border/, `${file.pathname} draws its own group boundary`)
    assert.doesNotMatch(code, /-desk\s*\{[^}]*border|=== 'desk' \?/, `${file.pathname} sets Desk apart outside the ledger`)
  }
})

test('motion is one-time and yields to reduced motion', async () => {
  const [motion, hook] = await Promise.all([
    readFile(new URL('styles/motion.css', src), 'utf8'),
    readFile(new URL('hooks/useReveal.js', src), 'utf8'),
  ])
  assert.match(motion, /@media \(prefers-reduced-motion: reduce\)[\s\S]*transition: none !important[\s\S]*\[data-reveal\] \{ opacity: 1 !important; transform: none !important; \}/)
  assert.match(motion, /\.ws-motion \[data-reveal\]:not\(\.is-in\)/, 'hidden only once JavaScript has opted in')
  assert.match(hook, /prefers-reduced-motion: reduce/)
  assert.match(hook, /observer\.unobserve\(entry\.target\)/, 'each element reveals once')
})

test('interaction state is blue, and never depends on hover alone', async () => {
  const [header, overview, actions] = await Promise.all(['components/navigation/SiteHeader.css', 'components/home/EcosystemSection.css', 'components/actions/actions.css']
    .map(path => readFile(new URL(path, src), 'utf8')))
  assert.match(header, /\.ws-nav a:hover, \.ws-nav a\[aria-current='page'\] \{ color: var\(--ws-blue\); \}/)
  assert.match(header, /\.ws-access\[aria-current='page'\] \{ background: var\(--ws-blue\); \}/, 'Access is the C3 button; current is blue')
  assert.match(overview, /\.ws-structure-cell:hover \.ws-structure-name \{ color: var\(--ws-blue\); \}/)
  assert.match(overview, /\.ws-structure-name a:focus-visible::after \{ outline: 2px solid var\(--ws-focus\);/, 'the whole cell shows focus')
  assert.match(actions, /\.ws-button:hover \{ background: var\(--ws-blue\); \}/)
  assert.match(actions, /\.ws-text-link > span \{ border-bottom: 2px solid var\(--ws-blue\);/)
  assert.match(`${header}\n${actions}`, /min-height: 44px/)
  const css = (await Promise.all((await files(src, '.css')).map(file => readFile(file, 'utf8')))).join('\n')
  assert.deepEqual(css.match(/var\(--ws-blue-on-ink\)/g), ['var(--ws-blue-on-ink)'], 'the lighter blue is only the focus ring on ink')
  const base = await readFile(new URL('styles/base.css', src), 'utf8')
  assert.match(base, /:focus-visible \{ outline: 2px solid var\(--ws-focus\); outline-offset: 3px; \}/)
})
