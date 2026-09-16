import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = name => readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')

test('admin typography and semantic tokens stay scoped away from public pages', async () => {
  const [adminCss, globalCss, publicCss, app] = await Promise.all([
    source('styles/admin.css'), source('index.css'), source('pages/public/PublicPages.css'), source('App.jsx'),
  ])
  for (const token of [
    '--admin-font-body', '--admin-font-wordmark', '--admin-text-page-title', '--admin-text-metric',
    '--admin-space-9', '--admin-bg-app', '--admin-bg-sidebar', '--admin-surface',
    '--admin-border-subtle', '--admin-text-primary', '--admin-focus', '--admin-success',
    '--admin-warning', '--admin-error', '--admin-info',
  ]) assert.ok(adminCss.includes(token), token)
  assert.match(adminCss, /:where\(\.admin-layout, \.login-page\)/)
  assert.match(adminCss, /--admin-font-body: "DM Sans Variable"/)
  assert.match(adminCss, /--admin-font-wordmark: "Inter Variable"/)
  assert.doesNotMatch(adminCss, /(^|\n)\s*(button|input|select|textarea|table|h1|h2|p)\s*\{/)
  assert.match(app, /import '\.\/styles\/admin\.css'/)
  assert.match(globalCss, /font-family: "DM Sans Variable"/)
  assert.equal(globalCss.match(/font-display: swap/g)?.length, 2)
  assert.match(publicCss, /--pub-font-body: 'DM Sans Variable'/)
  assert.doesNotMatch(publicCss, /--admin-/)
})

test('shared admin structures cover page, surface, button, field and status foundations', async () => {
  const css = await source('styles/admin.css')
  for (const selector of [
    '.admin-page', '.admin-page-header', '.admin-page-title-block', '.admin-section', '.admin-section-header',
    '.admin-surface', '.admin-button', '.admin-button--secondary', '.admin-button--quiet',
    '.admin-button--destructive', '.admin-field', '.admin-help-text', '.admin-field-error',
    '.admin-status-badge', '.admin-status-badge--pending', '.admin-status-badge--success',
    '.admin-status-badge--warning', '.admin-status-badge--error', '.admin-status-badge--historical',
  ]) assert.ok(css.includes(selector), selector)
  assert.match(css, /\.admin-button\s*\{[\s\S]*?min-height: 44px/)
  assert.match(css, /\.admin-field :where\(input, select, textarea\)[\s\S]*?font-size: var\(--admin-text-base\)/)
  assert.match(css, /\.admin-button:disabled[\s\S]*?cursor: not-allowed/)
})

test('sidebar keeps routes, active semantics and a usable mobile drawer', async () => {
  const [component, css, layout] = await Promise.all([
    source('components/Sidebar/Sidebar.jsx'), source('components/Sidebar/Sidebar.css'), source('components/Layout/AdminLayout.jsx'),
  ])
  for (const path of ['/admin/students', '/admin/leads', '/admin/cohorts', '/admin/products', '/admin/enrollments', '/admin/consent-templates', '/admin/finance', '/admin/operations', '/admin/archives']) assert.ok(component.includes(path), path)
  assert.doesNotMatch(component, /Legacy Rewards|Legacy Archive|\/admin\/rewards|\/admin\/evaluations/)
  assert.match(component, /aria-current=\{isActive \? 'page'/)
  assert.match(component, /WOLVSTREET\./)
  assert.match(css, /\.sidebar-link\s*\{[\s\S]*?min-height: 44px/)
  assert.match(css, /\.sidebar-nav\s*\{[\s\S]*?overflow-y: auto/)
  assert.match(css, /@media \(max-width: 760px\)[\s\S]*?\.admin-sidebar\.open/)
  assert.match(layout, /event\.key === 'Escape'/)
  assert.match(layout, /document\.body\.style\.overflow = 'hidden'/)
  assert.match(layout, /menuButtonRef\.current\?\.focus/)
  assert.match(layout, /className="admin-skip-link"/)
})

test('header exposes route context, drawer state and wordmark scope', async () => {
  const [component, css] = await Promise.all([source('components/Header/Header.jsx'), source('components/Header/Header.css')])
  for (const title of ['Dashboard', 'Students', 'Leads', 'Cohorts', 'Products', 'Enrollments', 'Consent templates', 'Archived Records', 'Finance', 'Collections', 'Subscriptions', 'Operations', 'Sessions']) assert.ok(component.includes(`'${title}'`), title)
  assert.match(component, /aria-controls="admin-navigation"/)
  assert.match(component, /aria-expanded=\{menuOpen\}/)
  assert.match(component, /header-eyebrow admin-wordmark/)
  assert.match(css, /\.admin-header\s*\{[\s\S]*?position: sticky/)
  assert.match(css, /\.notification-button\s*\{[\s\S]*?width: 44px[\s\S]*?height: 44px/)
  assert.match(component, /notification-icon-wrap/)
  assert.match(component, /notificationCount > 99 \? '99\+'/)
  assert.match(css, /\.notification-badge\s*\{[\s\S]*?top: -7px[\s\S]*?right: -10px/)
})

test('dashboard separates operations, gross collections and lifecycle truth', async () => {
  const [component, css] = await Promise.all([source('pages/admin/Dashboard.jsx'), source('pages/admin/Dashboard.css')])
  for (const phrase of ['Operational summary', 'Billing and gross collections', 'Academy Gross Collections', 'Lab Gross Collections', 'Finance Review Required', 'These figures are not revenue or profit', 'Academy course lifecycle']) assert.ok(component.includes(phrase), phrase)
  assert.match(component, /operationsStats/)
  assert.match(component, /financeStats/)
  assert.match(component, /stat-value-placeholder/)
  assert.match(component, /role="alert"/)
  assert.match(component, /Try again/)
  assert.match(component, /disabled=\{isLoading \|\| operationsLoading\}/)
  assert.match(css, /grid-template-columns: repeat\(4, minmax\(0, 1fr\)\)/)
  assert.match(css, /\.finance-stats-grid \{ grid-template-columns: repeat\(3/)
  assert.match(css, /\.finance-stats-grid \.stat-card:nth-child\(4\) \{ grid-column: 1 \/ span 2; \}/)
  assert.equal((component.match(/label: '(?:Enrollment Payments|Academy Gross Collections|Lab Gross Collections|Pending Billing Orders|Finance Review Required)'/g) || []).length, 5)
  assert.doesNotMatch(component, /label: '.*Sixth/i)
  assert.match(component, /Needs Attention/)
  assert.match(component, /Nothing currently needs attention/)
  assert.match(css, /font-variant-numeric: tabular-nums/)
  assert.match(css, /@media \(max-width: 600px\)[\s\S]*?grid-template-columns: 1fr/)
})

test('core search controls share one focus treatment and retain accessible sizing', async () => {
  const css = await source('styles/admin-patterns.css')
  assert.match(css, /\.students-search input,\.leads-search input,\.registry-search input\):focus-visible \{ outline: none; \}/)
  assert.match(css, /\.students-search input,\.leads-search input,\.registry-search input\) \{ font-size: 16px; \}/)
  assert.match(css, /\.students-search,\.leads-search,\.registry-search > div\) \{ min-height: 44px; height: 44px; \}/)
  for (const pageName of ['pages/admin/Students.jsx', 'pages/admin/Leads.jsx', 'pages/admin/Enrollments.jsx']) {
    const page = await source(pageName)
    assert.match(page, /type="search"/)
  }
})

test('reduced motion and responsive gutters are explicit', async () => {
  const [adminCss, layoutCss] = await Promise.all([source('styles/admin.css'), source('components/Layout/AdminLayout.css')])
  assert.match(adminCss, /@media \(prefers-reduced-motion: reduce\)/)
  assert.match(adminCss, /animation-duration: 0\.01ms !important/)
  assert.match(layoutCss, /padding: var\(--admin-space-9\)/)
  assert.match(layoutCss, /@media \(max-width: 1180px\)[\s\S]*?padding: var\(--admin-space-7\)/)
  assert.match(layoutCss, /@media \(max-width: 760px\)[\s\S]*?var\(--admin-space-4\)/)
  assert.match(layoutCss, /overflow-x: clip/)
})
