import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'


test('admin product, lead, and enrollment surfaces handle WOLVS Lab safely', async () => {
  const products = await readFile(new URL('../src/pages/admin/Products.jsx', import.meta.url), 'utf8')
  const leads = await readFile(new URL('../src/pages/admin/Leads.jsx', import.meta.url), 'utf8')
  const enrollments = await readFile(new URL('../src/components/Students/StudentEnrollmentWorkspace.jsx', import.meta.url), 'utf8')
  const studentsApi = await readFile(new URL('../src/api/students.js', import.meta.url), 'utf8')
  assert.match(products, /\['lab', 'WOLVS Lab'\]/)
  assert.match(products, /INR 4,999 monthly pricing/)
  assert.match(leads, /value === 'lab'.*'WOLVS Lab'/)
  assert.match(enrollments, /getLabEligibility/)
  assert.match(enrollments, /LAB MEMBERSHIP/)
  assert.match(enrollments, /Lab Membership Agreement/)
  assert.match(enrollments, /Lab Risk & Third-Party Provider Acknowledgement/)
  assert.match(enrollments, /product\.type === 'lab'.*!labEligibility\?\.may_create_enrollment/)
  assert.match(studentsApi, /\/students\/\$\{studentId\}\/lab-eligibility/)
})

test('unified admin exposes state-driven Lab billing lifecycle without public checkout', async () => {
  const workspace = await readFile(new URL('../src/components/Students/StudentEnrollmentWorkspace.jsx', import.meta.url), 'utf8')
  const api = await readFile(new URL('../src/api/labMemberships.js', import.meta.url), 'utf8')
  const css = await readFile(new URL('../src/components/Students/StudentEnrollmentWorkspace.css', import.meta.url), 'utf8')
  const publicLab = await readFile(new URL('../src/pages/public/Lab.jsx', import.meta.url), 'utf8')
  for (const phrase of ['Create initial order', 'Record manual payment', 'Create payment link', 'Create renewal order', 'Schedule cancellation', 'Undo cancellation', 'Reconcile status']) assert.match(workspace, new RegExp(phrase))
  assert.match(workspace, /if \(mutation\) return/)
  assert.match(workspace, /aria-busy=\{Boolean\(mutation\)\}/)
  assert.match(workspace, /disabled=\{Boolean\(mutation\)/)
  assert.match(workspace, /No automatic charge, proration, trial, discount, refund, tax invoice, or provider payout handling/)
  assert.match(api, /manual-settlement/)
  assert.match(api, /cancel-at-period-end/)
  assert.match(css, /@media\s*\(max-width:/)
  assert.doesNotMatch(publicLab, /checkout|buy now/i)
})
