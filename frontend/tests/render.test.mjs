import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'

// Renders the real application through Vite's SSR loader, so routing, the
// shell and every page are checked as markup rather than as source text.
let server
let render

before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    cacheDir: fileURLToPath(new URL('../node_modules/.vite-test', import.meta.url)),
    logLevel: 'error',
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  // Dependencies are externalised, so the app shares this process's React and router.
  const { default: App } = await server.ssrLoadModule('/src/app/App.jsx')
  render = path => renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App)))
})

after(() => server?.close())

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const header = html => html.match(/<header class="ws-header">([\s\S]*?)<\/header>/)[1]

test('the header is one tier: WOLVSTREET | Academy Lab Floor Mind | Desk About | Access', () => {
  const markup = header(render('/'))
  assert.equal(text(markup), 'WOLVSTREET Academy Lab Floor Mind Desk About Access Menu')
  assert.match(markup, /<nav id="ws-navigation" class="ws-nav" aria-label="Primary">/)
  assert.match(markup, /<ul class="ws-ledger"><li><a[^>]*href="\/academy"/, 'the navigation is a ledger')
  assert.match(markup, /<li class="ws-ledger-group-start"><a[^>]*href="\/desk"/, 'Desk starts the organisation group')
  assert.match(markup, /<button type="button" class="ws-menu-button" aria-expanded="false" aria-controls="ws-navigation">Menu<\/button>/)
  assert.doesNotMatch(text(markup), /sign ?up|log ?in|register/i, 'no global Sign Up or Log In')
})

test('the current route is marked in the navigation', () => {
  const markup = header(render('/academy'))
  assert.equal(markup.match(/aria-current="page"/g)?.length, 1)
  assert.match(markup, /aria-current="page"[^>]*href="\/academy"|href="\/academy"[^>]*aria-current="page"/)
  assert.match(header(render('/access')), /class="ws-button ws-access active" href="\/access" aria-current="page"|aria-current="page" class="ws-button ws-access active"/)
})

test('home opens with the wordmark, continues the definition from the S, and leads into the page', () => {
  const html = render('/')
  assert.match(html, /<a class="ws-skip" href="#main">Skip to content<\/a>/)
  assert.match(html, /<svg class="ws-wordmark" viewBox="0 0 1000 82\.225" aria-hidden="true" focusable="false"><text[^>]*textLength="1000" lengthAdjust="spacing">WOLVSTREET<\/text><\/svg>/)
  assert.match(html, /<h1 class="ws-continuation" id="home-title"[^>]*><span class="ws-visually-hidden">WOLVSTREET <\/span>is building a modern organization/)
  assert.match(html, /--ws-s-offset:41\.715%/)
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<a class="ws-button" href="#academy-events">See upcoming events<\/a>/)
  assert.match(html, /<a class="ws-text-link" href="#structure"><span>How WOLVSTREET is organised/)
})

test('home follows the homepage model: identity, structure, open door, method, operation', () => {
  const html = render('/')
  const sections = [...html.matchAll(/<section[^>]*aria-labelledby="([^"]+)"/g)].map(([, id]) => id)
  assert.deepEqual(sections, ['home-title', 'structure-title', 'academy-door-title', 'principles-title', 'desk-title'])
  assert.deepEqual([...html.matchAll(/<h2 id="[^"]+">([^<]+)<\/h2>/g)].map(([, title]) => title), [
    'Four public environments. One internal operation.', 'The open door.', 'Build capability, not dependency.', 'How WOLVSTREET operates.',
  ])
  assert.match(html, /<section class="ws-section ws-home-section ws-split ws-desk ws-on-ink"/, 'Desk is the ink plane')
  // Nothing on the page is a claim, a metric or a funnel.
  assert.doesNotMatch(text(html), /sign ?up|log ?in|testimonial|trusted by|world-class|industry-leading|financial freedom|unlock|master the markets|get started|limited|%|₹|\$/i)
  assert.doesNotMatch(text(html), /Intelligence|blockchain|WINR|token|DeFi|Network/i, 'future layers stay off the homepage')
})

test('the structure groups four public environments under their letter pairs and sets Desk apart', () => {
  const html = render('/')
  const group = id => html.split(`<div class="ws-structure-group ws-structure-${id}">`)[1].split('</ol></div>')[0]
  const cells = markup => [...markup.matchAll(/<div class="ws-structure-cell( ws-on-ink)?"><span class="ws-pair" aria-hidden="true">(\w\w)<\/span><h3 class="ws-structure-name"><a href="([^"]+)"[^>]*>(\w+)<\/a><\/h3><p class="ws-structure-verb">(\w+)<\/p><p class="ws-structure-line">[^<]+<\/p><p class="ws-structure-status ws-info"><span class="ws-visually-hidden">Status: <\/span>([^<]+)<\/p>/g)]
    .map(([, ink, pair, href, name, verb, status]) => [pair, href, name, verb, status, Boolean(ink)])
  assert.match(group('participation'), /<p class="ws-structure-label ws-info" id="structure-participation">Participation · Public<\/p><ol class="ws-structure-list" aria-labelledby="structure-participation">/)
  assert.deepEqual(cells(group('participation')), [
    ['WO', '/academy', 'Academy', 'Learn', 'Open', false],
    ['LV', '/lab', 'Lab', 'Develop', 'In development', false],
    ['ST', '/floor', 'Floor', 'Practice', 'Planned', false],
    ['RE', '/mind', 'Mind', 'Sustain', 'Planned', false],
  ])
  assert.match(group('organisation'), /Organisation · Internal/)
  assert.deepEqual(cells(group('organisation')), [['ET', '/desk', 'Desk', 'Operate', 'Internal', true]])
})

test('the Academy listing renders its loading state first and never blocks the page', () => {
  const html = render('/')
  assert.match(html, /<div class="ws-events" aria-live="polite" aria-busy="true"><p class="ws-events-message ws-info">Loading the Academy calendar\.<\/p><\/div>/)
  assert.match(html, /<a class="ws-text-link" href="\/academy"[^>]*><span>Visit the Academy/)
  assert.match(html, /<h2 id="desk-title">/, 'content after the listing is already rendered')
})

test('the footer repeats the structure without inventing pages', () => {
  const footer = render('/').match(/<footer class="ws-footer ws-on-ink">([\s\S]*?)<\/footer>/)[1]
  assert.match(footer, /<nav class="ws-footer-nav" aria-label="Footer">/)
  assert.deepEqual([...footer.matchAll(/<li><a href="([^"]+)"/g)].map(([, href]) => href), ['/academy', '/lab', '/floor', '/mind', '/desk', '/about', '/access'])
  assert.match(footer, /WOLVSTREET does not provide trading signals, investment advice or managed accounts\./)
})

test('every foundation route renders one page heading inside the shell', () => {
  for (const [path, title] of [['/academy', 'Academy'], ['/lab', 'Lab'], ['/floor', 'Floor'], ['/mind', 'Mind'], ['/desk', 'Desk'], ['/about', 'About'], ['/access', 'Access'], ['/no-such-page', 'Not found']]) {
    const html = render(path)
    assert.equal(html.match(/<h1/g)?.length, 1, path)
    assert.match(html, new RegExp(`<h1 id="page-title">${title}</h1>`), path)
    assert.match(html, /<main id="main" class="ws-main" tabindex="-1">/, path)
    assert.match(html, /<footer class="ws-footer ws-on-ink">/, path)
  }
  assert.match(render('/desk'), /<section class="ws-section ws-intro ws-on-ink"/, 'Desk is the ink plane')
  assert.doesNotMatch(render('/academy'), /ws-intro ws-on-ink/)
})

test('only the public environments are numbered; Desk is the organisation', () => {
  const label = path => render(path).match(/<div class="ws-intro-head"><p class="ws-info">([^<]+)<\/p>/)[1]
  assert.deepEqual(['/academy', '/lab', '/floor', '/mind', '/desk'].map(label), ['01 · Learn', '02 · Develop', '03 · Practice', '04 · Sustain', 'Organisation · Operate'])
})

test('environment facts state only what the architecture establishes', () => {
  const page = path => text(render(path))
  assert.match(page('/lab'), /Method Learn · Understand · Practice · Apply · Review · Demonstrate/)
  assert.doesNotMatch(page('/lab'), /Admission|By enquiry/)
  assert.match(page('/floor'), /Environment Professional practice environment/)
  assert.doesNotMatch(page('/floor'), /Physical and virtual/)
  assert.match(page('/mind'), /Scope Human performance, resilience and well-being/)
  assert.doesNotMatch(page('/mind'), /Supports every environment/)
})

test('the Academy listing settles into events, a calm empty state, or an error with a retry', async () => {
  const { EventListing } = await server.ssrLoadModule('/src/components/home/AcademyOpenDoor.jsx')
  const listing = props => renderToStaticMarkup(createElement(MemoryRouter, null, createElement(EventListing, { now: new Date('2026-10-01T00:00:00Z'), ...props })))
  const event = {
    id: 'e1', slug: 'risk-fundamentals', title: 'Risk Management Fundamentals', summary: 'Position sizing and drawdown.', event_type: 'open_session', delivery_mode: 'online',
    timezone: 'Asia/Kolkata', starts_at: '2026-10-10T13:00:00', ends_at: '2026-10-10T14:30:00', registration_open: true, capacity_state: 'waitlist',
  }

  const ready = listing({ status: 'ready', events: [event] })
  assert.match(ready, /aria-busy="false"/)
  assert.match(ready, /<ol class="ws-events-list" aria-labelledby="academy-events-title"><li class="ws-event ws-event-linked">/)
  assert.match(ready, /<h4 class="ws-event-title"><a href="\/academy\/events\/risk-fundamentals"[^>]*>Risk Management Fundamentals<\/a><\/h4>/, 'each event leads to its event page')
  assert.match(ready, /Open session · Online/)
  assert.match(ready, /<time dateTime="2026-10-10T13:00:00.000Z">Sat 10 Oct 2026<\/time>/)
  assert.match(ready, /18:30–20:00 GMT\+5:30/)
  assert.match(ready, /Full — waitlist open/)

  const empty = listing({ status: 'ready', events: [] })
  assert.match(empty, /No upcoming Academy events are published at the moment\./)
  assert.match(empty, /href="\/academy"/)
  assert.doesNotMatch(empty, /<ol/)

  const error = listing({ status: 'error', events: [], retry: () => {} })
  assert.match(error, /The Academy calendar could not be loaded just now\./)
  assert.match(error, /<button type="button" class="ws-text-link"><span>Try again<\/span><\/button>/)
})

test('about builds the organisation page: statement, structure, capability, operation, current state', () => {
  const html = render('/about')
  const sections = [...html.matchAll(/<section[^>]*aria-labelledby="([^"]+)"/g)].map(([, id]) => id)
  assert.deepEqual(sections, ['page-title', 'statement-title', 'about-structure-title', 'capability-title', 'operates-title', 'current-title'])
  assert.equal(html.match(/<h1/g).length, 1)
  assert.deepEqual([...html.matchAll(/<h2 id="[^"]+">([^<]+)<\/h2>/g)].map(([, title]) => title), [
    'Markets, technology and people, developed with discipline.', 'Participation and organisation.', 'Build capability, not dependency.', 'How WOLVSTREET operates.', 'Being built deliberately.',
  ])
  const page = text(html)
  assert.match(page, /WOLVSTREET is building a modern organization around global financial markets, technology and human performance\./)
  assert.deepEqual([...html.matchAll(/<li[^>]*><span class="ws-info" aria-hidden="true">\d\d<\/span><h3>(\w+)<\/h3>/g)].map(([, step]) => step), ['Learn', 'Understand', 'Practice', 'Apply', 'Review', 'Demonstrate'])
  assert.match(page, /Capital is sacred\. Rules come before emotions\./)
  assert.doesNotMatch(page, /sign ?up|log ?in|testimonial|trusted by|world-class|guarantee|financial freedom|unlock|%|₹|\$|\d{2,}\+|Intelligence|AUM|partner/i, 'no promises, statistics or invented capabilities')
  assert.doesNotMatch(html, /<img|<svg class="ws-wordmark"/, 'no hero image or wordmark band')
})

test('about keeps Desk apart from the four public environments and states the current state as the architecture does', () => {
  const html = render('/about')
  const group = id => html.split(`<div class="ws-about-group ws-about-${id}`)[1].split('</ol></div>')[0]
  const names = markup => [...markup.matchAll(/<h3><a href="([^"]+)"[^>]*>(\w+)<\/a><\/h3>/g)].map(([, href, name]) => [href, name])
  assert.deepEqual(names(group('participation')), [['/academy', 'Academy'], ['/lab', 'Lab'], ['/floor', 'Floor'], ['/mind', 'Mind']])
  assert.deepEqual(names(group('organisation')), [['/desk', 'Desk']])
  assert.match(html, /<div class="ws-about-group ws-about-organisation ws-on-ink">/, 'Desk is the ink plane')
  assert.match(text(group('organisation')), /Organisation · Internal .* not a fifth environment/)
  const state = html.match(/<dl class="ws-facts ws-ledger ws-about-state">([\s\S]*?)<\/dl>/)[1]
  assert.match(state, /<div class="ws-ledger-group-start"><dt[^>]*>Desk</, 'Desk starts its group in the status ledger')
  assert.deepEqual([...state.matchAll(/<dt[^>]*>([^<]+)<\/dt><dd>([^<]+)<\/dd>/g)].map(([, name, status]) => [name, status]), [
    ['Academy', 'Publicly active'], ['Lab', 'In development'], ['Floor', 'Planned · concept stage'], ['Mind', 'Planned · concept defined'], ['Desk', 'Planned · internal'],
  ])
  assert.match(text(html), /WOLVSTREET is being built deliberately\. Its public participation layer and its internal capabilities are developing over time/)
})

test('access sets out the boundary: public, participant, environments, internal, principle', () => {
  const html = render('/access')
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<h1 id="page-title">Access<\/h1>/)
  const sections = [...html.matchAll(/<section[^>]*aria-labelledby="([^"]+)"/g)].map(([, id]) => id)
  assert.deepEqual(sections, ['page-title', 'access-public-title', 'access-participant-title', 'access-environments-title', 'access-internal-title', 'access-principle-title'])
  assert.deepEqual([...html.matchAll(/<h2 id="[^"]+">([^<]+)<\/h2>/g)].map(([, title]) => title), [
    'The public site is open.', 'Participation is authenticated.', 'Each environment decides its own access.', 'Desk is internal.', 'One identity. Each environment, its own rules.',
  ])
  const page = text(html)
  assert.match(page, /Access to WOLVSTREET is contextual to the environment you are participating in\./)
  assert.match(page, /No account is needed to read about WOLVSTREET or to browse the Academy\./)
  assert.match(page, /Identity is not participation\./)
  assert.match(page, /One WOLVSTREET ID spans the ecosystem\./)
  assert.match(page, /Each environment owns its participation rules: who can take part, how, and what taking part gives access to\. Your ID never grants participation by itself\./)
})

// Roshan, Issue #106: the Access page introduces WOLVSTREET and never narrates
// rollout. Scoped to /access; event pages keep their own registration state.
test('access narrates no rollout or availability state in any section', () => {
  const html = render('/access')
  for (const id of ['access-participant-title', 'access-environments-title', 'access-principle-title']) {
    const section = text(html.match(new RegExp(`<section[^>]*aria-labelledby="${id}"[\\s\\S]*?</section>`))[0])
    assert.doesNotMatch(section, /Not yet|when (they are )?ready|in stages|Planned|In development|Coming soon|operational today|first environment|Status:|before they are ready|From the event page/i, id)
  }
  assert.doesNotMatch(text(html), /ws-access-step-state|Status: /, 'no step carries a status')
})

test('access explains the participation journey neutrally and sends registration to the event page', () => {
  const html = render('/access')
  const path = html.match(/<ol class="ws-access-path" aria-label="Academy participation">([\s\S]*?)<\/ol>/)[1]
  assert.deepEqual([...path.matchAll(/<h3>([^<]+)<\/h3><p>([^<]+)<\/p>/g)].map(([, step, line]) => [step, line]), [
    ['Discover', 'Read about the Academy and its programme of open sessions, workshops and bootcamps.'],
    ['Choose an event', 'Browse published events and read the detail of each one.'],
    ['Register', 'Register for an event, or for its waitlist when it is full, using your WOLVSTREET ID. Each event page says whether it is taking registrations.'],
    ['Take part', 'Attend the event as a registered participant. What you can see follows from your registration.'],
  ])
  assert.equal([...path.matchAll(/<li/g)].length, 4, 'four steps, each a name and a line, with no status')
  const page = text(html)
  assert.match(page, /You can create a WOLVSTREET ID at any time, or while registering for an event\. Creating an ID registers you for nothing/)
  assert.doesNotMatch(page, /registration (is )?not (yet )?open|cannot be completed here/i, 'the page makes no claim about whether event registration is open')
  assert.match(html, /<a class="ws-text-link" href="\/auth\/sign-in"[^>]*><span>Sign in/, 'an existing identity can sign in')
  assert.match(html, /<a class="ws-text-link" href="\/auth\/register"[^>]*><span>Create WOLVSTREET ID/, 'an ID can be created without an event')
  assert.match(page, /one WOLVSTREET ID/, 'identity is distinct from participation')
  assert.doesNotMatch(page, /Academy is open today|can be explored today/, 'no rollout state for the environments')
})

test('access introduces each environment without its rollout state, and keeps Desk internal', () => {
  const html = render('/access')
  const ledger = html.match(/<ul class="ws-access-envs ws-ledger"[^>]*>([\s\S]*?)<\/ul>/)[1]
  assert.deepEqual([...ledger.matchAll(/<li[^>]*><h3><a href="([^"]+)"[^>]*>(\w+)<\/a><\/h3><p class="ws-access-env-model">([^<]+)<\/p><p class="ws-access-env-entry ws-info">([^<]+)<\/p><\/li>/g)].map(([, href, name, model, entry]) => [href, name, model, entry]), [
    ['/academy', 'Academy', 'Open education in how markets, risk and decisions actually work.', 'Learn'],
    ['/lab', 'Lab', 'Structured, measured development of professional capability.', 'Develop'],
    ['/floor', 'Floor', 'A professional environment for serious, sustained practice.', 'Practice'],
    ['/mind', 'Mind', 'Human performance and well-being, across every stage.', 'Sustain'],
    ['/desk', 'Desk', 'Internal · restricted.', 'No public access'],
  ])
  const overview = text(html.match(/<section[^>]*aria-labelledby="access-environments-title"[\s\S]*?<\/section>/)[0])
  assert.doesNotMatch(overview.replace('Open education', ''), /\bOpen\b|explorable|In development|Planned|Coming soon|Unavailable|Not yet|Status/, 'no rollout or availability state')
  assert.match(overview, /One WOLVSTREET ID works across all four environments; each decides for itself who takes part and how\./)
  assert.match(ledger, /<li class="ws-ledger-group-start"><h3><a href="\/desk"/, 'Desk starts its group in the ledger')
  assert.match(html, /<section class="ws-section ws-home-section ws-split ws-on-ink" aria-labelledby="access-internal-title">/, 'Desk is the ink plane')
  assert.match(text(html), /It is not a product and not a place to take part: it has no participants, no clients and no public sign-in\./)
})

test('access shows no authentication interface, funnel, claim or future layer', () => {
  const html = render('/access')
  const main = html.match(/<main[\s\S]*?<\/main>/)[0]
  assert.doesNotMatch(main, /<form|<input|<button|<textarea|<select|type="password"|autocomplete=/i, 'no form or credential field')
  assert.deepEqual([...main.matchAll(/href="(\/[^"]*)"/g)].map(([, href]) => href).filter(href => /login|signup|sign-in|register|portal|account|dashboard|auth/i.test(href)), ['/auth/sign-in', '/auth/register'], 'sign-in and ID creation are the only auth destinations')
  const page = text(main)
  assert.doesNotMatch(page, /sign ?up|log ?in|create (an |your )?account|join|get started|unlock|exclusive|world-class|password|verify|verification|forgot/i, 'no signup or login funnel')
  assert.doesNotMatch(page, /guarantee|financial freedom|income|returns|profit|testimonial|trusted by|%|₹|\$|\d{2,}\+/i, 'no marketing or outcome claims')
  assert.doesNotMatch(page, /Intelligence|Network|WINR|blockchain|token|DeFi|Layer [34]/i, 'future layers stay off Access')
  assert.doesNotMatch(main, /<img|<svg class="ws-wordmark"/, 'no hero image or wordmark band')
})
