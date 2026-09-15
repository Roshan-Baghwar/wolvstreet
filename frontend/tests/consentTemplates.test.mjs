import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const page = readFileSync(new URL('../src/pages/admin/ConsentTemplates.jsx', import.meta.url), 'utf8')
const css = readFileSync(new URL('../src/pages/admin/ConsentTemplates.css', import.meta.url), 'utf8')
const router = readFileSync(new URL('../src/app/App.jsx', import.meta.url), 'utf8')
const sidebar = readFileSync(new URL('../src/components/Sidebar/Sidebar.jsx', import.meta.url), 'utf8')

test('unified admin routes to consent templates and exposes every current group', () => {
  assert.match(router, /path="consent-templates" element=\{<ConsentTemplates \/>\}/)
  assert.match(sidebar, /label: 'Consent Templates'[\s\S]*?path: '\/admin\/consent-templates'/)
  for (const text of ['Enrollment Agreement', 'Risk Disclosure', 'Programme Policies & Code of Conduct', 'Lab Membership Agreement', 'Lab Risk Acknowledgement']) assert.ok(page.includes(text), text)
  assert.match(page, /ACADEMY_TYPES\.every/)
  assert.match(page, /LAB_TYPES\.every/)
})

test('historical Evaluation Terms is read-only and cannot enter create or publish actions', () => {
  assert.match(page, /HISTORICAL_TYPES = \[\{ value: 'evaluation_terms'/)
  assert.match(page, /cannot be created, published, or used for a new consent/)
  assert.match(page, /template\.document_type !== 'evaluation_terms'/)
  assert.doesNotMatch(page, /CURRENT_TYPES = \[\.\.\.ACADEMY_TYPES, \.\.\.LAB_TYPES, \.\.\.HISTORICAL_TYPES/)
})

test('page covers loading, empty, errors, validation and guarded lifecycle refreshes', () => {
  for (const text of ['Loading consent-template registry', 'No versions have been created.', 'Choose a PDF file', '10 MB or smaller', 'template-form-error']) assert.ok(page.includes(text), text)
  assert.match(page, /if \(mutation\) return/)
  assert.match(page, /await createConsentTemplate/)
  assert.match(page, /await publishConsentTemplate/)
  assert.match(page, /await retireConsentTemplate/)
  assert.match(page, /await load\(\)/)
  assert.match(page, /requestError\.reasonCode/)
  assert.match(page, /load\(\{ preserveError: true \}\)/)
  assert.match(page, /<ConfirmationDialog/)
  assert.match(page, /Historical verified consents remain linked to their original version/)
})

test('security state is visible and gates publication and download without a mark-clean action', () => {
  for (const text of ['Scanning / quarantined', 'Security cleared', 'Rejected', 'Scanner error', 'Legacy unscanned', 'Checksum mismatch']) assert.ok(page.includes(text), text)
  assert.match(page, /template\.security_status !== 'clean'/)
  assert.match(page, /security_reason/)
  assert.match(page, /security_checked_at/)
  assert.match(page, /mandatory malware screening/)
  assert.doesNotMatch(page, /mark clean/i)
  assert.doesNotMatch(page, /storage_key|scanner_signature_version/)
})

test('download stays authenticated, attachment-oriented and cleans object URLs', () => {
  assert.match(page, /getConsentTemplateDocument\(template\.id\)/)
  assert.match(page, /downloadBlob\(blob, template\.original_name/)
  const utility = readFileSync(new URL('../src/utils/download.js', import.meta.url), 'utf8')
  assert.match(utility, /link\.download = safeDownloadName/)
  assert.match(utility, /link\.remove\(\)/)
  assert.match(utility, /URL\.revokeObjectURL/)
  assert.doesNotMatch(page, /storage_key|sha256/)
})

test('responsive and accessible markers prevent page-level mobile overflow', () => {
  assert.match(page, /aria-busy=/)
  assert.match(page, /role="alert"/)
  assert.match(page, /role="status"/)
  assert.match(page, /tabIndex="0" aria-label=/)
  assert.match(css, /\.template-table-scroll[^}]*overflow-x: auto/)
  assert.match(css, /@media \(max-width: 760px\)/)
  assert.match(css, /@media \(max-width: 520px\)/)
  assert.match(css, /@media \(prefers-reduced-motion: reduce\)/)
})
