import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'

const workspace = fs.readFileSync(new URL('../src/components/Students/StudentEnrollmentWorkspace.jsx', import.meta.url), 'utf8')
const finance = fs.readFileSync(new URL('../src/pages/admin/FinancePayments.jsx', import.meta.url), 'utf8')
const overview = fs.readFileSync(new URL('../src/pages/admin/FinanceOverview.jsx', import.meta.url), 'utf8')
const api = fs.readFileSync(new URL('../src/api/academyBilling.js', import.meta.url), 'utf8')

test('Academy workspace uses trusted order actions and prevents repeat mutations', () => {
  assert.match(workspace, /Create course-fee order/)
  assert.match(workspace, /Record manual payment/)
  assert.match(workspace, /Create payment link/)
  assert.match(workspace, /if \(mutation\) return null/)
  assert.match(api, /academy-billing-orders/)
  assert.doesNotMatch(api, /amount/)
})

test('Finance uses explicit gross collection categories and review labels', () => {
  for (const category of ['academy_course_fee', 'lab_initial_membership', 'lab_membership_renewal', 'legacy_evaluation', 'legacy_unclassified', 'other_unclassified']) assert.match(finance, new RegExp(category))
  assert.match(overview, /Gross collections/)
  assert.match(overview, /not recognized revenue/)
  assert.match(finance, /Pending billing orders are operational obligations/)
})
