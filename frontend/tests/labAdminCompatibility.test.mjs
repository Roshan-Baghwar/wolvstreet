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
  assert.match(enrollments, /Lab-specific terms, billing, payment, subscription, and activation await Batch 4B/)
  assert.match(enrollments, /product\.type === 'lab'.*!labEligibility\?\.may_create_enrollment/)
  assert.match(studentsApi, /\/students\/\$\{studentId\}\/lab-eligibility/)
})
