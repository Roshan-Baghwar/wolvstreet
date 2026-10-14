import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'
import { ApiError } from '../src/api/client.js'
import { describePasswordChangeError, PASSWORD_CHANGE_COPY } from '../src/session/passwordChangeErrors.js'

// Issue #134 (G-1): the password-change error map and the page's form,
// rendered on the server. The browser journey against the real backend
// (D-29 session replacement, focus, throttling, 320px) is in
// e2e/password.spec.js.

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
const error = (status, code = '', extra = {}) => new ApiError('server text', { status, code, ...extra })

test('a lost answer (no response, any 5xx) is unconfirmed: it claims neither outcome', () => {
  for (const status of [0, 500, 502, 503, 504]) {
    const described = describePasswordChangeError(error(status))
    assert.equal(described.message, PASSWORD_CHANGE_COPY.unconfirmed, String(status))
    assert.equal(described.unconfirmed, true)
    assert.equal(described.clearCurrent, false, 'the form stays as it was')
    assert.equal(described.sessionEnded, false, 'no session read that could hide the message')
  }
  assert.doesNotMatch(PASSWORD_CHANGE_COPY.unconfirmed, /nothing has changed|has not been changed|has been changed/i)
  assert.match(PASSWORD_CHANGE_COPY.unconfirmed, /could not confirm/)
  assert.match(PASSWORD_CHANGE_COPY.unconfirmed, /try your new password first/)
})

test('a 401 is the session, never the password: it asks the session again', () => {
  const described = describePasswordChangeError(error(401, 'authentication_required'))
  assert.equal(described.sessionEnded, true)
  assert.equal(described.message, PASSWORD_CHANGE_COPY.sessionEnded)
  assert.deepEqual(described.fields, {})
  assert.equal(described.clearCurrent, false)
})

test('a wrong current password clears only that field and names it', () => {
  const described = describePasswordChangeError(error(403, 'current_password_incorrect'))
  assert.equal(described.clearCurrent, true)
  assert.deepEqual(Object.keys(described.fields), ['currentPassword'])
  assert.equal(described.message, PASSWORD_CHANGE_COPY.currentIncorrect)
})

test('a policy refusal shows the server\'s own explanation on the new-password field', () => {
  const described = describePasswordChangeError(new ApiError('Use at least 12 characters.', { status: 422, code: 'password_rejected' }))
  assert.deepEqual(described.fields, { newPassword: 'Use at least 12 characters.' })
  assert.equal(described.clearCurrent, false, 'the current password is kept')
  assert.equal(described.message, PASSWORD_CHANGE_COPY.checkFields)
})

test('request validation maps to the page\'s fields; anything unknown is "not available", never a password statement', () => {
  const described = describePasswordChangeError(error(422, '', { fields: { new_password: 'too long', current_password: 'required', other: 'x' } }))
  assert.deepEqual(described.fields, { newPassword: 'too long', currentPassword: 'required' })
  for (const failure of [error(403, 'request_origin_rejected'), error(422, '', { fields: { other: 'x' } }), error(400), error(404)]) {
    const unknown = describePasswordChangeError(failure)
    assert.equal(unknown.message, PASSWORD_CHANGE_COPY.unavailable)
    assert.equal(unknown.clearCurrent, false)
  }
})

test('a 429 waits for a stated Retry-After only; an absent or unusable one never disables the form', () => {
  const stated = describePasswordChangeError(error(429, 'password_change_throttled', { retryAfter: 120 }))
  assert.equal(stated.retryAfter, 120)
  assert.equal(stated.message, PASSWORD_CHANGE_COPY.throttled)
  for (const retryAfter of [null, undefined, 0, -5, 1.5, Number.NaN, '120']) {
    const unknown = describePasswordChangeError(error(429, 'password_change_throttled', { retryAfter }))
    assert.equal(unknown.retryAfter, null, String(retryAfter))
    assert.equal(unknown.message, PASSWORD_CHANGE_COPY.throttledNoWait)
  }
})

test('every refusal with a status says the password has not been changed; none mentions a reset', () => {
  for (const key of ['currentIncorrect', 'throttled', 'throttledNoWait', 'sessionEnded', 'unavailable']) {
    assert.match(PASSWORD_CHANGE_COPY[key], /has not been changed|It has not been changed/, key)
  }
  for (const copy of Object.values(PASSWORD_CHANGE_COPY)) assert.doesNotMatch(copy, /forgot|reset|recover/i)
})

test('the form: one h1, two labelled password fields with the right autocomplete, nothing pre-filled', async () => {
  const { ChangePasswordForm } = await load('/src/pages/app/ChangePassword.jsx')
  const html = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(ChangePasswordForm, { refresh: async () => null })))
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<p class="ws-info">WOLVSTREET ID<\/p><h1 id="page-title">Change password<\/h1>/)
  const inputs = [...html.matchAll(/<input [^>]*>/g)].map(match => match[0])
  assert.equal(inputs.length, 2)
  assert.match(inputs[0], /type="password"/)
  assert.match(inputs[0], /autoComplete="current-password"|autocomplete="current-password"/)
  assert.match(inputs[1], /type="password"/)
  assert.match(inputs[1], /autoComplete="new-password"|autocomplete="new-password"/)
  for (const input of inputs) assert.doesNotMatch(input, /value=/, 'never pre-filled')
  assert.match(text(html), /Current password/)
  assert.match(text(html), /New password 12 to 128 characters\./)
  assert.match(html, /<button type="submit" class="ws-button">Change password<\/button>/)
  assert.match(html, /href="\/account"[^>]*><span>Back to Your WOLVSTREET/)
  assert.doesNotMatch(text(html), /forgot|reset|recover/i, 'a reset starts from sign-in, not here')
})
