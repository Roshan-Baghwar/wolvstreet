import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { headerLinks, footerGroups, publicMetadata, business } from '../src/pages/public/publicConfig.js'

test('every shared public navigation destination has a route and metadata', async () => {
  const router = await readFile(new URL('../src/app/App.jsx', import.meta.url), 'utf8')
  const routes = new Set([...router.matchAll(/<Route path="([^"]+)"/g)].map(match => match[1]))
  assert.equal(Object.keys(publicMetadata).length, 14)
  for (const path of Object.keys(publicMetadata)) assert.ok(routes.has(path), `Missing route: ${path}`)
  for (const [destination] of [...headerLinks, ...footerGroups.flatMap(([, links]) => links)]) {
    const path = destination.split('#')[0]
    assert.ok(routes.has(path), `Broken navigation: ${destination}`)
    assert.ok(publicMetadata[path]?.every(Boolean), `Missing metadata: ${path}`)
  }
  assert.equal(business.phone, null)
  assert.equal(business.address, null)
  assert.deepEqual(headerLinks.map(([, label]) => label), ['Academy', 'Lab', 'Floor', 'Mind', 'Desk', 'About', 'FAQ', 'Careers'])
  assert.ok(!headerLinks.some(([path]) => path === '/contact'))
})
