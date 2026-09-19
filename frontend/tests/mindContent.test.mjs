import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { headerLinks, publicRouteAccent } from '../src/pages/public/publicConfig.js'

test('Mind is the fourth public vertical with its own emerald route palette', async () => {
  const server = await createServer({ cacheDir: 'node_modules/.vite-mind-tests', server: { middlewareMode: true, ws: false }, appType: 'custom', optimizeDeps: { noDiscovery: true, include: [] } })
  try {
    const { default: Mind } = await server.ssrLoadModule('/src/pages/public/Mind.jsx')
    const html = renderToStaticMarkup(createElement(MemoryRouter, null, createElement(Mind)))
    for (const content of ['WOLVS MIND', 'A steadier mind', '01 / Prepare', '02 / Notice', '03 / Review', 'What Mind is not']) assert.ok(html.includes(content), content)
    assert.match(html, /href="\/mind#enquire"/)
    assert.equal(publicRouteAccent('/mind'), 'mind')
    assert.deepEqual(headerLinks.slice(0, 5), [['/academy', 'Academy'], ['/lab', 'Lab'], ['/floor', 'Floor'], ['/mind', 'Mind'], ['/desk', 'Desk']])
  } finally { await server.close() }
})
