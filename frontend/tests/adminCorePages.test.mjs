import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = name => readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')

test('UI-2 operational patterns remain admin scoped and reuse UI-1 tokens', async () => {
  const [css, app] = await Promise.all([source('styles/admin-patterns.css'), source('App.jsx')])
  assert.match(app, /import '\.\/styles\/admin-patterns\.css'/)
  assert.doesNotMatch(css, /(^|\n)\s*(table|input|button|dialog)\s*\{/)
  for (const token of ['--admin-border-subtle', '--admin-surface', '--admin-text-primary', '--admin-focus']) assert.ok(css.includes(token), token)
  assert.match(css, /\.admin-layout \.admin-record-table/)
  assert.match(css, /min-height: 44px/)
  assert.match(css, /font-size: 14px/)
})

test('shared data table, toolbar, state, pagination and dialog patterns are complete', async () => {
  const css = await source('styles/admin-patterns.css')
  for (const selector of ['.admin-filter-toolbar', '.admin-table-scroll', '.admin-record-table', '.admin-row-actions', '.admin-pagination', '.admin-empty-state', '.admin-table-loading', '.admin-dialog', '.admin-form']) assert.ok(css.includes(selector), selector)
  assert.match(css, /\.admin-table-scroll:focus-visible/)
  assert.match(css, /overflow-x: auto/)
  assert.match(css, /@media \(max-width: 600px\)/)
})

test('students expose creation, duplicate-submit guard, workspace action and coherent states', async () => {
  const page = await source('pages/admin/Students.jsx')
  assert.match(page, /if \(isSubmitting\) return/)
  assert.match(page, /Open workspace/)
  assert.match(page, /setSelectedStudentId\(student\.id\)/)
  assert.match(page, /No students yet/)
  assert.match(page, /No matching students/)
  assert.match(page, /admin-record-table/)
  assert.match(page, /admin-page-title/)
})

test('leads preserve filters, status updates, career and Floor context', async () => {
  const page = await source('pages/admin/Leads.jsx')
  for (const phrase of ['WOLVS Floor', 'Not specified', 'Reset filters', 'View appointments']) assert.ok(page.includes(phrase), phrase)
  assert.match(page, /updateLeadStatus/)
  assert.match(page, /isBusy \|\| !nextStatus/)
  assert.match(page, /admin-status-badge/)
  assert.match(page, /lead-message-preview/)
})

test('appointments expose timezone-aware scheduling, real pagination and terminal restrictions', async () => {
  const [page, api, router] = await Promise.all([source('pages/admin/Appointments.jsx'), source('api/appointments.js'), source('app/App.jsx')])
  for (const phrase of ['Asia/Kolkata', 'Display timezone', 'No-show', 'Reschedule appointment', 'This terminal status cannot be reopened', 'Showing']) assert.ok(page.includes(phrase), phrase)
  assert.match(page, /const TERMINAL = new Set/)
  assert.match(page, /PAGE_SIZE = 25/)
  assert.match(page, /Date\/time with UTC offset/)
  assert.match(page, /\[\+-\]\\d\{2\}:\\d\{2\}/)
  assert.match(api, /\/admin\/appointments/)
  assert.match(router, /path="appointments"/)
})

test('cohorts retain validated date forms and supported summary data only', async () => {
  const page = await source('pages/admin/Cohorts.jsx')
  assert.match(page, /End date must be on or after the start date/)
  assert.match(page, /summary\.enrollment_count/)
  assert.match(page, /Planned capacity not specified/)
  assert.match(page, /admin-page-title/)
})

test('products describe Academy, fixed Lab and unavailable Floor safely', async () => {
  const page = await source('pages/admin/Products.jsx')
  for (const phrase of ['one-time billing', 'INR 4,999', 'Academy eligibility required', 'Planned · lead capture only', 'Unknown (']) assert.ok(page.includes(phrase), phrase)
  assert.match(page, /disabled=\{isSaving \|\| form\.type === 'lab'\}/)
  assert.match(page, /enrollment and billing unavailable · subscriptions unavailable/)
})

test('enrollments keep lifecycle operations in the student workspace and never offer Floor creation', async () => {
  const page = await source('pages/admin/Enrollments.jsx')
  assert.match(page, /Open enrollment workspace/)
  assert.match(page, /Create from student workspace/)
  assert.match(page, /preserved Floor history is read-only/)
  assert.doesNotMatch(page, /createEnrollment\(/)
  assert.match(page, /admin-record-table/)
  assert.match(page, /Reset/)
})
