import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { createServer } from 'vite'

// Issue #130 (dashboard D-1): "Your WOLVSTREET", the thin account layer at
// /account, rendered through Vite's SSR loader like appRoutes.test.mjs. The
// document title and the browser journey are in e2e/access.spec.js.
let server
let load

before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    cacheDir: fileURLToPath(new URL('../node_modules/.vite-test', import.meta.url)),
    logLevel: 'error',
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
  load = path => server.ssrLoadModule(path)
})

after(() => server?.close())

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const person = roles => ({ id: 'u1', email: 'ada@example.test', full_name: 'Ada Example', status: 'active', roles })

async function renderAccount(roles = []) {
  const { SessionContext } = await load('/src/session/useSession.js')
  const { default: Account } = await load('/src/pages/app/Account.jsx')
  const value = { status: 'authenticated', user: person(roles), refresh: async () => null, signOut: async () => 'signed-out' }
  return renderToStaticMarkup(createElement(SessionContext.Provider, { value },
    createElement(MemoryRouter, { initialEntries: ['/account'] },
      createElement(Routes, null, createElement(Route, { path: '/account', element: createElement(Account) })))))
}

test('one h1, "Your WOLVSTREET", under the WOLVSTREET ID eyebrow, then orientation → Explore → Account', async () => {
  const html = await renderAccount()
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<p class="ws-info">WOLVSTREET ID<\/p><h1 id="page-title">Your WOLVSTREET<\/h1>/)
  assert.match(text(html), /One WOLVSTREET ID across Academy, Lab, Floor and Mind\. Taking part is your choice, environment by environment\./)
  const order = ['One WOLVSTREET ID', '<h2 id="explore-title">Explore WOLVSTREET</h2>', '<h2 id="account-title">Account</h2>'].map(part => html.indexOf(part))
  assert.ok(order.every(index => index >= 0), 'every part is present')
  assert.deepEqual([...order].sort((a, b) => a - b), order, 'DOM order is orientation → Explore → Account')
  assert.match(html, /<section class="ws-auth-part" aria-labelledby="explore-title">/)
  assert.match(html, /<section class="ws-auth-part" aria-labelledby="account-title">/)
})

test('Explore: Academy, Lab, Floor and Mind as peers, in order, with no rollout status and no Desk', async () => {
  const html = await renderAccount()
  const explore = html.slice(html.indexOf('explore-title'), html.indexOf('account-title'))
  assert.deepEqual([...explore.matchAll(/<h3>([^<]+)<\/h3>/g)].map(match => match[1]), ['Academy', 'Lab', 'Floor', 'Mind'])
  const { ENVIRONMENTS } = await load('/src/content/site.js')
  for (const item of ENVIRONMENTS.filter(entry => !entry.internal)) {
    assert.match(explore, new RegExp(`<h3>${item.name}</h3><p class="ws-info">${item.verb}</p><p>${item.line}</p>`), item.id)
  }
  // Academy's own line begins "Open education", so a status is matched as a
  // whole element's text, as the public pages render it.
  for (const status of new Set(ENVIRONMENTS.map(item => item.status))) {
    assert.doesNotMatch(html, new RegExp(`>(Status: )?${status}<`), `no rollout status: ${status}`)
  }
  assert.doesNotMatch(text(html), /In development|Planned|Coming soon|Status/, 'no rollout status')
  assert.doesNotMatch(html, /Desk|\/desk/)
  assert.doesNotMatch(text(html), /\b(Join|Apply|Enrol|Enroll|Register)\b/i, 'no participation action')
})

test('exactly one public link per environment, and no Academy-first default', async () => {
  const html = await renderAccount()
  const links = [...html.matchAll(/<a class="ws-text-link" href="([^"]+)"[^>]*><span>([^<]+)/g)].map(match => [match[1], match[2].trim()])
  assert.deepEqual(links, [['/academy', 'Explore Academy'], ['/lab', 'Explore Lab'], ['/floor', 'Explore Floor'], ['/mind', 'Explore Mind'],
    ['/account/password', 'Change password']], 'the four environments, then the account action')
  assert.doesNotMatch(text(html), /Browse Academy events|No environment is open|To take part in the Academy/)
})

test('the environment links leave for the public site when it is on its own host', async () => {
  const { SiteTextLink } = await load('/src/components/actions/Actions.jsx')
  const link = origin => renderToStaticMarkup(createElement(MemoryRouter, null, createElement(SiteTextLink, { to: '/lab', origin }, 'Explore Lab')))
  assert.match(link('https://wolvstreet.com'), /^<a href="https:\/\/wolvstreet\.com\/lab" class="ws-text-link"><span>Explore Lab <span aria-hidden="true">→<\/span><\/span><\/a>$/)
  assert.match(link(''), /^<a class="ws-text-link" href="\/lab"[^>]*>/, 'one origin: a router link')
  assert.throws(() => renderToStaticMarkup(createElement(MemoryRouter, null, createElement(SiteTextLink, { to: '//evil.example', origin: 'https://wolvstreet.com' }, 'x'))), /internal path/)
})

test('Account: name and email, Change password; the admin link only for the admin role', async () => {
  const plain = await renderAccount([])
  const account = text(plain.slice(plain.indexOf('account-title')))
  assert.match(account, /Name Ada Example Email ada@example\.test Change password →$/)
  // Issue #134 (G-1): the one account action. Reset does not exist yet.
  assert.doesNotMatch(account, /forgot|reset|recovery|session|status|active|role/i, 'no unimplemented action or account status')
  assert.match(plain, /<\/dl><div class="ws-auth-aside"><a class="ws-text-link" href="\/account\/password"[^>]*><span>Change password/, 'after the account facts')
  for (const roles of [[], ['staff'], ['mentor']]) assert.doesNotMatch(await renderAccount(roles), /Academy admin|href="\/admin"/, JSON.stringify(roles))
  const admin = await renderAccount(['admin'])
  assert.match(admin, /<span>Change password[^]*?<\/a><a class="ws-text-link" href="\/admin"[^>]*><span>Academy admin/, 'after Change password')
  assert.doesNotMatch(text(admin), /\broles?\b|\badmin\b(?! →)/i, 'the link text only')
})
