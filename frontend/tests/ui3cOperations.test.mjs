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

test('dashboard and attendance surfaces stretch only while side by side', async () => {
  const [dashboard, dashboardCss, attendance, css] = await Promise.all([
    source('pages/admin/Dashboard.jsx'),
    source('pages/admin/Dashboard.css'),
    source('pages/admin/Attendance.jsx'),
    source('pages/admin/Operations.css'),
  ])

  assert.match(dashboard, /className="dashboard-grid admin-section"/)
  assert.match(dashboardCss, /\.dashboard-grid \{[^}]*align-items: stretch/)
  assert.match(dashboardCss, /@media \(max-width: 980px\)[\s\S]*\.dashboard-panel \{ min-height: 0; \}/)
  assert.match(css, /\.operations-layout \{[^}]*align-items: stretch/)
  assert.match(css, /\.operations-layout-column \{[^}]*display: flex/)
  assert.match(css, /@media \(max-width: 1180px\)[\s\S]*\.operations-layout-column \{ display: block; \}/)
  assert.match(attendance, /className="attendance-session-row"/)
})

test('attendance sessions select accessibly without an action column', async () => {
  const [attendance, css] = await Promise.all([source('pages/admin/Attendance.jsx'), source('styles/admin-patterns.css')])

  assert.doesNotMatch(attendance, /<th scope="col">Action<\/th>/)
  assert.doesNotMatch(attendance, />Open<\/button>/)
  assert.match(attendance, /tabIndex=\{0\}/)
  assert.match(attendance, /aria-selected=\{selectedSessionId === session\.id\}/)
  assert.match(attendance, /event\.key === 'Enter' \|\| event\.key === ' '/)
  assert.match(attendance, /event\.preventDefault\(\)/)
  assert.match(attendance, /onSelect\(session\.id\)/)
  assert.match(attendance, /aria-label=\{`Open attendance for/)
  assert.match(attendance, /closest\('a, button, input, select, textarea, \[role="button"\]/)
  assert.match(css, /attendance-session-row\[aria-selected="true"\]/)
  assert.match(css, /attendance-session-row \{ cursor: pointer; \}/)
})
