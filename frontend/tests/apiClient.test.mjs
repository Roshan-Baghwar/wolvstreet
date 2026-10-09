import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { ApiError, apiRequest } from '../src/api/client.js'

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

const respond = (status, body) => async (url, init) => {
  respond.last = { url, init }
  return new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

test('requests go to the same-origin versioned API and send JSON bodies', async () => {
  globalThis.fetch = respond(200, { ok: true })
  assert.deepEqual(await apiRequest('/leads', { method: 'POST', json: { email: 'a@example.test' } }), { ok: true })
  assert.equal(respond.last.url, '/api/v1/leads')
  assert.equal(respond.last.init.headers['Content-Type'], 'application/json')
  assert.equal(respond.last.init.body, '{"email":"a@example.test"}')
})

test('204 resolves to null', async () => {
  globalThis.fetch = respond(204)
  assert.equal(await apiRequest('/x', { method: 'DELETE' }), null)
})

test('coded backend errors expose their status, stable code and message', async () => {
  globalThis.fetch = respond(401, { detail: { code: 'invalid_credentials', message: 'Incorrect email or password.' } })
  await assert.rejects(apiRequest('/auth/login', { method: 'POST', json: {} }), error => error instanceof ApiError && error.status === 401 && error.code === 'invalid_credentials' && error.message === 'Incorrect email or password.')
  globalThis.fetch = respond(429, { detail: { code: 'login_throttled', message: 'Too many sign-in attempts. Try again later.' } })
  await assert.rejects(apiRequest('/x'), { status: 429, code: 'login_throttled' })
})

test('errors without a stable code have an empty code', async () => {
  globalThis.fetch = respond(422, { detail: [{ type: 'missing', loc: ['body', 'email'], msg: 'Field required' }, {}] })
  await assert.rejects(apiRequest('/x'), { status: 422, code: '', message: 'Field required; Invalid input' })
  globalThis.fetch = respond(400, { detail: { message: 'Legacy shape.', reason_code: 'ignored' } })
  await assert.rejects(apiRequest('/x'), { status: 400, code: '', message: 'Legacy shape.' })
  globalThis.fetch = async () => new Response('Invalid host header', { status: 400, headers: { 'Content-Type': 'text/plain' } })
  await assert.rejects(apiRequest('/x'), { status: 400, code: '', message: 'Something went wrong.' })
})

test('network failures become a readable error', async () => {
  globalThis.fetch = async () => { throw new TypeError('fetch failed') }
  await assert.rejects(apiRequest('/x'), { status: 0, message: 'Unable to reach WOLVSTREET. Check your connection and try again.' })
})
