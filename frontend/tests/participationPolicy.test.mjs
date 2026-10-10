import assert from 'node:assert/strict'
import { mkdtemp, mkdir, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { after, before, test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'
import { DRAFT_POLICY_VERSION, participationPolicyContent, PARTICIPATION_POLICY_VERSIONS } from '../src/content/academyParticipationPolicy.js'
import { policyAvailability, validPolicy } from '../src/hooks/useParticipationPolicy.js'
import { DRAFT_MARKERS, findDraftWording } from '../scripts/check-production-bundle.mjs'

// Academy participation-policy wording and discovery (OQ-4, Academy spec
// §9.9.3–§9.9.4; Issue #106 Slice D-a, criteria P-1 to P-6).

let server
before(async () => {
  server = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    cacheDir: fileURLToPath(new URL('../node_modules/.vite-test-policy', import.meta.url)),
    logLevel: 'error',
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    optimizeDeps: { noDiscovery: true, include: [] },
  })
})
after(() => server?.close())

const KNOWN = Object.freeze({ '2026-11-01': { draft: false, title: 'T', paragraphs: ['P'], checkboxLabel: 'L' } })

test('wording is found by exact version only: no prefix match, no fallback', () => {
  assert.equal(participationPolicyContent('2026-11-01', KNOWN), KNOWN['2026-11-01'])
  for (const version of ['2026-11-01 ', ' 2026-11-01', '2026-11', '2026-11-01x', 'draft-other', DRAFT_POLICY_VERSION, '', null, undefined, 42,
    'constructor', '__proto__', 'toString', 'hasOwnProperty']) {
    assert.equal(participationPolicyContent(version, KNOWN), null, `${JSON.stringify(version)} is unknown`)
  }
})

test('the one draft identifier exists only in a development build, and no published version exists yet', async () => {
  assert.equal(DRAFT_POLICY_VERSION, 'draft-academy-participation')
  // Outside Vite (as in a production build, where import.meta.env.DEV is false) there is no draft.
  assert.deepEqual(Object.keys(PARTICIPATION_POLICY_VERSIONS), [])
  assert.equal(participationPolicyContent(DRAFT_POLICY_VERSION), null)

  // Vite's development server: exactly the draft, and nothing else.
  const dev = await server.ssrLoadModule('/src/content/academyParticipationPolicy.js')
  assert.deepEqual(Object.keys(dev.PARTICIPATION_POLICY_VERSIONS), [DRAFT_POLICY_VERSION])
  const draft = dev.participationPolicyContent(DRAFT_POLICY_VERSION)
  assert.equal(draft.draft, true)
  assert.match(draft.notice, /^Unreviewed development draft — not approved policy\./)
  assert.equal(draft.title, 'Before you register')
  assert.equal(draft.paragraphs.length, 7, 'the §9.9.9 sentences S1–S10, grouped as there')
  assert.match(draft.paragraphs[3], /leveraged or derivative products can result in losses/)
  assert.equal(draft.checkboxLabel, 'I have read and acknowledge the participation expectations and risk information above.')
  assert.ok(Object.isFrozen(draft) && Object.isFrozen(draft.paragraphs))
  for (const version of ['draft-other', 'draft-academy-participation-2', 'Draft-academy-participation', '']) {
    assert.equal(dev.participationPolicyContent(version), null, `${version} does not inherit the draft`)
  }
})

test('discovery accepts only the one policy key with a usable version', () => {
  assert.equal(validPolicy({ policy: 'academy_participation', version: 'draft-academy-participation' }), true)
  assert.equal(validPolicy({ policy: 'academy_participation', version: 'x'.repeat(64) }), true)
  for (const body of [null, {}, { policy: 'academy_participation' }, { policy: 'academy_participation', version: '' },
    { policy: 'academy_participation', version: '   ' }, { policy: 'academy_participation', version: 7 },
    { policy: 'academy_participation', version: ' v1 ' }, { policy: 'academy_participation', version: 'v1 ' },
    { policy: 'academy_participation', version: ' v1' }, { policy: 'academy_participation', version: 'v1\n' },
    { policy: 'academy_participation', version: 'x'.repeat(65) }, { policy: 'other', version: 'v1' }]) {
    assert.equal(validPolicy(body), false, JSON.stringify(body))
  }
  assert.deepEqual(['ready', 'unavailable', 'error', 'loading', 'idle'].map(policyAvailability),
    ['published', 'unpublished', 'unknown', 'unknown', 'unknown'])
})

test('the production bundle check finds draft wording and passes a clean bundle', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'wolvstreet-bundle-'))
  try {
    await mkdir(join(dir, 'assets'))
    await writeFile(join(dir, 'index.html'), '<!doctype html><title>WOLVSTREET</title>')
    await writeFile(join(dir, 'assets', 'index.js'), 'console.log("clean")')
    assert.deepEqual(await findDraftWording(dir), [])
    await writeFile(join(dir, 'assets', 'chunk.js'), `const t = "${DRAFT_MARKERS[1]}"`)
    const hits = await findDraftWording(dir)
    assert.deepEqual(hits.map(hit => hit.marker), [DRAFT_MARKERS[1]])
    assert.match(hits[0].file, /chunk\.js$/)
  } finally {
    await rm(dir, { recursive: true, force: true })
  }
})
