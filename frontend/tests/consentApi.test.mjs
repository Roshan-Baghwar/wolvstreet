import assert from 'node:assert/strict'
import test from 'node:test'

globalThis.localStorage = { getItem: () => 'token', removeItem: () => {} }
globalThis.window = { dispatchEvent: () => {} }
globalThis.Event = class Event {}

const calls = []
globalThis.fetch = async (url, options = {}) => {
  calls.push({ url, options })
  return { ok: true, status: 200, json: async () => ({ ok: true }), blob: async () => new Blob(['pdf']) }
}

const api = await import('../src/api/consents.js')

test('consent API uses versioned multipart upload and has no URL-creation wrapper', async () => {
  assert.equal('createEnrollmentConsent' in api, false)
  await api.uploadConsentDocument('enrollment', 'risk_disclosure', 'template-version', new Blob(['%PDF-']))
  const call = calls.at(-1)
  assert.match(call.url, /enrollments\/enrollment\/consents\/upload$/)
  assert.equal(call.options.body.get('document_type'), 'risk_disclosure')
  assert.equal(call.options.body.get('template_version_id'), 'template-version')
  assert.ok(call.options.body.get('document') instanceof Blob)
})

test('consent API supports templates, review, readiness-compatible listing, and authenticated downloads', async () => {
  await api.getPublishedConsentTemplates(); assert.match(calls.at(-1).url, /consent-templates\?status=published$/)
  await api.verifyConsent('consent'); assert.equal(calls.at(-1).options.method, 'POST')
  await api.rejectConsent('consent', 'Incomplete signature'); assert.equal(JSON.parse(calls.at(-1).options.body).reason, 'Incomplete signature')
  await api.getConsentDocument('consent'); assert.match(calls.at(-1).url, /consents\/consent\/document$/)
})

test('API client preserves actionable consent error status and detail', async () => {
  globalThis.fetch = async () => ({ ok: false, status: 409, json: async () => ({ detail: 'Consent artifact has not been reconciled.' }) })
  await assert.rejects(api.getConsentDocument('legacy'), (error) => error.status === 409 && /reconciled/.test(error.message))
})
