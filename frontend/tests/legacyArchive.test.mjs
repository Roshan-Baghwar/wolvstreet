import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'

const read = path => readFile(new URL(path, import.meta.url), 'utf8')

test('unified admin legacy archive is read-only and exposes no former mutation controls', async () => {
  const files = await Promise.all([
    read('../src/pages/admin/Evaluations.jsx'),
    read('../src/pages/admin/EvaluationLifecycle.jsx'),
    read('../src/pages/admin/FinanceRewards.jsx'),
  ])
  const content = files.join('\n')
  assert.match(content, /Legacy Archive/)
  assert.match(content, /read.only/i)
  assert.doesNotMatch(content, /Create Evaluation|Pass PRE|Fail PRE|Create Reward Record|Record Reward as Disbursed|Complete Academy Early/)
})

test('legacy frontend API contains archive reads and no mutation wrapper', async () => {
  const api = await read('../src/api/evaluations.js')
  assert.match(api, /admin\/legacy\/evaluation-cycles/)
  assert.match(api, /admin\/legacy\/rewards/)
  assert.doesNotMatch(api, /method:\s*['"](?:POST|PATCH|DELETE)/)
})

test('current Academy and Lab administration contains no evaluation action link', async () => {
  const workspace = await read('../src/components/Students/StudentEnrollmentWorkspace.jsx')
  assert.doesNotMatch(workspace, /Manage Evaluation|evaluation-opportunities|Create Reward/)
})
