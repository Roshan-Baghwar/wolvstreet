import assert from 'node:assert/strict'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { createServer } from 'vite'
import { ApiError } from '../src/api/client.js'
import {
  describeRegistrationError, describeResendError, describeVerificationError, LIFECYCLE_COPY, verificationToken,
} from '../src/session/lifecycleErrors.js'
import { forgetPendingEmail, pendingRegistrationEmail, rememberPendingEmail } from '../src/session/pendingRegistration.js'

// Issue #98 slice B: the registration, resend and verification error maps,
// the verification-link token, the in-memory pending address, and the pages'
// states rendered on the server. Browser behaviour (fragment removal, focus,
// real delivery through the local catcher) is in e2e/registration.spec.js.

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
const inRouter = (element, path = '/') => renderToStaticMarkup(createElement(MemoryRouter, { initialEntries: [path] }, element))
const err = (status, code = '', extra = {}) => new ApiError('backend text', { status, code, ...extra })
const DELIVERY_CLAIM = /\b(sent|delivered|inbox|we emailed|check your (email|inbox)|on its way)\b/i
const ENUMERATION = /\b(already (exists|registered)|in use|no account|not found|unknown address|is pending)\b/i

test('registration errors map status and code to fields, consent refresh, a wait or a generic state', () => {
  assert.deepEqual(describeRegistrationError(err(422, 'invalid_email')).fields, { email: 'backend text' })
  assert.deepEqual(describeRegistrationError(err(422, 'invalid_full_name')).fields, { fullName: 'backend text' })
  const rejected = describeRegistrationError(err(422, 'password_rejected'))
  assert.deepEqual(rejected.fields, { password: 'backend text' }, "the policy's explanation, never the password")
  assert.equal(rejected.clearPassword, true)
  const consent = describeRegistrationError(err(422, 'consent_version_mismatch'))
  assert.equal(consent.message, LIFECYCLE_COPY.consentChanged)
  assert.equal(consent.refreshTerms, true)
  const list = describeRegistrationError(err(422, '', { fields: { email: 'not valid', full_name: 'too long', password: 'too long' } }))
  assert.deepEqual(list.fields, { email: 'not valid', fullName: 'too long', password: 'too long' })
  assert.equal(describeRegistrationError(err(422, '', { fields: { accepted_privacy_policy_version: 'x' } })).refreshTerms, true)
  const throttled = describeRegistrationError(err(429, 'registration_throttled', { retryAfter: 30 }))
  assert.equal(throttled.retryAfter, 30)
  assert.equal(throttled.message, LIFECYCLE_COPY.registrationThrottled)
  for (const status of [0, 500, 503]) assert.equal(describeRegistrationError(err(status)).message, LIFECYCLE_COPY.unreachable)
  for (const error of [err(503, 'registration_unavailable'), err(403, 'request_origin_rejected'), err(422, 'something_new'), err(400)]) {
    assert.equal(describeRegistrationError(error).message, LIFECYCLE_COPY.unavailable, `${error.status} ${error.code}`)
  }
  for (const error of [err(0), err(429), err(422, 'invalid_email'), err(400)]) assert.equal(describeRegistrationError(error).clearPassword, true)
})

test('resend and verification keep the generic answers generic', () => {
  assert.equal(describeResendError(err(429, 'resend_verification_throttled', { retryAfter: 20 })).retryAfter, 20)
  assert.deepEqual(describeResendError(err(422, '', { fields: { email: 'not valid' } })).fields, { email: 'not valid' })
  assert.equal(describeResendError(err(0)).message, LIFECYCLE_COPY.unreachable)
  assert.equal(describeResendError(err(403, 'request_origin_rejected')).message, LIFECYCLE_COPY.unavailable)
  // Every refusal of the two proofs is the same answer.
  for (const error of [err(400, 'verification_failed'), err(422, '', { fields: { token: 'too long' } }), err(422)]) {
    assert.equal(describeVerificationError(error).message, LIFECYCLE_COPY.verificationFailed)
    assert.equal(describeVerificationError(error).clearPassword, true)
  }
  assert.equal(describeVerificationError(err(400, 'something_else')).message, LIFECYCLE_COPY.unavailable)
  assert.equal(describeVerificationError(err(429, 'email_verification_throttled', { retryAfter: 15 })).retryAfter, 15)
  assert.equal(describeVerificationError(err(502)).message, LIFECYCLE_COPY.unreachable)
  for (const [key, copy] of Object.entries(LIFECYCLE_COPY)) {
    assert.doesNotMatch(copy, DELIVERY_CLAIM, key)
    assert.doesNotMatch(copy, ENUMERATION, key)
  }
})

test('the verification token comes from the fragment only, exactly once, within the backend bound', () => {
  const token = 'WGrE-qI4apPz0Y2m0S0n88D37EJv1uchYDQF0pfvUqc'
  assert.equal(verificationToken(`#token=${token}`), token)
  assert.equal(verificationToken(`#other=1&token=${token}`), token)
  assert.equal(verificationToken(`#token=${'a'.repeat(128)}`), 'a'.repeat(128))
  for (const hash of ['', '#', '#token=', `#token=${'a'.repeat(129)}`, '#token=a&token=b', '#token=has space', '#token=a%2Fb', '#token=<script>', `?token=${token}`, `token=${token}`, null, undefined]) {
    assert.equal(verificationToken(hash), null, String(hash))
  }
})

test('the pending address is kept in memory only', () => {
  forgetPendingEmail()
  assert.equal(pendingRegistrationEmail(), '')
  rememberPendingEmail('  person@example.com ')
  assert.equal(pendingRegistrationEmail(), 'person@example.com')
  rememberPendingEmail(42)
  assert.equal(pendingRegistrationEmail(), '')
  forgetPendingEmail()
})

test('without an intent the form creates a WOLVSTREET ID on its own, and claims no participation (FQ-20 reversed)', async () => {
  const { RegistrationForm } = await load('/src/pages/app/Register.jsx')
  const terms = { status: 'ready', terms: { termsOfService: 'tos-1', privacyPolicy: 'pp-1' }, reload: () => {} }
  const html = inRouter(createElement(RegistrationForm, { intent: null, terms, onRegistered: () => {} }))
  assert.match(html, /<h1 id="page-title">Create your WOLVSTREET ID<\/h1>/)
  assert.doesNotMatch(html, /ws-intent|Cancel/, 'no event context and nothing to cancel')
  assert.match(text(html), /Your WOLVSTREET ID establishes who you are across WOLVSTREET\. It does not register you for anything\./)
  assert.match(html, /<form/)
  assert.match(html, /<button type="submit" class="ws-button">Create WOLVSTREET ID<\/button>/)
  assert.match(html, /href="\/auth\/sign-in"/)
  // The route itself: neutral until the session and the intent are read.
  const { default: App } = await load('/src/app/App.jsx')
  assert.match(inRouter(createElement(App), '/auth/register'), /Checking your session\./)
})

test('the registration form: discovered versions, explicit consent, fail closed while not ready', async () => {
  const { RegistrationForm } = await load('/src/pages/app/Register.jsx')
  const intent = { kind: 'academy.event.register', params: { slug: 'risk-weekend' }, createdAt: 0 }
  const render = terms => inRouter(createElement(RegistrationForm, { intent, terms: { reload: () => {}, ...terms }, onCancel: () => {}, onRegistered: () => {} }))

  const ready = render({ status: 'ready', terms: { termsOfService: 'tos-from-server-7', privacyPolicy: 'pp-from-server-3' } })
  assert.match(ready, /<h1 id="page-title">Create your WOLVSTREET ID<\/h1>/)
  assert.match(text(ready), /After creating it, you verify your email address, then sign in and confirm your event registration\./)
  assert.match(ready, /<aside class="ws-intent" aria-label="What you are doing">[\s\S]*risk-weekend[\s\S]*<span>Cancel<\/span>/)
  assert.match(text(ready), /I accept the WOLVSTREET Terms of Service, version tos-from-server-7 ?\./)
  assert.match(text(ready), /I accept the WOLVSTREET Privacy Policy, version pp-from-server-3 ?\./)
  const boxes = [...ready.matchAll(/<input [^>]*type="checkbox"[^>]*>/g)].map(([tag]) => tag)
  assert.equal(boxes.length, 2)
  for (const box of boxes) {
    assert.match(box, /required=""/)
    assert.doesNotMatch(box, /checked=""/, 'consent is never pre-ticked')
  }
  const field = name => ready.match(new RegExp(`<input [^>]*name="${name}"[^>]*>`))?.[0] ?? ''
  assert.match(field('full_name'), /autoComplete="name"/)
  assert.match(field('email'), /autoComplete="email"/)
  assert.match(field('password'), /autoComplete="new-password"/)
  assert.match(field('password'), /maxLength="256"/)
  assert.doesNotMatch(field('password'), /value=/)
  assert.match(field('password'), /aria-describedby="[^"]*-hint"/, 'the password rule is linked to the field')
  assert.match(ready, /<button type="submit" class="ws-button">Create WOLVSTREET ID<\/button>/)

  const source = await (await import('node:fs/promises')).readFile(new URL('../src/pages/app/Register.jsx', import.meta.url), 'utf8')
  assert.doesNotMatch(source, /terms-e2e|tos-|privacy-\d|version: ?['"]/i, 'no consent version is built in')

  for (const status of ['loading', 'unavailable', 'error']) {
    const html = render({ status, terms: null })
    assert.match(html, /<button type="submit" class="ws-button" disabled="">Create WOLVSTREET ID<\/button>/, status)
    assert.doesNotMatch(html, /type="checkbox"/, status)
    for (const name of ['full_name', 'email', 'password']) {
      assert.match(html.match(new RegExp(`<input [^>]*name="${name}"[^>]*>`))[0], /disabled=""/, `${status} ${name}`)
    }
  }
  assert.match(text(render({ status: 'unavailable', terms: null })), /Registration is not available yet: the Terms of Service and Privacy Policy are not published\./)
  assert.match(render({ status: 'error', terms: null }), /<span>Try again<\/span>/)
})

test('check-email: usable directly, explicit resend, no delivery or account claims', async () => {
  const { CheckEmailForm } = await load('/src/pages/app/CheckEmail.jsx')
  const direct = inRouter(createElement(CheckEmailForm))
  assert.match(direct, /<h1 id="page-title">Verify your email address<\/h1>/)
  assert.match(direct, /<input [^>]*name="email"[^>]*value=""/)
  assert.match(direct, /<button type="submit" class="ws-button">Request a new link<\/button>/)
  assert.match(direct, /<p class="ws-auth-status" role="status" hidden=""><\/p>/, 'the status region exists before it speaks')
  const registered = inRouter(createElement(CheckEmailForm, { registered: true, initialEmail: 'person@example.com' }))
  assert.match(text(registered), /^.*Registration received\. Before you can sign in, your email address must be verified/)
  assert.match(registered, /<input [^>]*name="email"[^>]*value="person@example\.com"/)
  for (const html of [direct, registered]) {
    assert.doesNotMatch(text(html), DELIVERY_CLAIM)
    assert.doesNotMatch(text(html), ENUMERATION)
    assert.doesNotMatch(text(html), /\b(active|activated|account (is )?created)\b/i)
  }
  const source = await (await import('node:fs/promises')).readFile(new URL('../src/pages/app/CheckEmail.jsx', import.meta.url), 'utf8')
  const copy = Object.fromEntries([...source.match(/const CHECK_EMAIL_COPY[\s\S]*?\}\)/)[0].matchAll(/(\w+): '([^']+)'/g)].map(([, key, value]) => [key, value]))
  assert.deepEqual(Object.keys(copy), ['received', 'lead', 'resend', 'accepted', 'intent'])
  for (const [key, value] of Object.entries(copy)) assert.equal(promises(value), false, `${key}: ${value}`)
  // A resend 202 only acknowledges the request (PR #101 review): it says
  // nothing about whether a link was issued, let alone delivered.
  assert.match(copy.accepted, /^Request received\./)
  assert.match(copy.accepted, /cannot confirm whether a verification link was issued or delivered/)
  // X-1, X-6 (Issue #106 Slice D-b): with an event-registration intent in this browser, the event in context and what verifying does not do.
  assert.doesNotMatch(direct, /What you are doing|this event to confirm/, 'no context without an intent')
  const withIntent = inRouter(createElement(CheckEmailForm, { registered: true, eventSlug: 'risk-fundamentals' }))
  assert.match(withIntent, /<aside class="ws-intent" aria-label="What you are doing">/)
  assert.match(text(withIntent), /sign in in this browser and you will be brought back to this event to confirm your registration\. If you verify on another device, sign in there and open the event again\. Verifying alone does not sign you in or register you\./)
})

// An affirmative promise that a link or email was or will be issued, sent or
// delivered. A sentence that explicitly cannot confirm it is not a promise.
const PROMISE = /\b(will be|has been|have been|is being|was|were) (sent|issued|delivered|emailed)\b|\bwe (sent|emailed|will send|will issue)\b|\b(check your|in your) (email|inbox)\b|\bon its way\b|\byou will (receive|get)\b|\bwill (arrive|reach you)\b/i
const promises = copy => PROMISE.test(copy.replace(/cannot confirm whether[^.]*\./gi, ''))

test('the promise check rejects every wording that commits to issuance or delivery', () => {
  for (const claim of [
    'Request received. If a registration for this address is waiting for verification, a new verification link will be issued for it.',
    'A verification link has been sent to your address.',
    'We sent you a new link.', 'Check your inbox.', 'A new link is on its way.', 'You will receive an email shortly.',
    'The email was delivered.', 'It will arrive in a few minutes.',
  ]) assert.equal(promises(claim), true, claim)
  for (const honest of [
    'Request received. The answer is the same for every address, so this page cannot confirm whether a verification link was issued or delivered.',
    'Open the verification link for your address.',
  ]) assert.equal(promises(honest), false, honest)
})

test('the verification token has one owner, and success drops it', async () => {
  const { initialVerification, verificationReducer } = await import('../src/session/verificationLink.js')
  const token = 'WGrE-qI4apPz0Y2m0S0n88D37EJv1uchYDQF0pfvUqc'
  const opened = initialVerification(`#token=${token}`)
  assert.deepEqual(opened, { token, verified: false, link: 0 })
  assert.deepEqual(initialVerification('?token=abc'), { token: null, verified: false, link: 0 }, 'the fragment only')
  const after = verificationReducer(opened, { type: 'verified' })
  assert.deepEqual(after, { token: null, verified: true, link: 0 }, 'success clears the only copy')
  assert.equal(JSON.stringify(after).includes(token), false)
  assert.equal(verificationReducer(opened, { type: 'unknown' }), opened)
})

test('F1: a link opened on a page already showing replaces its state, never dropped or merged', async () => {
  const { initialVerification, verificationReducer } = await import('../src/session/verificationLink.js')
  const first = 'WGrE-qI4apPz0Y2m0S0n88D37EJv1uchYDQF0pfvUqc'
  const second = 'ooreRbUolDUSIwgruhiiSo8K8hgt6a7LHSdPTPj--g0'
  // From "link not available" (a reload, a direct visit) to a valid link.
  const unavailable = initialVerification('')
  assert.deepEqual(verificationReducer(unavailable, { type: 'opened', hash: `#token=${first}` }), { token: first, verified: false, link: 1 })
  // From "verified" to a different link: the success does not carry over.
  const verified = verificationReducer(initialVerification(`#token=${first}`), { type: 'verified' })
  const next = verificationReducer(verified, { type: 'opened', hash: `#token=${second}` })
  assert.deepEqual(next, { token: second, verified: false, link: 1 })
  // The same link again still starts a new link, so the form starts afresh.
  assert.equal(verificationReducer(next, { type: 'opened', hash: `#token=${second}` }).link, 2)
  // A malformed or absent token replaces the old one with none.
  for (const hash of ['#token=has space', '#other=1', '#']) {
    assert.deepEqual(verificationReducer(next, { type: 'opened', hash }), { token: null, verified: false, link: 2 }, hash)
  }

  // The route dispatches it for each new location carrying a fragment, then
  // strips the fragment; the form is keyed on the link.
  const source = (await (await import('node:fs/promises')).readFile(new URL('../src/pages/app/Verify.jsx', import.meta.url), 'utf8'))
    .replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')
  const route = source.slice(source.indexOf('export default function Verify'), source.indexOf('export function VerifyForm'))
  assert.match(route, /if \(location !== handled\.current\) \{\s*handled\.current = location\s*if \(hash\) dispatch\(\{ type: 'opened', hash \}\)/)
  assert.match(route, /<VerifyForm key=\{state\.link\}/)
})

test('the verification form keeps no copy of the token; the route owns it', async () => {
  // The form holds no copy: no token state, only the prop and a success callback.
  const source = (await (await import('node:fs/promises')).readFile(new URL('../src/pages/app/Verify.jsx', import.meta.url), 'utf8'))
    .replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')
  const form = source.slice(source.indexOf('export function VerifyForm'))
  assert.doesNotMatch(form, /useState\([^)]*token|useReducer|setToken/i, 'VerifyForm keeps no token state')
  assert.match(form, /onVerified\(\)/)
  const route = source.slice(source.indexOf('export default function Verify'), source.indexOf('export function VerifyForm'))
  assert.match(route, /useReducer\(verificationReducer, hash, initialVerification\)/)
  assert.match(route, /onVerified=\{\(\) => dispatch\(\{ type: 'verified' \}\)\}/)
  assert.equal((source.match(/verificationToken\(/g) ?? []).length, 0, 'the route parses the fragment only through initialVerification')

  // Rendered: the verified state shows no form and no token.
  const { VerifyForm } = await load('/src/pages/app/Verify.jsx')
  const done = inRouter(createElement(VerifyForm, { token: null, verified: true, onVerified: () => {} }))
  assert.match(done, /<h1 id="page-title" tabindex="-1">Email address verified<\/h1>/i)
  assert.doesNotMatch(done, /<form|type="password"/)
})

test('verify: a password form only with a token, the unavailable state without one, success without a session', async () => {
  const { VerifyForm, default: Verify } = await load('/src/pages/app/Verify.jsx')
  const form = inRouter(createElement(VerifyForm, { token: 'abc' }))
  assert.match(form, /<h1 id="page-title">Verify your email address<\/h1>/)
  const password = form.match(/<input [^>]*name="password"[^>]*>/)[0]
  assert.match(password, /type="password"/)
  assert.match(password, /autoComplete="current-password"/)
  assert.match(password, /required=""/)
  assert.doesNotMatch(password, /value=/)
  assert.doesNotMatch(form, /abc/, 'the token is never rendered')
  assert.match(form, /href="\/auth\/check-email"/)

  const missing = inRouter(createElement(VerifyForm, { token: null }))
  assert.match(missing, /<h1 id="page-title">Verification link not available<\/h1>/)
  assert.doesNotMatch(missing, /<form/)

  // The route reads the fragment, never the query string.
  assert.match(inRouter(createElement(Verify), '/auth/verify#token=abc'), /<form class="ws-form"/)
  assert.match(inRouter(createElement(Verify), '/auth/verify?token=abc'), /Verification link not available/)
  assert.match(inRouter(createElement(Verify), '/auth/verify'), /Verification link not available/)
})

test('the lifecycle pages reach storage only through the intent module and the session through useSession', async () => {
  const { readFile } = await import('node:fs/promises')
  for (const name of ['Register.jsx', 'CheckEmail.jsx', 'Verify.jsx']) {
    const code = (await readFile(new URL(`../src/pages/app/${name}`, import.meta.url), 'utf8')).replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '')
    assert.doesNotMatch(code, /localStorage|sessionStorage|fetch\(|console\./, name)
  }
})
