import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('../src/components/Students/StudentEnrollmentWorkspace.jsx', import.meta.url), 'utf8')

test('workspace uses backend consent and purpose-aware billing readiness instead of row counts', () => {
  assert.match(source, /getEnrollmentReadiness/)
  assert.match(source, /readiness\?\.consent_complete === true/)
  assert.match(source, /detail\.payment_ready/)
  assert.match(source, /uploadConsentDocument\(enrollment\.id, recordingType, template\.id, documentFile\)/)
  assert.doesNotMatch(source, /new Set\(consents\.map/)
})

test('workspace renders lifecycle, security gating, resubmission, and safe legacy guidance', () => {
  for (const text of ['Compatible legacy', 'Upload correction', 'Confirm rejection', 'awaiting verified consent', 'Legacy unscanned', 'Security cleared', 'Scanner error']) assert.ok(source.includes(text), text)
  assert.match(source, /formatLabel\(consent\.status\)/)
  assert.match(source, /handleVerify/)
  assert.match(source, /handleReject/)
  assert.match(source, /artifact_security_status === 'clean'/)
  assert.match(source, /Download signed PDF/)
  assert.match(source, /downloadBlob\(blob, consent\.document_original_name/)
  assert.doesNotMatch(source, /window\.open\(/)
  assert.doesNotMatch(source, /href=\{consent\.document_url\}/)
})

test('workspace handles missing templates and explicit accessible status text', () => {
  assert.ok(source.includes('No security-cleared published template is available.'))
  assert.ok(source.includes('Missing published templates:'))
  assert.match(source, /missingTemplateTypes\.length > 0/)
  assert.match(source, /Manage consent templates/)
  assert.match(source, /\/admin\/consent-templates\?returnTo=/)
  assert.match(source, /templateError && <p[^>]+role="alert"/)
  assert.match(source, /disabled=\{Boolean\(mutation\) \|\| !template\}/)
  assert.match(source, /role="alert"/)
  assert.match(source, /maxLength=\{1000\}/)
  assert.match(source, /className="workspace-refresh-button"/)
  assert.match(source, /RefreshCw/)
  assert.match(source, /programme_policies/)
  assert.match(source, /Programme Policies & Code of Conduct/)
  assert.doesNotMatch(source, /type: 'evaluation_terms'/)
})
