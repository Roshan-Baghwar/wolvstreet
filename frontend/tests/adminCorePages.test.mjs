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
