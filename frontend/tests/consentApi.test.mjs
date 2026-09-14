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
  await api.listConsentTemplates({ documentType: 'risk_disclosure', status: 'draft', limit: 25, offset: 50 })
  assert.match(calls.at(-1).url, /consent-templates\?limit=25&offset=50&document_type=risk_disclosure&status=draft$/)
  await api.createConsentTemplate({ documentType: 'risk_disclosure', title: 'Risk', version: '2026.1', effectiveDate: '2026-09-14', document: new Blob(['%PDF-'], { type: 'application/pdf' }) })
  assert.equal(calls.at(-1).options.method, 'POST')
  assert.equal(calls.at(-1).options.body.get('document_type'), 'risk_disclosure')
  assert.equal(calls.at(-1).options.body.get('effective_date'), '2026-09-14T00:00:00')
  await api.publishConsentTemplate('template', 'current'); assert.match(calls.at(-1).url, /consent-templates\/template\/publish\?expected_published_id=current$/)
  await api.retireConsentTemplate('template'); assert.match(calls.at(-1).url, /consent-templates\/template\/retire$/)
  await api.verifyConsent('consent'); assert.equal(calls.at(-1).options.method, 'POST')
  await api.rejectConsent('consent', 'Incomplete signature'); assert.equal(JSON.parse(calls.at(-1).options.body).reason, 'Incomplete signature')
  await api.getConsentDocument('consent'); assert.match(calls.at(-1).url, /consents\/consent\/document$/)
})

test('API client preserves actionable consent error status and detail', async () => {
  globalThis.fetch = async () => ({ ok: false, status: 409, json: async () => ({ detail: { message: 'Template lifecycle conflict.', reason_code: 'template_not_draft' } }) })
  await assert.rejects(api.publishConsentTemplate('legacy'), (error) => error.status === 409 && error.reasonCode === 'template_not_draft' && /conflict/.test(error.message))
})
