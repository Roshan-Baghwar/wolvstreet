import { test } from 'node:test'
import assert from 'node:assert/strict'
import { returnDestination } from '../src/auth/returnDestination.js'

test('returns to supported Admin routes with local query and fragment', () => {
  for (const pathname of ['/admin', '/admin/']) {
    assert.equal(returnDestination({ pathname, search: '?view=history', hash: '#details' }), `${pathname}?view=history#details`)
  }
})
test('rejects external, malformed and unknown destinations', () => {
  for (const pathname of ['https://example.com', '//example.com', '/admin/../login', '/admin/%2e%2e/login', '/admin\\evil', '/admin/does-not-exist', '/admin/students', '/admin/enrollments/123/evaluation']) {
    assert.equal(returnDestination({ pathname }), '/admin')
  }
  assert.equal(returnDestination(null), '/admin')
})
