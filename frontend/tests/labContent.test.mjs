import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { headerLinks, footerGroups } from '../src/pages/public/publicConfig.js'
import { labPrice, labMembership, labDisclaimer } from '../src/pages/public/labContent.js'
import { publicLeadContext } from '../src/pages/public/publicLeadContext.js'

test('Lab content, homepage architecture and shared navigation support the standalone product', async () => {
  const server = await createServer({ cacheDir: 'node_modules/.vite-lab-tests', server: { middlewareMode: true, ws: false }, appType: 'custom', optimizeDeps: { noDiscovery: true, include: [] } })
  try {
    async function render(page) {
      const { default: Component } = await server.ssrLoadModule(`/src/pages/public/${page}.jsx`)
      return renderToStaticMarkup(createElement(MemoryRouter, null, createElement(Component)))
    }
    const html = await render('Lab')
    assert.equal(labMembership.price, '₹4,999')
    assert.equal(labPrice, '₹4,999 per month')
    for (const content of [labPrice, labDisclaimer, 'active WOLVS Academy students and Academy graduates', 'Public admission outside Academy is not currently offered', 'readiness', 'Third-party evaluation fees are not included', 'student-owned and independently operated', 'own legal identity, email, KYC details and payment method', 'never holds or uses your credentials', 'never operates student accounts', 'never places, modifies or closes trades', 'never receives or divides the provider payout', 'does not guarantee an evaluation pass, payout, reward, profit or income', 'separate from the provider payout', 'Academy, Lab, consent and reward requirements', 'Shared, copied, manipulated, unverifiable or rule-violating activity is ineligible', 'Weekly Performance Review', 'Position-Size Planning', 'Platform and Rule Orientation']) assert.ok(html.includes(content), content)
    assert.match(html, /href="\/lab#enquire"/)
    assert.doesNotMatch(html, /WOLVS-funded simulated|virtual capital provided by WOLVS|₹15,000|Apex Trader Funding|Join now|auto.?renew|most popular/i)
    const home = await render('Home')
    assert.equal((home.match(/class="pub-product /g) || []).length, 4)
    const cards = [...home.matchAll(/<a(?=[^>]*class="pub-product )[^>]*>/g)].map(([tag]) => tag.match(/href="([^"]+)"/)[1])
    assert.deepEqual(cards, ['/academy', '/lab', '/floor', '/desk'])
    assert.match(await render('Academy'), /href="\/lab"/)
    assert.ok(headerLinks.some(([path, label]) => path === '/lab' && label === 'Lab'))
    assert.ok(footerGroups.flatMap(([, links]) => links).some(([path]) => path === '/lab'))
    const layout = await readFile(new URL('../src/pages/public/PublicLayout.jsx', import.meta.url), 'utf8')
    assert.match(layout, /id="public-navigation"[\s\S]*headerLinks\.map/)
    const router = await readFile(new URL('../src/app/App.jsx', import.meta.url), 'utf8')
    assert.match(router, /<Route path="\/lab" element={<Lab \/>} \/>/)
  } finally { await server.close() }
})

test('Lab enquiries preserve the supported API contract and label their message', () => {
  assert.deepEqual(publicLeadContext('lab', 'Academy graduate'), { interested_in: null, message: '[WOLVS Lab enquiry]\nAcademy graduate' })
  assert.ok(publicLeadContext('lab', 'a'.repeat(2970)).message.length <= 3000)
  assert.ok(publicLeadContext('lab', '').message.includes('WOLVS Lab'))
  assert.deepEqual(publicLeadContext('academy', ''), { interested_in: 'academy', message: null })
  assert.deepEqual(publicLeadContext('wolvs_floor', 'Hello'), { interested_in: 'wolvs_floor', message: 'Hello' })
  assert.deepEqual(publicLeadContext('', ''), { interested_in: null, message: null })
})
