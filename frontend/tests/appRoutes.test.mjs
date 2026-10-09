import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { createServer } from 'vite'

// Issue #98 slice A: the application host's routes and session states,
// rendered through Vite's SSR loader like render.test.mjs. Server rendering
// runs no effects, so every route renders as /auth/me is first in flight;
// the other states are rendered with an explicit session view.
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
const user = { id: 'u1', email: 'ada@example.test', full_name: 'Ada Example', status: 'active', roles: [] }

async function renderApp(path) {
  const { default: App } = await load('/src/app/App.jsx')
  return renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, createElement(App)))
}

// A route rendered with a fixed session view; `routes` names the redirect targets.
async function renderWithSession(session, element, path = '/') {
  const { SessionContext } = await load('/src/session/useSession.js')
  const value = { refresh: async () => null, signOut: async () => 'signed-out', ...session }
  return renderToStaticMarkup(createElement(SessionContext.Provider, { value },
    createElement(MemoryRouter, { initialEntries: [path] },
      createElement(Routes, null,
        createElement(Route, { path, element }),
        createElement(Route, { path: '/auth/sign-in', element: createElement('p', null, 'SIGN-IN PAGE') }),
        createElement(Route, { path: '/account', element: createElement('p', null, 'ACCOUNT PAGE') })))))
}

test('application routes render in the application shell, not the public site', async () => {
  for (const path of ['/auth/sign-in', '/account']) {
    const html = await renderApp(path)
    assert.match(html, /<div class="ws-site ws-app">/, path)
    assert.match(html, /<a class="ws-skip" href="#main">Skip to content<\/a>/, path)
    assert.match(html, /<header class="ws-app-header"><a class="ws-mark" href="\/"[^>]*>WOLVSTREET<\/a><\/header>/, `${path}: no identity before /auth/me answers`)
    assert.match(html, /<main id="main" class="ws-main" tabindex="-1">/, path)
    assert.doesNotMatch(html, /ws-footer|aria-label="Primary"/, `${path}: no public navigation or footer`)
    assert.match(html, /<section class="ws-section ws-auth" aria-busy="true" aria-live="polite"><p class="ws-info">Checking your session\.<\/p><\/section>/, `${path}: neutral while resolving`)
    assert.doesNotMatch(html, /<form/, `${path}: nothing interactive before the session is known`)
  }
  assert.match(await renderApp('/'), /<header class="ws-header">/, 'the public site keeps its own shell')
})

test('the protected boundary: neutral, sign-in only when anonymous, retry when unavailable', async () => {
  const { default: RequireSession } = await load('/src/session/RequireSession.jsx')
  const guarded = createElement(RequireSession, null, createElement('p', null, 'PROTECTED'))
  assert.match(await renderWithSession({ status: 'resolving', user: null }, guarded, '/account'), /Checking your session\./)
  // <Navigate> acts in an effect, so on the server a redirect renders nothing;
  // the browser suite (e2e/) follows it.
  assert.equal(await renderWithSession({ status: 'anonymous', user: null }, guarded, '/account'), '', 'anonymous redirects')
  const unavailable = await renderWithSession({ status: 'unavailable', user: null }, guarded, '/account')
  assert.doesNotMatch(unavailable, /SIGN-IN PAGE|PROTECTED/, 'an outage is never a redirect')
  assert.match(unavailable, /<h1 id="session-unavailable-title">Not available<\/h1>/)
  assert.match(unavailable, /<button type="button" class="ws-text-link"><span>Try again<\/span><\/button>/)
  assert.equal(await renderWithSession({ status: 'authenticated', user }, guarded, '/account'), '<p>PROTECTED</p>')
})

test('sign-in: signed-in visitors go to the Layer 1 home; anonymous and unavailable get the form', async () => {
  const { default: SignIn } = await load('/src/pages/app/SignIn.jsx')
  const page = createElement(SignIn)
  assert.equal(await renderWithSession({ status: 'authenticated', user }, page, '/auth/sign-in'), '', 'signed in redirects')
  assert.match(await renderWithSession({ status: 'resolving', user: null }, page, '/auth/sign-in'), /Checking your session\./)
  for (const status of ['anonymous', 'unavailable']) {
    assert.match(await renderWithSession({ status, user: null }, page, '/auth/sign-in'), /<form class="ws-form"/, status)
  }
})

test('the sign-in form: labelled fields, the right autocomplete, no stored password, no signup', async () => {
  const { SignInForm } = await load('/src/pages/app/SignIn.jsx')
  const html = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(SignInForm, { refresh: async () => null })))
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<h1 id="page-title">Sign in<\/h1>/)
  const field = name => {
    const input = html.match(new RegExp(`<input id="([^"]+)"[^>]*name="${name}"[^>]*>`))
    assert.ok(input, name)
    assert.match(html, new RegExp(`<label for="${input[1]}">`), `${name} is labelled`)
    return input[0]
  }
  const email = field('email')
  assert.match(email, /type="email"/)
  assert.match(email, /autoComplete="username"/)
  assert.match(email, /required=""/)
  const password = field('password')
  assert.match(password, /type="password"/)
  assert.match(password, /autoComplete="current-password"/, 'password managers offer the current password')
  assert.match(password, /maxLength="1024"/, 'the backend bound')
  assert.doesNotMatch(password, /value=/, 'the password is never a controlled value')
  assert.match(html, /<button type="submit" class="ws-button">Sign in<\/button>/)
  assert.doesNotMatch(html, /aria-invalid|ws-form-error/, 'no error before an attempt')
  const page = text(html)
  assert.match(page, /Accounts are created when you register for an Academy event\. Event registration is not open yet\./)
  assert.doesNotMatch(page, /sign ?up|create (an |your )?account|register now|forgot/i, 'no standalone signup and no reset, which do not exist')
  assert.doesNotMatch(html, /href="\/auth\/register/)
  assert.match(text(renderToStaticMarkup(createElement(MemoryRouter, null, createElement(SignInForm, { refresh: async () => null, signedOut: true })))), /You have signed out\./)
})

test('the Layer 1 home shows only the identity /auth/me returned, and the operational header signs out', async () => {
  const { default: Account } = await load('/src/pages/app/Account.jsx')
  const { default: AppHeader } = await load('/src/components/navigation/AppHeader.jsx')
  const html = await renderWithSession({ status: 'authenticated', user }, createElement(Account), '/home-test')
  assert.match(html, /<h1 id="page-title">Your account<\/h1>/)
  assert.match(html, /<dt class="ws-info">Name<\/dt><dd>Ada Example<\/dd>/)
  assert.match(html, /<dt class="ws-info">Email<\/dt><dd>ada@example\.test<\/dd>/)
  assert.match(text(html), /No environment is open to you here yet\./)
  assert.doesNotMatch(html, /u1|roles|active/, 'no identifiers or authorization detail on the page')
  const header = await renderWithSession({ status: 'authenticated', user }, createElement(AppHeader), '/header-test')
  assert.match(header, /<p class="ws-info ws-app-identity"><span class="ws-visually-hidden">Signed in as <\/span>Ada Example<\/p><button type="button" class="ws-button ws-app-signout" aria-busy="false">Sign out<\/button>/)
  for (const status of ['anonymous', 'unavailable', 'resolving']) {
    assert.doesNotMatch(await renderWithSession({ status, user: null }, createElement(AppHeader), '/header-test'), /Sign out|Signed in as/, status)
  }
})

// Authentication never touches browser storage (Layer 1 §11.1). The one
// stored value in the frontend is the D-18 return intent, and only its module
// may reach storage (Issue #98 slice C).
test('browser storage is reached only by the return-intent module, and never for authentication', async () => {
  const { readFile, readdir } = await import('node:fs/promises')
  const src = new URL('../src/', import.meta.url)
  const entries = await readdir(src, { withFileTypes: true, recursive: true })
  const files = entries.filter(entry => entry.isFile() && /\.jsx?$/.test(entry.name))
  assert.ok(files.length > 20)
  for (const entry of files) {
    const path = `${entry.parentPath}/${entry.name}`.replaceAll('\\', '/')
    const code = (await readFile(path, 'utf8')).replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')
    assert.doesNotMatch(code, /sessionStorage|indexedDB|document\.cookie/, path)
    if (path.endsWith('/src/intent/returnIntent.js')) assert.match(code, /globalThis\.localStorage/)
    else assert.doesNotMatch(code, /localStorage/, `${path} reaches storage outside the intent module`)
    if (/\/src\/(session|api|intent|pages\/app|layouts|components\/navigation)\//.test(path)) assert.doesNotMatch(code, /console\./, path)
  }
})
