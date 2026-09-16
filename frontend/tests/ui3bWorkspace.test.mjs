import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = name => readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')

test('workspace establishes student and enrollment context before workflow sections', async () => {
  const [details, workspace, css] = await Promise.all([
    source('pages/admin/StudentDetails.jsx'), source('components/Students/StudentEnrollmentWorkspace.jsx'), source('components/Students/StudentEnrollmentWorkspace.css'),
  ])
  assert.match(details, /STUDENT CONTEXT/)
  assert.match(details, /student-details-title/)
  assert.match(details, /Back to Students/)
  for (const section of ['Legal Consents', 'Academy Course Fee', 'Billing & paid access', 'Academy course term']) assert.match(workspace, new RegExp(section))
  assert.match(workspace, /enrollment-workspace-title/)
  assert.match(workspace, /workspace-enrollment-context/)
  assert.match(css, /workspace-readiness/)
})

test('readiness uses authoritative projection fields and prioritizes blockers', async () => {
  const workspace = await source('components/Students/StudentEnrollmentWorkspace.jsx')
  for (const field of ['missing_types', 'pending_types', 'rejected_types', 'paid_awaiting_consent', 'consent_complete_awaiting_payment', 'activation_state']) assert.match(workspace, new RegExp(field))
  for (const phrase of ['Required consent is missing', 'Consent review pending', 'Corrected consent required', 'Paid, awaiting verified consent', 'Ready for course billing', 'Reconciliation required']) assert.match(workspace, new RegExp(phrase))
  assert.match(workspace, /<EnrollmentReadiness readiness=\{readiness\} productType=\{productType\}/)
  assert.doesNotMatch(workspace, /mark ready|bypass.*consent/i)
})

test('Academy and Lab workflows remain separate and preserve business boundaries', async () => {
  const [workspace, academy, lab] = await Promise.all([
    source('components/Students/StudentEnrollmentWorkspace.jsx'), source('api/academyBilling.js'), source('api/labMemberships.js'),
  ])
  assert.match(workspace, /const isLab = productType === 'lab'/)
  assert.match(workspace, /LAB_REQUIRED_CONSENTS/)
  assert.match(workspace, /REQUIRED_CONSENTS/)
  assert.match(academy, /academy-billing-orders/)
  assert.match(lab, /lab-billing-orders\/initial/)
  assert.match(lab, /lab-billing-orders\/renewal/)
  assert.match(workspace, /4999\.00/)
  assert.match(workspace, /No cohort/)
  assert.doesNotMatch(workspace, /\bPRE\b|\bFINAL\b|Reward eligibility|payout milestone|early completion/)
})

test('Consent security and Floor history remain guarded and read-only', async () => {
  const [workspace, css] = await Promise.all([source('components/Students/StudentEnrollmentWorkspace.jsx'), source('components/Students/StudentEnrollmentWorkspace.css')])
  for (const state of ['Scanning / quarantined', 'Security cleared', 'Security rejected', 'Scanner error', 'Legacy unscanned', 'Structural checks only']) assert.match(workspace, new RegExp(state))
  assert.match(workspace, /securityClean = consent\?\.artifact_security_status === 'clean'/)
  assert.match(workspace, /productType === 'wolvs_floor'/)
  assert.match(workspace, /historical records remain visible and unchanged/)
  assert.match(css, /min-height: 44px/)
  assert.match(css, /@media \(max-width: 680px\)/)
})

test('Workspace keeps Session and Attendance work deferred to UI-3C', async () => {
  const workspace = await source('components/Students/StudentEnrollmentWorkspace.jsx')
  assert.doesNotMatch(workspace, /createSession|updateAttendance|attendance mutation/i)
})
