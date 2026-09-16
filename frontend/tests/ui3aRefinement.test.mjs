import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = name => readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')

test('Consent Templates keep catalogue groups and stable shared columns', async () => {
  const [page, css] = await Promise.all([source('pages/admin/ConsentTemplates.jsx'), source('pages/admin/ConsentTemplates.css')])
  for (const text of ['Academy required templates', 'Lab required templates', 'Deprecated template history', 'Enrollment Agreement', 'Risk Disclosure', 'Programme Policies & Code of Conduct', 'Lab Membership Agreement', 'Lab Risk Acknowledgement', 'Evaluation Terms']) assert.ok(page.includes(text), text)
  assert.match(page, /template-col-version[	\s\S]*template-col-actions/)
  assert.match(css, /table-layout: fixed/)
  for (const column of ['template-col-version', 'template-col-status', 'template-col-security', 'template-col-effective', 'template-col-history', 'template-col-actions']) assert.match(page, new RegExp(column))
  assert.match(page, /<details><summary>/)
  assert.match(page, /template\.document_type !== 'evaluation_terms'/)
  assert.match(css, /min-width: 44px; min-height: 44px/)
  assert.match(css, /overflow-x: auto/)
})

test('Finance Overview retains all current metrics with semantic hierarchy', async () => {
  const page = await source('pages/admin/FinanceOverview.jsx')
  const css = await source('pages/admin/Finance.css')
  const fields = ['gross_collections_this_month', 'academy_gross_collections_this_month', 'lab_initial_gross_collections_this_month', 'lab_renewal_gross_collections_this_month', 'legacy_evaluation_gross_collections_this_month', 'pending_billing_orders', 'unclassified_payment_records', 'paid_enrollment_payments_this_month', 'pending_payment_attempts', 'failed_payment_attempts', 'refunded_payment_records', 'active_subscriptions', 'past_due_subscriptions', 'active_renewals_due_within_30_days']
  for (const field of fields) assert.ok(page.includes(field), field)
  for (const group of ['current', 'pipeline', 'attention', 'historical']) assert.match(page, new RegExp(`key: '${group}'`))
  assert.match(page, /Pending billing orders.*Not included in collections/)
  assert.match(page, /finance-metric-group--\$\{group\.key\}/)
  assert.match(page, /key: 'historical'/)
  assert.match(page, /key: 'attention'/)
  assert.match(css, /finance-metric-grid/)
  assert.match(css, /@media \(max-width: 760px\)/)
  assert.doesNotMatch(page, /rewards_ready_to_disburse|rewards_disbursed_this_month/)
})

test('Archived Records consolidates historical navigation and preserves old URLs', async () => {
  const [archive, router, sidebar, financeNav, returnDestination] = await Promise.all([
    source('pages/admin/Archives.jsx'), source('app/App.jsx'), source('components/Sidebar/Sidebar.jsx'),
    source('components/Finance/FinanceNav.jsx'), source('auth/returnDestination.js'),
  ])
  assert.match(router, /path="archives" element=\{<Archives \/>\}/)
  assert.match(router, /LegacyArchiveRedirect view="evaluations"/)
  assert.match(router, /LegacyArchiveRedirect view="rewards"/)
  assert.match(archive, /Archived Records/)
  assert.match(archive, /Historical Evaluations/)
  assert.match(archive, /Historical Rewards/)
  assert.match(archive, /retired, historical and read-only|retired evaluation and reward history/i)
  assert.doesNotMatch(archive, /\b(Create|Publish|Retry)\b/)
  assert.doesNotMatch(archive, /onClick=.*(create|publish|retire|disburs)/i)
  assert.match(sidebar, /Archived Records/)
  assert.doesNotMatch(sidebar, /Legacy Rewards|Legacy Archive|\/admin\/rewards|\/admin\/evaluations/)
  assert.doesNotMatch(financeNav, /Legacy Rewards|rewards/)
  assert.match(returnDestination, /archives/)
  assert.match(archive, /params\.get\('view'\) === 'rewards' \? 'rewards' : 'evaluations'/)
})

test('UI-3A styles stay admin-only and preserve public styling isolation', async () => {
  const [finance, consent, archives, publicCss] = await Promise.all([
    source('pages/admin/Finance.css'), source('pages/admin/ConsentTemplates.css'), source('pages/admin/Archives.css'), source('pages/public/PublicPages.css'),
  ])
  for (const css of [finance, consent, archives]) assert.doesNotMatch(css, /\.pub-/)
  assert.doesNotMatch(publicCss, /finance-metric|\.template-col-|archive-tabs/)
})