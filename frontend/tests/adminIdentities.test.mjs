import assert from 'node:assert/strict'
import { after, afterEach, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { createServer } from 'vite'

// G-3B (Issue #142): ADMIN identity lookup, suspend and restore in the
// console. The API wrapper, the rules (what is shown, what is offered, what
// each outcome says) and the page's first render; the browser suite
// (e2e/adminIdentities.spec.js) drives the real API, the confirmations, the
// 409 reload and the unknown outcome.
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

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim()
const rules = () => load('/src/components/admin/adminIdentity.js')
const api = () => load('/src/api/identityAdmin.js')

const ME = Object.freeze({ id: '11111111-1111-4111-8111-111111111111', email: 'admin@example.test', full_name: 'Ada Admin', status: 'active', roles: ['admin'] })
const IDENTITY = Object.freeze({
  id: '22222222-2222-4222-8222-222222222222', email: 'pat@example.test', full_name: 'Pat Person', status: 'active', roles: [],
  email_verified_at: '2026-10-01T09:30:00', created_at: '2026-09-30T08:00:00', updated_at: '2026-10-02T10:15:00',
})

function recordFetch(status, body) {
  const calls = []
  globalThis.fetch = async (url, init = {}) => {
    calls.push({ url, method: init.method ?? 'GET', body: init.body })
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  }
  return calls
}

test('the API wrapper: the address only in a POST body, ids in the path, every action a bodiless POST', async () => {
  const { getIdentity, lookupIdentity, restoreIdentity, suspendIdentity } = await api()
  let calls = recordFetch(200, IDENTITY)
  assert.deepEqual(await lookupIdentity('  Pat@Example.test '), IDENTITY)
  assert.deepEqual(calls, [{ url: '/api/v1/admin/identities/lookup', method: 'POST', body: '{"email":"  Pat@Example.test "}' }])
  assert.doesNotMatch(calls[0].url, /pat|example|\?/i, 'no address in the URL')

  calls = recordFetch(200, IDENTITY)
  await getIdentity(IDENTITY.id)
  await suspendIdentity(IDENTITY.id)
  await restoreIdentity(IDENTITY.id)
  assert.deepEqual(calls, [
    { url: `/api/v1/admin/identities/${IDENTITY.id}`, method: 'GET', body: undefined },
    { url: `/api/v1/admin/identities/${IDENTITY.id}/suspend`, method: 'POST', body: undefined },
    { url: `/api/v1/admin/identities/${IDENTITY.id}/restore`, method: 'POST', body: undefined },
  ])
  calls = recordFetch(200, IDENTITY)
  await getIdentity('../x?y')
  assert.equal(calls[0].url, '/api/v1/admin/identities/..%2Fx%3Fy', 'an id is always one encoded path segment')

  recordFetch(409, { detail: { code: 'identity_invalid_transition', message: 'x' } })
  await assert.rejects(suspendIdentity(IDENTITY.id), { status: 409, code: 'identity_invalid_transition' })
})

test('only the useful fields are shown; anything else an answer carries never is', async () => {
  const { identityFacts } = await rules()
  const leaky = { ...IDENTITY, password_hash: 'HASH', token_digest: 'DIGEST', sessions: [{ id: 's' }], consents: ['tos'] }
  const facts = identityFacts(leaky)
  assert.deepEqual(facts.map(([term]) => term), ['Name', 'Email', 'Status', 'Roles', 'Email verified', 'Created', 'Last updated'])
  assert.doesNotMatch(JSON.stringify(facts), /HASH|DIGEST|tos|"s"/)
  const values = Object.fromEntries(facts)
  assert.equal(values.Status, 'Active')
  assert.equal(values.Roles, 'None')
  assert.equal(values['Email verified'], 'Thu 1 Oct 2026, 09:30 UTC')
  assert.equal(Object.fromEntries(identityFacts({ ...IDENTITY, email_verified_at: null, roles: ['staff', 'mentor'] }))['Email verified'], 'Not verified')
  assert.equal(Object.fromEntries(identityFacts({ ...IDENTITY, roles: ['staff', 'mentor'] })).Roles, 'Staff, Mentor')
})

test('what is offered: suspend for active, restore for suspended; never self or an ADMIN, whatever the status', async () => {
  const { identityActions } = await rules()
  assert.deepEqual(identityActions(IDENTITY, ME), { kind: 'suspend' })
  assert.deepEqual(identityActions({ ...IDENTITY, status: 'suspended' }, ME), { kind: 'restore' })
  for (const roles of [['staff'], ['mentor'], ['staff', 'mentor']]) assert.equal(identityActions({ ...IDENTITY, roles }, ME).kind, 'suspend', 'only ADMIN is protected')
  for (const status of ['active', 'suspended', 'pending_verification', 'deactivated']) {
    const self = identityActions({ ...IDENTITY, id: ME.id, status, roles: [] }, ME)
    assert.equal(self.kind, 'none', `self/${status}`)
    assert.match(self.note, /your own account/)
    const admin = identityActions({ ...IDENTITY, status, roles: ['admin', 'staff'] }, ME)
    assert.equal(admin.kind, 'none', `admin/${status}`)
    assert.match(admin.note, /admin role/)
  }
  assert.match(identityActions({ ...IDENTITY, status: 'pending_verification' }, ME).note, /hasn’t verified/)
  assert.match(identityActions({ ...IDENTITY, status: 'deactivated' }, ME).note, /deactivated/)
})

test('the confirmations state the real consequences', async () => {
  const { CONFIRM } = await rules()
  const suspend = CONFIRM.suspend.consequences.join(' ')
  assert.match(suspend, /signed out everywhere/)
  assert.match(suspend, /password-reset link .* stops working/)
  const restore = CONFIRM.restore.consequences.join(' ')
  assert.match(restore, /Sessions ended by the suspension stay ended/)
  assert.match(restore, /must sign in again/)
})

test('failures by status and code: 409 reloads, a lost answer is unknown and never retried, access loss is the layout’s', async () => {
  const { actionRefusal, identityFailure, LOOKUP_MESSAGES } = await rules()
  const failure = (status, code = '') => identityFailure({ status, code })
  assert.equal(failure(404, 'identity_not_found'), 'not-found')
  assert.equal(failure(409, 'identity_invalid_transition'), 'stale')
  assert.equal(failure(409, 'identity_self_target'), 'self')
  assert.equal(failure(409, 'identity_admin_target'), 'admin')
  assert.equal(failure(422), 'invalid')
  assert.equal(failure(401, 'authentication_required'), 'session-ended')
  assert.equal(failure(403, 'forbidden'), 'forbidden')
  assert.equal(failure(403, 'request_origin_rejected'), 'origin-rejected')
  for (const status of [0, 500, 502, 503]) assert.equal(failure(status), 'unreachable', String(status))
  assert.equal(failure(409, 'something_else'), 'failed')

  for (const kind of ['stale', 'self', 'admin']) {
    for (const action of ['suspend', 'restore']) assert.equal(actionRefusal(kind, action).refresh, true, `${kind}/${action}`)
  }
  for (const action of ['suspend', 'restore']) {
    const lost = actionRefusal('unreachable', action)
    assert.equal(lost.unknown, true)
    assert.equal(lost.refresh, undefined, 'never read or sent again by itself')
    assert.match(lost.message, new RegExp(`outcome is unknown: the identity may or may not have been ${action === 'suspend' ? 'suspended' : 'restored'}`))
  }
  for (const kind of ['origin-rejected', 'not-found', 'failed']) assert.match(actionRefusal(kind, 'suspend').message, /Nothing was changed/)
  for (const action of ['suspend', 'restore']) {
    const gone = actionRefusal('not-found', action)
    assert.equal(gone.gone, true, 'a vanished identity is cleared, never left with its action')
    assert.equal(gone.refresh, undefined)
    assert.equal(gone.unknown, undefined)
    assert.match(gone.message, /can no longer be found\. Nothing was changed\./)
  }
  assert.equal(LOOKUP_MESSAGES['not-found'], 'No identity has exactly this email address.')
})

async function renderConsole(path) {
  const { SessionContext } = await load('/src/session/useSession.js')
  const { default: AdminRoutes } = await load('/src/pages/admin/AdminRoutes.jsx')
  const value = { status: 'authenticated', user: ME, refresh: async () => null, signOut: async () => 'signed-out' }
  return renderToStaticMarkup(createElement(SessionContext.Provider, { value },
    createElement(MemoryRouter, { initialEntries: [path] },
      createElement(Routes, null, createElement(Route, { path: '/admin/*', element: createElement(AdminRoutes) })))))
}

test('/admin/identities: inside the console, an exact-address form and nothing else until a lookup', async () => {
  const html = await renderConsole('/admin/identities')
  assert.match(html, /<a aria-current="page" class="active" href="\/admin\/identities"[^>]*>Identities<\/a>/)
  assert.match(text(html), /Identities Find one identity by its exact email address\. There is no list and no partial search\. Email address Find identity/)
  assert.match(html, /<form class="ws-form ws-admin-form" role="search" aria-label="Find an identity" noValidate="">/)
  assert.match(html, /<input id="identity-email" type="email" maxLength="320" autoComplete="off" spellCheck="false" name="email" value=""\/>/)
  assert.doesNotMatch(html, /method="get"|action=/i, 'the address is never submitted into a URL')
  assert.doesNotMatch(html, /ws-admin-identity|Suspend|Restore/, 'no identity before a lookup')
})
