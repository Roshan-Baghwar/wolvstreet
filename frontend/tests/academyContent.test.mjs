import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { academyDisclaimer, academyFaqs } from '../src/pages/public/academyContent.js'

const outdated = /WOLVS-funded simulated|virtual capital provided by WOLVS|WOLVS Evaluations|separately paid opportunities|paid milestone|early completion|₹\s*15,000|15000|official partner|Apex Trader Funding|affiliate|discount code/i

async function withFrontend(run) {
  const server = await createServer({ cacheDir: 'node_modules/.vite-academy-tests', server: { middlewareMode: true, ws: false }, appType: 'custom', optimizeDeps: { noDiscovery: true, include: [] } })
  try { await run(server) } finally { await server.close() }
}

test('Academy renders included curriculum, optional Lab and independent-account boundaries', () => withFrontend(async server => {
  const { default: Academy } = await server.ssrLoadModule('/src/pages/public/Academy.jsx')
  const html = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(Academy)))
  for (const content of ['Learn the markets.', 'Train on Gold.', 'three-month', 'Financial-market fundamentals', 'Forex market structure', 'CFD mechanics', 'leveraged-product risks', 'Futures', 'XAU/USD', 'Technical analysis', 'trade planning', 'position sizing', 'daily-loss management', 'Trading psychology', 'trading journals', 'common evaluation, consistency and payout rules', 'practical experience trading funded accounts', 'Separate optional product', 'WOLVS Lab', '₹4,999 per month', 'readiness screening and availability', 'Student-owned accounts', 'own identity, email, payment details and required KYC information', 'exclusive access', 'personally makes every trading decision and executes every trade', 'does not hold credentials, access or operate student accounts', 'does not receive, divide or claim a share of your payout', 'Evaluation passes, payouts, rewards and income are not guaranteed', 'separate WOLVS reward', 'defined qualifying payout milestone', 'Passing an evaluation alone may not be sufficient', 'verification through an approved process', 'applicable Academy consent and reward conditions. Lab membership is separate', 'unverifiable, manipulated, shared, copied or rule-violating activity']) {
    assert.ok(html.includes(content), `Missing critical content: ${content}`)
  }
  assert.ok(html.includes(academyDisclaimer))
  assert.doesNotMatch(html, outdated)
  assert.match(html, /href="\/risk-disclosure"/)
  assert.match(html, /href="\/academy#enquire"/)
  assert.match(html, /aria-expanded="false"/)
  assert.match(html, /aria-controls="[^"]+-panel"/)
}))

test('shared FAQ keeps fees, student control and conditional rewards consistent', () => withFrontend(async server => {
  const { faqGroups } = await server.ssrLoadModule('/src/pages/public/faqContent.js')
  const group = faqGroups.find(([title]) => title === 'Academy, independent accounts and rewards')[1]
  assert.deepEqual(group, academyFaqs)
  const content = group.flat().join(' ')
  for (const boundary of ['does not purchase, pay for or reimburse', 'does not hold credentials, access, remotely operate or control', 'provider pays it directly to the student', 'does not receive, divide or claim a percentage', 'not guaranteed', 'subject to verification and applicable terms', 'not facilitation or authorisation of live trading', 'live entry, stop-loss or target directions']) assert.ok(content.includes(boundary), boundary)
  assert.doesNotMatch(JSON.stringify(faqGroups), outdated)
}))

test('public legal drafts and metadata remove the former evaluation-fee lifecycle', () => withFrontend(async server => {
  const { legalContent } = await server.ssrLoadModule('/src/pages/public/legalContent.js')
  const { publicMetadata } = await server.ssrLoadModule('/src/pages/public/publicConfig.js')
  assert.doesNotMatch(JSON.stringify({ legalContent, publicMetadata }), outdated)
  const terms = JSON.stringify(legalContent.terms)
  assert.ok(terms.includes('Neither fee includes a third-party evaluation account'))
  assert.ok(terms.includes('does not receive, divide or claim a share'))
  assert.ok(terms.includes('separate WOLVS reward'))
}))
