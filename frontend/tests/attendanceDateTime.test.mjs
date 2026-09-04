import { test } from 'node:test'
import assert from 'node:assert/strict'
import { toLocalInput, attendanceCheckIn } from '../src/components/Operations/attendanceDateTime.js'

process.env.TZ = 'Asia/Kolkata'
test('check-in displays browser-local time and preserves the original instant', () => {
  const original = '2026-09-04T04:30:12.345Z'
  assert.equal(toLocalInput(original), '2026-09-04T10:00')
  for (const status of ['present', 'late']) {
    assert.equal(attendanceCheckIn(status, toLocalInput(original), original), original)
    assert.equal(attendanceCheckIn(status, '2026-09-04T11:00', original), '2026-09-04T05:30:00.000Z')
  }
  assert.equal(toLocalInput('2026-09-04T04:30:00'), '2026-09-04T10:00')
  for (const status of ['absent', 'excused']) assert.equal(attendanceCheckIn(status, '2026-09-04T10:00', original), null)
})
