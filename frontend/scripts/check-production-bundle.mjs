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

if (process.argv[1] && fileURLToPath(import.meta.url) === process.argv[1]) {
  const dir = process.argv[2] ?? fileURLToPath(new URL('../dist', import.meta.url))
  const hits = await findDraftWording(dir)
  if (hits.length) {
    for (const { file, marker } of hits) console.error(`Draft participation-policy wording in the production bundle: "${marker}" in ${file}`)
    process.exit(1)
  }
  console.log('Production bundle check: no draft participation-policy wording.')
}
