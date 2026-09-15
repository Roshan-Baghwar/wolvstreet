import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createLead } from '../src/api/leads.js'

test('public leads preserve product values and general enquiries and surface API errors', async () => {
  globalThis.localStorage = { getItem: () => null }
  const originalFetch = globalThis.fetch
  try {
    for (const interested_in of ['academy', 'lab', 'wolvs_floor', null]) {
      const payload = { full_name: 'Test Learner', email: 'learner@example.com', phone: '+91 9000000000', interested_in, message: null }
      globalThis.fetch = async (url, options) => {
        assert.ok(url.endsWith('/api/v1/leads'))
        assert.equal(options.method, 'POST')
        assert.equal(options.headers.Authorization, undefined)
        assert.deepEqual(JSON.parse(options.body), payload)
        return { ok: true, status: 201, json: async () => ({ id: 'test-lead', ...payload }) }
      }
      assert.equal((await createLead(payload)).interested_in, interested_in)
    }
    globalThis.fetch = async () => ({ ok: false, status: 422, json: async () => ({ detail: [{ msg: 'Enter a valid email address.' }] }) })
    await assert.rejects(createLead({}), { message: 'Enter a valid email address.', status: 422 })
    globalThis.fetch = async () => { throw new TypeError('Network failure') }
    await assert.rejects(createLead({}), /Check your connection/)
  } finally { globalThis.fetch = originalFetch }
})
