import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'


test('Academy workspace exposes authoritative term states and guarded actions', async () => {
  const workspace = await readFile(new URL('../src/components/Students/StudentEnrollmentWorkspace.jsx', import.meta.url), 'utf8')
  for (const phrase of ['Academy course term', 'Course start', 'Course end', 'Time remaining', 'Complete course', 'Withdraw enrollment', 'Withdrawal reason', 'Reconciliation required']) {
    assert.match(workspace, new RegExp(phrase, 'i'))
  }
  assert.match(workspace, /detail\.completion_due/)
  assert.match(workspace, /\['pending', 'active'\]\.includes\(detail\?\.enrollment_status\)/)
  assert.match(workspace, /maxLength=\{500\}/)
  assert.match(workspace, /aria-busy=\{Boolean\(mutation\)\}/)
  assert.match(workspace, /Save verified legacy term/)
  assert.match(workspace, /type="datetime-local"/)
  assert.doesNotMatch(workspace, /early.completion|₹15,000|₹50,000/i)
})


test('Academy lifecycle API uses narrow authenticated operations', async () => {
  const api = await readFile(new URL('../src/api/enrollments.js', import.meta.url), 'utf8')
  assert.match(api, /academy-lifecycle/)
  assert.match(api, /\/complete/)
  assert.match(api, /\/withdraw/)
  assert.match(api, /academy-lifecycle\/reconcile/)
  assert.match(api, /academy-lifecycle\/reconcile-term/)
  assert.doesNotMatch(api, /status.*completed/)
})


test('dashboard displays lifecycle counts separately from revenue', async () => {
  const dashboard = await readFile(new URL('../src/pages/admin/Dashboard.jsx', import.meta.url), 'utf8')
  for (const phrase of ['Pending activation', 'Active within term', 'Completion due', 'Completed', 'Withdrawn', 'Reconciliation required']) {
    assert.match(dashboard, new RegExp(phrase))
  }
  assert.match(dashboard, /summary\?\.academy_lifecycle/)
})
