import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { ApiError, apiRequest } from '../src/api/client.js'

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

const respond = (status, body) => async (url, init) => {
  respond.last = { url, init }
  return new Response(body === undefined ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

test('requests go to the versioned API and send JSON bodies', async () => {
  globalThis.fetch = respond(200, { ok: true })
  assert.deepEqual(await apiRequest('/leads', { method: 'POST', json: { email: 'a@example.test' } }), { ok: true })
  assert.equal(respond.last.url, 'http://localhost:8000/api/v1/leads')
  assert.equal(respond.last.init.headers['Content-Type'], 'application/json')
  assert.equal(respond.last.init.body, '{"email":"a@example.test"}')
})

test('204 resolves to null', async () => {
  globalThis.fetch = respond(204)
  assert.equal(await apiRequest('/x', { method: 'DELETE' }), null)
})

test('backend errors keep their message and reason code', async () => {
  globalThis.fetch = respond(409, { detail: { message: 'Already registered.', reason_code: 'duplicate' } })
  await assert.rejects(apiRequest('/x'), error => error instanceof ApiError && error.status === 409 && error.message === 'Already registered.' && error.reasonCode === 'duplicate')
  globalThis.fetch = respond(422, { detail: [{ msg: 'Field required' }, {}] })
  await assert.rejects(apiRequest('/x'), { status: 422, message: 'Field required; Invalid input' })
})

test('network failures become a readable error', async () => {
  globalThis.fetch = async () => { throw new TypeError('fetch failed') }
  await assert.rejects(apiRequest('/x'), { status: 0, message: 'Unable to reach WOLVSTREET. Check your connection and try again.' })
})
