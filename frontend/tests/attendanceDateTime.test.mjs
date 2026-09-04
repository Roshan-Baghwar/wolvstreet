import { test } from 'node:test'
import assert from 'node:assert/strict'
import { toLocalInput, attendanceCheckIn, formatAttendanceCheckIn } from '../src/components/Operations/attendanceDateTime.js'

process.env.TZ = 'Asia/Kolkata'
test('student history renders naive UTC and explicit offsets as the same local check-in', () => {
  for (const value of ['2026-09-04T04:35:00', '2026-09-04T04:35:00Z', '2026-09-04T10:05:00+05:30']) {
    assert.match(formatAttendanceCheckIn(value), /10:05/)
  }
  assert.equal(formatAttendanceCheckIn(null), '—')
})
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
