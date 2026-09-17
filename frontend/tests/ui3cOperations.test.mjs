import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = name => readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')

test('admin operations add an attendance route and coherent session/attendance navigation', async () => {
  const [sidebar, router, header] = await Promise.all([
    source('components/Sidebar/Sidebar.jsx'),
    source('app/App.jsx'),
    source('components/Header/Header.jsx'),
  ])

  assert.match(sidebar, /\/admin\/attendance/)
  assert.match(sidebar, /Attendance/)
  assert.match(router, /path="attendance"/)
  assert.match(router, /<Attendance/)
  assert.match(header, /attendance\//)
  assert.match(header, /'Attendance'/)
})

test('sessions and attendance pages expose supported filters, summary states and backend-safe actions', async () => {
  const [sessions, attendance, css] = await Promise.all([
    source('pages/admin/Sessions.jsx'),
    source('pages/admin/Attendance.jsx'),
    source('pages/admin/Operations.css'),
  ])

  assert.match(sessions, /Search/)
  assert.match(sessions, /No sessions yet/)
  assert.match(sessions, /Create Session/)
  assert.match(attendance, /Select a session/)
  assert.match(attendance, /No attendance records/)
  assert.match(attendance, /Present|Late|Absent|Excused/)
  assert.match(css, /attendance-.+|session-/)
})
