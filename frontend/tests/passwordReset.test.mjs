import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'
import { ApiError } from '../src/api/client.js'
import { describeResetCompletionError, describeResetRequestError, PASSWORD_RESET_COPY } from '../src/session/passwordResetErrors.js'
import { initialReset, resetReducer } from '../src/session/resetLink.js'

// Issue #138 (G-2B): the password-reset error maps, the reset link's token
// owner and the pages, rendered on the server. The browser journeys against
// the real backend (the mailbox's link, the fragment leaving the address
// bar, sessions revoked, no sign-in) are in e2e/passwordReset.spec.js.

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
const inRouter = (element, path = '/') => renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, element))
const source = async path => (await readFile(new URL(`../src/${path}`, import.meta.url), 'utf8')).replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')

const TOKEN = 'WGrE-qI4apPz0Y2m0S0n88D37EJv1uchYDQF0pfvUqc'
const OTHER = 'ooreRbUolDUSIwgruhiiSo8K8hgt6a7LHSdPTPj--g0'

// --- The reset map -------------------------------------------------------------------------

test('reset: a lost answer (no response, any 5xx) is unconfirmed, claims neither outcome and keeps the link', () => {
  for (const status of [0, 500, 502, 503, 504]) {
    const described = describeResetCompletionError(error(status))
    assert.equal(described.message, PASSWORD_RESET_COPY.unconfirmed, String(status))
    assert.equal(described.unconfirmed, true)
    assert.equal(described.unusable, false, 'the token is kept for a deliberate retry')
  }
  assert.doesNotMatch(PASSWORD_RESET_COPY.unconfirmed, /has not been changed|has been (reset|changed)/i)
  assert.match(PASSWORD_RESET_COPY.unconfirmed, /could not confirm/)
})

test('reset: the one refusal of the link drops it, with the same words as a link the page cannot use', () => {
  const described = describeResetCompletionError(error(400, 'password_reset_failed'))
  assert.equal(described.unusable, true)
  assert.equal(described.message, PASSWORD_RESET_COPY.unusable)
  assert.match(PASSWORD_RESET_COPY.unusable, /If you have just set a new password, sign in with it/)
  assert.doesNotMatch(PASSWORD_RESET_COPY.unusable, /\b(account|address|identity) (does not|doesn't) exist|not found|unknown/i)
})

test('reset: a policy refusal shows the server\'s explanation on the field and keeps the link', () => {
  const described = describeResetCompletionError(new ApiError('Use at least 12 characters.', { status: 422, code: 'password_rejected' }))
  assert.deepEqual(described.fields, { newPassword: 'Use at least 12 characters.' })
  assert.equal(described.message, PASSWORD_RESET_COPY.checkFields)
  assert.equal(described.unusable, false)
  const shape = describeResetCompletionError(error(422, '', { fields: { new_password: 'String should have at most 256 characters' } }))
  assert.deepEqual(shape.fields, { newPassword: 'String should have at most 256 characters' })
  assert.equal(shape.unusable, false)
})

test('reset: a 429 waits for a stated Retry-After only and keeps the link', () => {
  const stated = describeResetCompletionError(error(429, 'password_reset_throttled', { retryAfter: 90 }))
  assert.equal(stated.retryAfter, 90)
  assert.equal(stated.message, PASSWORD_RESET_COPY.throttled)
  assert.equal(stated.unusable, false)
  for (const retryAfter of [null, undefined, 0, -5, 1.5, Number.NaN, '90']) {
    const unknown = describeResetCompletionError(error(429, 'password_reset_throttled', { retryAfter }))
    assert.equal(unknown.retryAfter, null, String(retryAfter))
    assert.equal(unknown.message, PASSWORD_RESET_COPY.throttledNoWait)
  }
})

test('reset: anything else is "not available": nothing changed, and nothing said about the link', () => {
  for (const failure of [error(403, 'request_origin_rejected'), error(400), error(400, 'other'), error(404), error(422, '', { fields: { token: 'x' } })]) {
    const described = describeResetCompletionError(failure)
    assert.equal(described.message, PASSWORD_RESET_COPY.unavailable)
    assert.equal(described.unusable, false)
    assert.equal(described.unconfirmed, false)
  }
  for (const key of ['throttled', 'throttledNoWait', 'unavailable']) assert.match(PASSWORD_RESET_COPY[key], /has not been changed|It has not been changed/, key)
})

// --- The request map -----------------------------------------------------------------------

test('request: no branch depends on the address; every answer is about the request', () => {
  assert.equal(describeResetRequestError(error(0)).message, PASSWORD_RESET_COPY.requestUnreachable)
  assert.equal(describeResetRequestError(error(503)).message, PASSWORD_RESET_COPY.requestUnreachable)
  const throttled = describeResetRequestError(error(429, 'password_reset_request_throttled', { retryAfter: 30 }))
  assert.equal(throttled.retryAfter, 30)
  assert.equal(throttled.message, PASSWORD_RESET_COPY.requestThrottled)
  assert.equal(describeResetRequestError(error(429, 'password_reset_request_throttled')).message, PASSWORD_RESET_COPY.requestThrottledNoWait)
  assert.equal(describeResetRequestError(error(429)).retryAfter, null)
  assert.deepEqual(describeResetRequestError(error(422, '', { fields: { email: 'value is not a valid email address' } })).fields, { email: 'value is not a valid email address' })
  for (const failure of [error(403, 'request_origin_rejected'), error(400), error(422)]) {
    assert.equal(describeResetRequestError(failure).message, PASSWORD_RESET_COPY.requestUnavailable)
  }
})

// An affirmative promise that a link or email was or will be issued, sent or
// delivered (as tests/lifecycle.test.mjs). A sentence that explicitly cannot
// confirm it is not a promise.
const PROMISE = /\b(will be|has been|have been|is being|was|were) (sent|issued|delivered|emailed)\b|\bwe (sent|emailed|will send|will issue)\b|\b(check your|in your) (email|inbox)\b|\bon its way\b|\byou will (receive|get)\b|\bwill (arrive|reach you)\b/i
const promises = copy => PROMISE.test(copy.replace(/cannot confirm whether[^.]*\./gi, ''))

test('no copy promises a link, discloses an account, or says to use only the most recent link', () => {
  for (const [key, value] of Object.entries(PASSWORD_RESET_COPY)) {
    assert.equal(promises(value), false, `${key}: ${value}`)
    assert.doesNotMatch(value, /\bif (an|your) account exists\b|\bno account\b|\bnot registered\b/i, key)
  }
  assert.match(PASSWORD_RESET_COPY.accepted, /^Request received\. The answer is the same for every address, so this page cannot confirm whether a reset link was issued or delivered\./)
  // Issue #138 Council review: a newer request alone does not supersede a link.
  assert.doesNotMatch(PASSWORD_RESET_COPY.accepted, /most recent|latest|newest/i)
  assert.match(PASSWORD_RESET_COPY.accepted, /can stop working if a newer reset link is issued/)
})

// --- The token's owner ---------------------------------------------------------------------

test('the reset token comes from the fragment only, and has one owner that drops it on a reset or a refusal', () => {
  const opened = initialReset(`#token=${TOKEN}`)
  assert.deepEqual(opened, { token: TOKEN, reset: false, refused: false, link: 0 })
  for (const hash of ['?token=abc', '', '#', '#token=has space', `#token=${TOKEN}&token=${OTHER}`, `#token=${'a'.repeat(129)}`, '#other=1']) {
    assert.equal(initialReset(hash).token, null, hash)
  }
  const reset = resetReducer(opened, { type: 'reset' })
  assert.deepEqual(reset, { token: null, reset: true, refused: false, link: 0 })
  const refused = resetReducer(opened, { type: 'refused' })
  assert.deepEqual(refused, { token: null, reset: false, refused: true, link: 0 })
  for (const state of [reset, refused]) assert.equal(JSON.stringify(state).includes(TOKEN), false)
  assert.equal(resetReducer(opened, { type: 'unknown' }), opened)
})

test('a link opened on the page already showing replaces its state and starts the form afresh', () => {
  const reset = resetReducer(initialReset(`#token=${TOKEN}`), { type: 'reset' })
  const next = resetReducer(reset, { type: 'opened', hash: `#token=${OTHER}` })
  assert.deepEqual(next, { token: OTHER, reset: false, refused: false, link: 1 })
  assert.deepEqual(resetReducer(resetReducer(next, { type: 'refused' }), { type: 'opened', hash: `#token=${TOKEN}` }), { token: TOKEN, reset: false, refused: false, link: 2 })
  assert.deepEqual(resetReducer(next, { type: 'opened', hash: '#token=has space' }), { token: null, reset: false, refused: false, link: 2 })
})

test('the route owns the token as the verification page does; the form keeps no copy and never signs in', async () => {
  const code = await source('pages/app/ResetPassword.jsx')
  const route = code.slice(code.indexOf('export default function ResetPassword'), code.indexOf('export function ResetPasswordForm'))
  const form = code.slice(code.indexOf('export function ResetPasswordForm'))
  assert.match(route, /useReducer\(resetReducer, hash, initialReset\)/)
  assert.match(route, /if \(location !== handled\.current\) \{\s*handled\.current = location\s*if \(hash\) dispatch\(\{ type: 'opened', hash \}\)/)
  assert.match(route, /if \(hash\) navigate\(\{ pathname, search, hash: '' \}, \{ replace: true \}\)/)
  assert.match(route, /<ResetPasswordForm key=\{state\.link\}/)
  assert.doesNotMatch(form, /useState\([^)]*token|useReducer|setToken/i, 'the form keeps no token state')
  assert.doesNotMatch(code, /verificationToken\(/, 'the fragment is parsed only through initialReset')
  // No sign-in, no session-bound destination, no storage, no logging.
  assert.doesNotMatch(code, /signIn|\/account|navigate\(['"`]|<Navigate|localStorage|sessionStorage|fetch\(|console\./)
  assert.doesNotMatch(code, /returnIntent|intent/i, 'the D-18 intent is neither read nor changed')
})

test('a reset reads the session again once, and the reset stands whatever that read does', async () => {
  const code = await source('pages/app/ResetPassword.jsx')
  assert.match(code, /const onReset = \(\) => \{\s*dispatch\(\{ type: 'reset' \}\)\s*Promise\.resolve\(\)\.then\(refresh\)\.catch\(\(\) => \{\}\)\s*\}/)
})

// --- The reset page, rendered --------------------------------------------------------------

test('reset: a new-password form only with a token; the token is never rendered', async () => {
  const { ResetPasswordForm } = await load('/src/pages/app/ResetPassword.jsx')
  const html = inRouter(createElement(ResetPasswordForm, { token: TOKEN }))
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<p class="ws-info">WOLVSTREET ID<\/p><h1 id="page-title">Choose a new password<\/h1>/)
  const inputs = [...html.matchAll(/<input [^>]*>/g)].map(match => match[0])
  assert.equal(inputs.length, 1, 'one new password, no confirmation field (Council decision 2)')
  assert.match(inputs[0], /type="password"/)
  assert.match(inputs[0], /name="new_password"/)
  assert.match(inputs[0], /autoComplete="new-password"/)
  assert.match(inputs[0], /maxLength="256"/)
  assert.match(inputs[0], /required=""/)
  assert.doesNotMatch(inputs[0], /value=/, 'never pre-filled')
  assert.match(text(html), /New password 12 to 128 characters\./)
  assert.match(text(html), new RegExp(PASSWORD_RESET_COPY.resetLead.replace(/[.;]/g, '\\$&')))
  assert.match(html, /<button type="submit" class="ws-button">Set new password<\/button>/)
  assert.match(html, /href="\/auth\/forgot"/)
  assert.doesNotMatch(html, new RegExp(TOKEN), 'the token is never rendered')
  assert.doesNotMatch(html, /aria-invalid|ws-form-error/, 'no error before an attempt')
})

test('reset: without a usable token, one generic answer and no form; a refusal shows the same', async () => {
  const { ResetPasswordForm } = await load('/src/pages/app/ResetPassword.jsx')
  const missing = inRouter(createElement(ResetPasswordForm, { token: null }))
  const refused = inRouter(createElement(ResetPasswordForm, { token: null, refused: true }))
  assert.equal(missing, refused, 'a link the page cannot use and a link the server refused look the same')
  assert.match(missing, /<h1 id="page-title" tabindex="-1">Reset link not available<\/h1>/)
  assert.match(text(missing), /This password reset link cannot be used\./)
  assert.doesNotMatch(missing, /<form|type="password"/)
  assert.match(missing, /href="\/auth\/forgot"[^>]*><span>Request a new reset link/)
  assert.match(missing, /href="\/auth\/sign-in"/)
})

test('reset: success says the password was reset and every session ended, and offers only sign-in', async () => {
  const { ResetPasswordForm } = await load('/src/pages/app/ResetPassword.jsx')
  const done = inRouter(createElement(ResetPasswordForm, { token: null, reset: true }))
  assert.match(done, /<h1 id="page-title" tabindex="-1">Password reset<\/h1>/)
  assert.match(done, /<p class="ws-auth-line" role="status">Your password has been reset\. Every browser and device where you were signed in has been signed out, including this one\. Sign in with your new password\.<\/p>/)
  assert.match(done, /<a class="ws-button" href="\/auth\/sign-in"[^>]*>Sign in<\/a>/)
  assert.doesNotMatch(done, /<form|type="password"|href="\/account/)
  assert.doesNotMatch(text(done), /you are (now )?signed in|signed you in|welcome/i, 'no auto-login (D-10)')
})

test('reset: the route reads the fragment, never the query string', async () => {
  const { default: ResetPassword } = await load('/src/pages/app/ResetPassword.jsx')
  const { SessionContext } = await load('/src/session/useSession.js')
  const render = path => renderToStaticMarkup(createElement(SessionContext.Provider, { value: { status: 'anonymous', user: null, refresh: async () => null } },
    createElement(MemoryRouter, { initialEntries: [path] }, createElement(ResetPassword))))
  assert.match(render(`/auth/reset#token=${TOKEN}`), /<form class="ws-form"/)
  for (const path of [`/auth/reset?token=${TOKEN}`, '/auth/reset', '/auth/reset#token=has%20space', `/auth/reset#token=${TOKEN}&token=${OTHER}`]) {
    assert.match(render(path), /Reset link not available/, path)
  }
})

// --- The request page, rendered ------------------------------------------------------------

test('forgot: one email field, an empty status region, and nothing about any address', async () => {
  const { ForgotPasswordForm } = await load('/src/pages/app/ForgotPassword.jsx')
  const html = inRouter(createElement(ForgotPasswordForm))
  assert.equal(html.match(/<h1/g).length, 1)
  assert.match(html, /<p class="ws-info">WOLVSTREET ID<\/p><h1 id="page-title">Reset your password<\/h1>/)
  const inputs = [...html.matchAll(/<input [^>]*>/g)].map(match => match[0])
  assert.equal(inputs.length, 1)
  assert.match(inputs[0], /type="email"/)
  assert.match(inputs[0], /name="email"/)
  assert.match(inputs[0], /autoComplete="email"/)
  assert.match(inputs[0], /required=""/)
  assert.match(inputs[0], /value=""/, 'never pre-filled: no address is carried from another page')
  assert.match(html, /<p class="ws-auth-status" role="status" hidden=""><\/p>/, 'the status region exists before it speaks')
  assert.match(html, /<button type="submit" class="ws-button">Request reset link<\/button>/)
  assert.match(html, /href="\/auth\/sign-in"/)
  assert.match(text(html), /it does not sign you in/)
  assert.equal(promises(text(html)), false)
})

test('the reset pages reach no storage, log nothing and leave the intent alone', async () => {
  for (const name of ['ForgotPassword.jsx', 'ResetPassword.jsx']) {
    const code = await source(`pages/app/${name}`)
    assert.doesNotMatch(code, /localStorage|sessionStorage|fetch\(|console\.|returnIntent|pendingRegistration/, name)
  }
})
