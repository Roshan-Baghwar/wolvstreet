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
  assert.equal(text(markup), 'WOLVSTREET Academy Lab Floor Mind Desk About Access → Menu')
  assert.match(markup, /<nav id="ws-navigation" class="ws-nav" aria-label="Primary">/)
  assert.match(markup, /<li class="ws-nav-group-start"><a[^>]*href="\/desk"/, 'Desk starts the organisation group')
  assert.match(markup, /<button type="button" class="ws-menu-button" aria-expanded="false" aria-controls="ws-navigation">Menu<\/button>/)
  assert.doesNotMatch(text(markup), /sign ?up|log ?in|register/i, 'no global Sign Up or Log In')
})

test('the current route is marked in the navigation', () => {
  const markup = header(render('/academy'))
  assert.equal(markup.match(/aria-current="page"/g)?.length, 1)
  assert.match(markup, /aria-current="page"[^>]*href="\/academy"|href="\/academy"[^>]*aria-current="page"/)
  assert.match(header(render('/access')), /class="ws-access active" href="\/access" aria-current="page"|aria-current="page" class="ws-access active"/)
})

test('home opens with the wordmark and continues the definition from the S', () => {
  const html = render('/')
  assert.match(html, /<a class="ws-skip" href="#main">Skip to content<\/a>/)
  assert.match(html, /<svg class="ws-wordmark" viewBox="0 0 1000 82\.225" aria-hidden="true" focusable="false"><text[^>]*textLength="1000" lengthAdjust="spacing">WOLVSTREET<\/text><\/svg>/)
  assert.match(html, /<h1 class="ws-continuation" id="home-title"[^>]*><span class="ws-visually-hidden">WOLVSTREET <\/span>is building a modern organization/)
  assert.match(html, /--ws-s-offset:41\.715%/)
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<a class="ws-button" href="\/academy"[^>]*>Explore WOLVSTREET<\/a>/)
})

test('the environment overview links all five environments under their letter pairs', () => {
  const html = render('/')
  const cells = [...html.matchAll(/<a class="ws-overview-cell( ws-on-ink)?" href="([^"]+)"[^>]*><span class="ws-pair" aria-hidden="true">(\w\w)<\/span><h3>(\w+)<\/h3>/g)]
  assert.deepEqual(cells.map(([, ink, href, pair, name]) => [href, pair, name, Boolean(ink)]), [
    ['/academy', 'WO', 'Academy', false],
    ['/lab', 'LV', 'Lab', false],
    ['/floor', 'ST', 'Floor', false],
    ['/mind', 'RE', 'Mind', false],
    ['/desk', 'ET', 'Desk', true],
  ])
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
