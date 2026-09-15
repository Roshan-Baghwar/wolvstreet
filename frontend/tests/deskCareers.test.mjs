import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { careerRoles, careersDisclaimer, careersSafetyNote } from '../src/pages/public/careersContent.js'
import { deskDisclaimer } from '../src/pages/public/deskContent.js'
import { publicLeadContext } from '../src/pages/public/publicLeadContext.js'
import { publicRouteAccent } from '../src/pages/public/publicConfig.js'

async function withFrontend(run) {
  const server = await createServer({ cacheDir: 'node_modules/.vite-desk-careers-tests', server: { middlewareMode: true, ws: false }, appType: 'custom', optimizeDeps: { noDiscovery: true, include: [] } })
  try { await run(server) } finally { await server.close() }
}

test('WOLVS Desk is presented as a planned internal employment operation with clear boundaries', () => withFrontend(async server => {
  const { default: Desk } = await server.ssrLoadModule('/src/pages/public/Desk.jsx')
  const html = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(Desk)))
  for (const content of ['WOLVS Desk', 'Discipline deployed', 'planned internal proprietary trading operation', 'Not a customer investment platform or public fund', 'Not brokerage, portfolio management or account management', 'Approved arrangements only', 'Maximum drawdown', 'Authority to reduce or suspend allocation', 'salary basis', 'variable incentive', 'not guaranteed', 'does not guarantee a Desk interview, job or capital allocation', 'provider expressly permits', deskDisclaimer]) assert.ok(html.includes(content), content)
  assert.match(html, /href="\/careers\?role=desk-trader#apply"/)
  assert.match(html, /href="\/risk-disclosure"/)
}))

test('Careers renders the three planned roles, safety notice, and a role-selecting expression form', () => withFrontend(async server => {
  const { default: Careers } = await server.ssrLoadModule('/src/pages/public/Careers.jsx')
  const html = renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: ['/careers?role=desk-trader#apply'] }, createElement(Careers)))
  assert.deepEqual(careerRoles.map(role => role.title), ['WOLVS Academy Trading Instructor', 'WOLVS Floor Manager', 'WOLVS Desk Trader'])
  for (const role of careerRoles) assert.ok(html.includes(role.title), role.title)
  for (const content of ['At least 2 years of practical trading experience', 'No mandatory degree', 'XAU/USD', 'Lead Trading Instructor', 'Academy Manager', 'does not guarantee an interview', careersSafetyNote, careersDisclaimer]) assert.ok(html.includes(content), content)
  assert.match(html, /id="apply"/)
  assert.match(html, /name="career_role"[^>]*><option value="academy-trading-instructor">/)
  assert.match(html, /<option value="desk-trader" selected="">WOLVS Desk Trader<\/option>/)
  assert.doesNotMatch(html, /type="file"|upload your/i)
}))

test('career submissions preserve the lead API contract and carry role context', () => {
  const lead = publicLeadContext('career', 'Two years trading XAU/USD', 'WOLVS Desk Trader')
  assert.deepEqual(lead, { interested_in: null, message: '[Career: WOLVS Desk Trader]\nTwo years trading XAU/USD' })
  assert.ok(publicLeadContext('career', 'a'.repeat(2940), 'WOLVS Academy Trading Instructor').message.length <= 3000)
})

test('public legal drafts cover Desk, career submissions, provider permission, and credential safety', () => withFrontend(async server => {
  const { legalContent } = await server.ssrLoadModule('/src/pages/public/legalContent.js')
  const text = JSON.stringify(legalContent)
  for (const content of ['WOLVSTREET’s planned internal proprietary trading operation', 'does not accept public trading deposits', 'expressly permitted', 'does not create an employment offer', 'does not accept file uploads', 'OTP', 'recruitment review', 'does not guarantee employment']) assert.ok(text.includes(content), content)
  const layout = await readFile(new URL('../src/pages/public/PublicLayout.jsx', import.meta.url), 'utf8')
  assert.match(layout, /to="\/contact#enquire"/)
}))

test('Desk naming and locally bundled body and wordmark fonts stay scoped', async () => {
  const sourceFiles = await Promise.all([
    'PublicLayout.jsx', 'Home.jsx', 'About.jsx', 'Desk.jsx', 'deskContent.js', 'careersContent.js', 'faqContent.js', 'legalContent.js', 'publicConfig.js',
  ].map(name => readFile(new URL(`../src/pages/public/${name}`, import.meta.url), 'utf8')))
  const publicSource = sourceFiles.join('\n')
  assert.doesNotMatch(publicSource, /\bThe Desk\b|WOLVSTREET Desk Trader/)
  assert.match(publicSource, /WOLVS Desk/)

  const [baseCss, pageCss, motionCss, globalCss, packageJson] = await Promise.all([
    readFile(new URL('../src/pages/public/Public.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicPages.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicMotion.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/index.css', import.meta.url), 'utf8'),
    readFile(new URL('../package.json', import.meta.url), 'utf8'),
  ])
  assert.match(baseCss, /--pub-floor-primary:#22c7d6/)
  assert.match(baseCss, /--pub-floor-accent:#43d5df/)
  assert.doesNotMatch(`${baseCss}\n${motionCss}`, /8fc4cf/i)
  assert.match(baseCss, /--pub-academy-accent:#d7b56d/)
  assert.match(baseCss, /--pub-lab-accent:#bfa3ff/)
  assert.doesNotMatch(baseCss, /--pub-desk-(?:accent|soft|border|glow)/)
  assert.match(globalCss, /font-family: "DM Sans Variable"[\s\S]*?@fontsource-variable\/dm-sans\/files\/dm-sans-latin-wght-normal\.woff2/)
  assert.match(globalCss, /font-family: "Inter Variable"[\s\S]*?@fontsource-variable\/inter\/files\/inter-latin-wght-normal\.woff2/)
  assert.equal(globalCss.match(/font-display: swap/g)?.length, 2)
  assert.doesNotMatch(globalCss, /latin-ext|wght-italic/)
  assert.match(pageCss, /--pub-font-body: 'DM Sans Variable', 'Segoe UI', sans-serif/)
  assert.match(pageCss, /--pub-font-wordmark: 'Inter Variable', Inter, 'Segoe UI', sans-serif/)
  assert.match(pageCss, /--pub-font-display: Inter, 'Segoe UI', sans-serif/)
  assert.match(baseCss, /\.pub-wordmark\{font-family:var\(--pub-font-wordmark/)
  assert.equal(publicSource.match(/<BrandWordmark \/>/g)?.length, 2)
  assert.match(pageCss, /\.pub-site \.pub-nav \{ font-family: var\(--pub-font-body\)/)
  assert.match(pageCss, /\.pub-field :is\(input, select, textarea\)[^{]*\{[^}]*font-size: 1rem/)
  const dependencies = JSON.parse(packageJson).dependencies
  assert.equal(dependencies['@fontsource-variable/dm-sans'], '^5.3.0')
  assert.equal(dependencies['@fontsource-variable/inter'], '^5.3.0')
  assert.equal(dependencies['@fontsource-variable/manrope'], undefined)
  assert.doesNotMatch(`${publicSource}\n${baseCss}\n${pageCss}\n${motionCss}\n${globalCss}\n${packageJson}`, /manrope/i)
})

test('route accents derive only from the pathname and drive semantic active navigation', async () => {
  assert.deepEqual([
    publicRouteAccent('/academy'),
    publicRouteAccent('/lab'),
    publicRouteAccent('/floor'),
    publicRouteAccent('/desk'),
  ], ['academy', 'lab', 'floor', 'desk'])
  for (const pathname of ['/', '/about', '/faq', '/careers', '/contact', '/terms-and-conditions', '/missing']) {
    assert.equal(publicRouteAccent(pathname), 'default', pathname)
  }
  assert.equal(publicRouteAccent(new URL('/lab?source=academy', 'https://wolvstreet.com').pathname), 'lab')
  assert.equal(publicRouteAccent(new URL('/desk#principles', 'https://wolvstreet.com').pathname), 'desk')
  assert.equal(publicRouteAccent(new URL('/careers?role=WOLVS%20Desk%20Trader', 'https://wolvstreet.com').pathname), 'default')

  const [layout, baseCss, motionCss] = await Promise.all([
    readFile(new URL('../src/pages/public/PublicLayout.jsx', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/Public.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicMotion.css', import.meta.url), 'utf8'),
  ])
  assert.match(layout, /data-route-accent=\{publicRouteAccent\(location\.pathname\)\}/)
  assert.match(layout, /<NavLink[^>]*className="pub-nav-link"/)
  assert.match(motionCss, /\.pub-nav \.pub-nav-link:is\(:hover, :focus-visible, \[aria-current='page'\]\) \{ color: var\(--pub-route-highlight\); \}/)
  assert.match(motionCss, /\.pub-nav-link\[aria-current='page'\]::after \{ transform: scaleX\(1\); \}/)
  assert.match(motionCss, /\.pub-nav-link::after[\s\S]*?background: var\(--pub-route-accent\)/)
  assert.match(baseCss, /\.pub-wordmark i\{[^}]*background:var\(--pub-route-accent\)/)
  assert.match(baseCss, /\.pub-nav>a:hover\{color:var\(--pub-route-highlight\)\}/)
  assert.match(motionCss, /\.pub-site \.pub-nav-cta:hover[^{]*\{[^}]*border-color: var\(--pub-route-highlight\)/)
  assert.match(baseCss, /\.pub-site\[data-route-accent='academy'\],\.pub-site\[data-route-accent='desk'\]\{--pub-route-accent:var\(--pub-academy-accent\);--pub-route-highlight:var\(--pub-academy-accent\);--pub-route-soft:var\(--pub-academy-soft\);--pub-route-border:var\(--pub-academy-border\);--pub-route-glow:var\(--pub-academy-glow\)\}/)
  assert.doesNotMatch(baseCss, /data-route-accent='desk'[^}]*pub-desk/)
  assert.doesNotMatch(`${baseCss}\n${motionCss}`, /\.pub-nav-link(?:\s|\{|,)[^{]*\{[^}]*color:\s*var\(--pub-route-accent\)/)
})

test('route palettes and product cards share restrained accent-aware interaction states', async () => {
  const [baseCss, motionCss, academy, lab, floor, desk] = await Promise.all([
    readFile(new URL('../src/pages/public/Public.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicMotion.css', import.meta.url), 'utf8'),
    ...['Academy.jsx', 'Lab.jsx', 'Floor.jsx', 'Desk.jsx'].map(name => readFile(new URL(`../src/pages/public/${name}`, import.meta.url), 'utf8')),
  ])
  for (const token of [
    '--pub-academy-soft:#d7b56d14', '--pub-academy-border:#d7b56d55', '--pub-academy-glow:#d7b56d24',
    '--pub-lab-soft:#bfa3ff14', '--pub-lab-border:#bfa3ff55', '--pub-lab-glow:#bfa3ff24',
    '--pub-floor-primary:#22c7d6', '--pub-floor-accent:#43d5df', '--pub-floor-soft:#22c7d614', '--pub-floor-border:#43d5df55',
  ]) assert.ok(baseCss.includes(token), token)
  assert.match(baseCss, /data-route-accent='academy'\],\.pub-site\[data-route-accent='desk'\][^}]*--pub-route-soft:var\(--pub-academy-soft\)[^}]*--pub-route-border:var\(--pub-academy-border\)[^}]*--pub-route-glow:var\(--pub-academy-glow\)/)
  assert.doesNotMatch(baseCss, /--pub-desk-(?:accent|soft|border|glow)/i)
  for (const variable of ['--pub-route-highlight', '--pub-route-soft', '--pub-route-border', '--pub-route-glow']) assert.ok(baseCss.includes(variable), variable)
  assert.match(motionCss, /\.pub-route-card::before[\s\S]*background: linear-gradient\(135deg, var\(--pub-route-soft\), transparent 72%\)/)
  assert.match(motionCss, /\.pub-route-card > \* \{ position: relative; z-index: 1; \}/)
  assert.match(motionCss, /\.pub-route-card:is\(:hover, :focus-within\)[\s\S]*border-color: var\(--pub-route-border\)[\s\S]*box-shadow:[^;]*var\(--pub-route-glow\)/)
  assert.match(motionCss, /@media \(prefers-reduced-motion: reduce\)[\s\S]*transition: none !important/)
  for (const source of [academy, lab, floor, desk]) assert.match(source, /className="pub-route-card"/)
  assert.doesNotMatch(`${academy}\n${lab}\n${desk}`, /pub-academy-disclaimer pub-route-card/)
})
