import assert from 'node:assert/strict'
import fs from 'node:fs'
import test from 'node:test'


const workspace = fs.readFileSync(new URL('../src/components/Students/StudentEnrollmentWorkspace.jsx', import.meta.url), 'utf8')
const products = fs.readFileSync(new URL('../src/pages/admin/Products.jsx', import.meta.url), 'utf8')
const enrollments = fs.readFileSync(new URL('../src/pages/admin/Enrollments.jsx', import.meta.url), 'utf8')
const paymentsApi = fs.readFileSync(new URL('../src/api/payments.js', import.meta.url), 'utf8')
const academyApi = fs.readFileSync(new URL('../src/api/academyBilling.js', import.meta.url), 'utf8')
const client = fs.readFileSync(new URL('../src/api/client.js', import.meta.url), 'utf8')


test('Floor stays visible but is clearly lead-only and absent from enrollment choices', () => {
  assert.match(products, /Planned · lead capture only · enrollment and billing unavailable/)
  assert.match(products, /Catalog visibility does not enable enrollment, billing, payments, or subscriptions/)
  assert.match(enrollments, /preserved Floor history is read-only/)
  assert.match(workspace, /products\.filter\(\(product\) => product\.type === 'academy'/)
  assert.match(workspace, /products\.filter\(\(product\) => product\.type === 'lab'/)
  assert.doesNotMatch(workspace, /products\.filter\(\(product\) => product\.type === 'wolvs_floor'/)
})


test('historical unsupported product cards expose no financial mutation', () => {
  assert.match(workspace, /WOLVS Floor is lead-only/)
  assert.match(workspace, /Existing historical records remain visible and unchanged/)
  assert.doesNotMatch(paymentsApi, /method:\s*'(POST|PATCH)'/)
  assert.doesNotMatch(workspace, /createManualPayment|updatePaymentStatus|createPaymentLink\(enrollment\.id\)/)
})


test('Academy continues to use only purpose-aware billing and controlled errors retain reason codes', () => {
  assert.match(academyApi, /academy-billing-orders/)
  assert.match(workspace, /Create course-fee order/)
  assert.match(workspace, /settleAcademyBillingManually/)
  assert.match(client, /error\.reasonCode = reasonCode/)
})
