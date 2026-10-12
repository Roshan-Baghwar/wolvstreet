import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { appUrl, isCrossOrigin, isSiteCrossOrigin, siteUrl } from '../src/app/appUrl.js'
import { ApiError, apiRequest, parseRetryAfter } from '../src/api/client.js'
import {
  AMBIGUOUS, ANONYMOUS, AUTHENTICATED, initialSession, REFUSED, RESOLVING, REVALIDATE_INTERVAL_MS, sessionFromError, sessionFromUser,
  shouldRevalidate, SIGNED_OUT, signOutOutcome, UNAVAILABLE,
} from '../src/session/sessionModel.js'
import { describeSignInError, SIGN_IN_COPY } from '../src/session/signInErrors.js'

// Issue #98 slice A: the session contract, the sign-in error map and the
// client additions, as pure logic.

const realFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = realFetch })

test('the session view starts resolving; only the expected 401 is anonymous', () => {
  assert.deepEqual(initialSession, { status: RESOLVING, user: null })
  const user = { id: 'u1', email: 'a@example.test', full_name: 'A', status: 'active', roles: [] }
  assert.deepEqual(sessionFromUser(user), { status: AUTHENTICATED, user })
  assert.deepEqual(sessionFromError(new ApiError('x', { status: 401, code: 'authentication_required' })), { status: ANONYMOUS, user: null })
  // A 401 that is not the session check's own answer proves nothing about the session.
  for (const code of ['', 'invalid_credentials', 'something_else']) {
    assert.deepEqual(sessionFromError(new ApiError('x', { status: 401, code })), { status: UNAVAILABLE, user: null }, `401 ${code || '(no code)'}`)
  }
  assert.equal(sessionFromError({ status: 401 }).status, UNAVAILABLE, 'a 401 without any code')
  for (const status of [0, 403, 404, 500, 502, 503]) {
    assert.deepEqual(sessionFromError(new ApiError('x', { status })), { status: UNAVAILABLE, user: null }, `status ${status}`)
  }
  assert.equal(sessionFromError(new TypeError('boom')).status, UNAVAILABLE, 'an unexpected failure is not a statement about the session')
})

test('sign-out is proven only by its 204; a refusal keeps the session; no answer is ambiguous', () => {
  assert.equal(signOutOutcome(null), SIGNED_OUT)
  assert.equal(signOutOutcome(new ApiError('x', { status: 403, code: 'request_origin_rejected' })), REFUSED)
  assert.equal(signOutOutcome(new ApiError('x', { status: 400 })), REFUSED)
  for (const status of [0, 500, 502, 503]) assert.equal(signOutOutcome(new ApiError('x', { status })), AMBIGUOUS, `status ${status}`)
})

test('focus revalidation is bounded: only while anonymous or unavailable, never overlapping, at most once per interval', () => {
  const now = 1_000_000
  assert.equal(shouldRevalidate({ status: ANONYMOUS, inFlight: false, lastAt: null, now }), true)
  assert.equal(shouldRevalidate({ status: UNAVAILABLE, inFlight: false, lastAt: now - REVALIDATE_INTERVAL_MS, now }), true)
  assert.equal(shouldRevalidate({ status: UNAVAILABLE, inFlight: false, lastAt: now - REVALIDATE_INTERVAL_MS + 1, now }), false)
  assert.equal(shouldRevalidate({ status: ANONYMOUS, inFlight: true, lastAt: null, now }), false)
  assert.equal(shouldRevalidate({ status: AUTHENTICATED, inFlight: false, lastAt: null, now }), false)
  assert.equal(shouldRevalidate({ status: RESOLVING, inFlight: false, lastAt: null, now }), false)
})

test('sign-in errors branch on status and code, never on the message', () => {
  const invalid = describeSignInError(new ApiError('anything', { status: 401, code: 'invalid_credentials' }))
  assert.deepEqual(invalid, { message: SIGN_IN_COPY.invalid, fields: {}, retryAfter: null, clearPassword: true })
  const pending = describeSignInError(new ApiError('anything', { status: 403, code: 'email_verification_required' }))
  assert.equal(pending.message, SIGN_IN_COPY.verification)
  assert.equal(pending.clearPassword, true)
  // No production email delivery exists: the copy states the requirement and
  // the next step, never that an email was sent or delivered.
  assert.match(SIGN_IN_COPY.verification, /must be verified before you can sign in/)
  assert.match(SIGN_IN_COPY.verification, /If you have a verification link/)
  assert.doesNotMatch(SIGN_IN_COPY.verification, /\b(sent|send|delivered|inbox|we emailed|check your email)\b/i)
  for (const [key, copy] of Object.entries(SIGN_IN_COPY)) assert.doesNotMatch(copy, /\b(sent|delivered|inbox)\b/i, key)
  // The same 403 status with the origin guard's code is not about the account.
  const origin = describeSignInError(new ApiError('Verify your email', { status: 403, code: 'request_origin_rejected' }))
  assert.equal(origin.message, SIGN_IN_COPY.unavailable)
  assert.equal(origin.clearPassword, false)
  assert.deepEqual(describeSignInError(new ApiError('x', { status: 429, code: 'login_throttled', retryAfter: 42 })), { message: SIGN_IN_COPY.throttled, fields: {}, retryAfter: 42, clearPassword: false })
  assert.deepEqual(describeSignInError(new ApiError('x', { status: 422, fields: { email: 'value is not a valid email address' } })).fields, { email: 'value is not a valid email address' })
  assert.equal(describeSignInError(new ApiError('x', { status: 422 })).message, SIGN_IN_COPY.unavailable)
  for (const status of [0, 500, 503]) assert.equal(describeSignInError(new ApiError('x', { status })).message, SIGN_IN_COPY.unreachable)
  assert.equal(describeSignInError(new ApiError('x', { status: 400 })).message, SIGN_IN_COPY.unavailable)
})

test('Retry-After is delta-seconds or an HTTP date; anything else is ignored', () => {
  assert.equal(parseRetryAfter('42'), 42)
  assert.equal(parseRetryAfter(' 0 '), 0)
  const now = Date.parse('2026-10-09T10:00:00Z')
  assert.equal(parseRetryAfter('Fri, 09 Oct 2026 10:01:30 GMT', now), 90)
  assert.equal(parseRetryAfter('Fri, 09 Oct 2026 09:00:00 GMT', now), 0)
  for (const value of [null, undefined, '', 'soon', '-5', '1.5']) assert.equal(parseRetryAfter(value), null, String(value))
})

test('a 429 exposes retryAfter and a 422 exposes its fields without the request body', async () => {
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: { code: 'login_throttled', message: 'Too many.' } }), { status: 429, headers: { 'Content-Type': 'application/json', 'Retry-After': '30' } })
  await assert.rejects(apiRequest('/auth/login', { method: 'POST', json: {} }), { status: 429, code: 'login_throttled', retryAfter: 30 })
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: [
    { type: 'value_error', loc: ['body', 'email'], msg: 'value is not a valid email address' },
    { type: 'string_too_long', loc: ['body', 'password'], msg: 'String should have at most 1024 characters' },
    { type: 'missing', loc: ['body', 'email'], msg: 'second message for email' },
    { type: 'model_type', loc: ['body'], msg: 'Input should be an object' },
  ] }), { status: 422, headers: { 'Content-Type': 'application/json' } })
  await assert.rejects(apiRequest('/auth/login', { method: 'POST', json: {} }), error => {
    assert.deepEqual(error.fields, { email: 'value is not a valid email address', password: 'String should have at most 1024 characters' })
    assert.equal(error.retryAfter, null)
    return true
  })
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: { code: 'invalid_credentials', message: 'x' } }), { status: 401, headers: { 'Content-Type': 'application/json' } })
  await assert.rejects(apiRequest('/auth/login'), error => error.retryAfter === null && Object.keys(error.fields).length === 0)
})

test('appUrl joins fixed internal paths to the configured application origin', () => {
  assert.equal(appUrl('/auth/sign-in', ''), '/auth/sign-in', 'same-origin by default')
  assert.equal(appUrl('/auth/sign-in'), '/auth/sign-in', 'no VITE_APP_ORIGIN outside a Vite build')
  assert.equal(appUrl('/account', 'https://app.wolvstreet.com'), 'https://app.wolvstreet.com/account')
  assert.equal(appUrl('/account', 'https://app.wolvstreet.com/'), 'https://app.wolvstreet.com/account')
  for (const path of ['auth', '//evil.example', '/\\evil.example', 'https://evil.example', '', null]) {
    assert.throws(() => appUrl(path, ''), /internal path/, String(path))
  }
  assert.equal(isCrossOrigin(''), false)
  assert.equal(isCrossOrigin('https://app.wolvstreet.com'), true, 'outside a browser any configured origin is another origin')
})

test('siteUrl leads back to the public site by the same rules', () => {
  assert.equal(siteUrl('/'), '/', 'no VITE_SITE_ORIGIN outside a Vite build: the current origin')
  assert.equal(siteUrl('/', 'https://wolvstreet.com/'), 'https://wolvstreet.com/')
  for (const path of ['//evil.example', '/\\evil.example', 'https://evil.example', '', null]) {
    assert.throws(() => siteUrl(path, ''), /internal path/, String(path))
  }
  assert.equal(isSiteCrossOrigin(''), false)
  assert.equal(isSiteCrossOrigin('https://wolvstreet.com'), true)
})
