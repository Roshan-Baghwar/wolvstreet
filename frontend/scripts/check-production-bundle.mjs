// Fails the production build if unreviewed Academy participation-policy draft
// wording reached the bundle (Issue #106, Slice D criterion P-6). The draft
// exists only behind import.meta.env.DEV (src/content/academyParticipationPolicy.js);
// this checks the built files rather than trusting that. Run after vite build:
//
//   node scripts/check-production-bundle.mjs [dist]
import { readdir, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

// Distinctive phrases of the §9.9.9 draft (S2, S5) and its draft notice.
export const DRAFT_MARKERS = [
  'trade signals or recommendations',
  'leveraged or derivative products can result in losses',
  'Unreviewed development draft',
]

const CHECKED = /\.(js|mjs|css|html|map)$/

async function files(dir) {
  const found = []
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name)
    if (entry.isDirectory()) found.push(...await files(path))
    else if (CHECKED.test(entry.name)) found.push(path)
  }
  return found
}

// [{file, marker}] for every draft marker found under `dir`.
export async function findDraftWording(dir) {
  const hits = []
  for (const file of await files(dir)) {
    const text = await readFile(file, 'utf8')
    for (const marker of DRAFT_MARKERS) if (text.includes(marker)) hits.push({ file, marker })
  }
  return hits
}

// The Academy admin console and the Temporal polyfill it alone uses are a
// lazily loaded chunk (Issue #106 Milestone B-2a): none of their code may be
// in what index.html loads up front. Markers: the admin API path and two
// Temporal names the public site never uses.
export const ADMIN_MARKERS = ['/academy/admin/', 'toZonedDateTime', 'disambiguation']

// The files index.html loads eagerly: its module scripts and preloads.
async function entryFiles(dir) {
  const html = await readFile(join(dir, 'index.html'), 'utf8')
  const refs = [...html.matchAll(/<(?:script[^>]*\ssrc|link[^>]*rel="modulepreload"[^>]*\shref)="\/?([^"]+\.js)"/g)].map(match => match[1])
  return refs.map(ref => join(dir, ref))
}

// { entry: [{file, marker}], lazy: boolean }: admin markers in the eager
// files, and whether a lazy chunk carries them (so the markers mean something).
export async function findAdminInEntry(dir) {
  const eager = await entryFiles(dir)
  const entry = []
  for (const file of eager) {
    const text = await readFile(file, 'utf8')
    for (const marker of ADMIN_MARKERS) if (text.includes(marker)) entry.push({ file, marker })
  }
  let lazy = false
  for (const file of await files(dir)) {
    if (!file.endsWith('.js') || eager.includes(file)) continue
    const text = await readFile(file, 'utf8')
    if (ADMIN_MARKERS.every(marker => text.includes(marker))) lazy = true
  }
  return { entry, eager, lazy }
}

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const dir = process.argv[2] ?? fileURLToPath(new URL('../dist', import.meta.url))
  const hits = await findDraftWording(dir)
  if (hits.length) {
    for (const { file, marker } of hits) console.error(`Draft participation-policy wording in the production bundle: "${marker}" in ${file}`)
    process.exit(1)
  }
  const admin = await findAdminInEntry(dir)
  if (admin.eager.length === 0) {
    console.error('Production bundle check: index.html loads no script; cannot check the entry chunk.')
    process.exit(1)
  }
  if (admin.entry.length) {
    for (const { file, marker } of admin.entry) console.error(`Admin console code in the public entry chunk: "${marker}" in ${file}`)
    process.exit(1)
  }
  if (!admin.lazy) {
    console.error('Production bundle check: no lazy chunk carries the admin console, so the entry check proves nothing.')
    process.exit(1)
  }
  console.log('Production bundle check: no draft participation-policy wording; the admin console and Temporal polyfill are only in a lazy chunk.')
}
