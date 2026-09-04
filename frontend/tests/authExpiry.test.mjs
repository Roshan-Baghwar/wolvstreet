import { test } from 'node:test'
import assert from 'node:assert/strict'
import apiRequest from '../src/api/client.js'

test('401 clears only the matching authenticated session, including profile validation; login and logout do not loop', async () => {
  let token = 'expired', events = 0
  globalThis.localStorage = { getItem: () => token, removeItem: () => { token = null } }
  globalThis.window = { dispatchEvent: () => { events++ } }
  globalThis.fetch = async () => ({ ok: false, status: 401, json: async () => ({ detail: 'Please sign in again.' }) })
  await assert.rejects(apiRequest('/students'), { status: 401 })
  assert.equal(token, null)
  assert.equal(events, 1)
  for (const path of ['/auth/login', '/auth/token']) {
    token = 'existing'
    await assert.rejects(apiRequest(path), { status: 401 })
    assert.equal(token, 'existing')
    assert.equal(events, 1)
  }
  token = null // deliberate logout while an older request completes
  await assert.rejects(apiRequest('/students'), { status: 401 })
  assert.equal(events, 1)
  token = 'old'
  globalThis.fetch = async () => {
    token = 'new-session'
    return { ok: false, status: 401, json: async () => ({}) }
  }
  await assert.rejects(apiRequest('/students'), { status: 401 })
  assert.equal(token, 'new-session')
  assert.equal(events, 1)
  token = 'expired-profile'
  globalThis.fetch = async () => ({ ok: false, status: 401, json: async () => ({}) })
  await assert.rejects(apiRequest('/auth/me'), { status: 401 })
  assert.equal(token, null)
  assert.equal(events, 2)
})
