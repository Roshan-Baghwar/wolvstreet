import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { publicRouteAccent } from '../src/pages/public/publicConfig.js'

test('footer interactions use the shared pathname-derived route palette', async () => {
  const [baseCss, motionCss, pageCss, layout] = await Promise.all([
    readFile(new URL('../src/pages/public/Public.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicMotion.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicPages.css', import.meta.url), 'utf8'),
    readFile(new URL('../src/pages/public/PublicLayout.jsx', import.meta.url), 'utf8'),
  ])

  assert.deepEqual([
    publicRouteAccent('/academy'),
    publicRouteAccent('/lab'),
    publicRouteAccent('/floor'),
    publicRouteAccent('/mind'),
    publicRouteAccent('/desk'),
  ], ['academy', 'lab', 'floor', 'mind', 'desk'])
  for (const pathname of ['/', '/about', '/faq', '/careers', '/contact', '/privacy-policy', '/missing']) {
    assert.equal(publicRouteAccent(pathname), 'default', pathname)
  }
  assert.equal(publicRouteAccent(new URL('/lab?source=academy', 'https://wolvstreet.com').pathname), 'lab')
  assert.equal(publicRouteAccent(new URL('/lab#pricing', 'https://wolvstreet.com').pathname), 'lab')
  assert.equal(publicRouteAccent(new URL('/careers?role=WOLVS%20Desk%20Trader', 'https://wolvstreet.com').pathname), 'default')

  assert.match(baseCss, /data-route-accent='academy'\],\.pub-site\[data-route-accent='desk'\][^}]*--pub-route-highlight:var\(--pub-academy-accent\)/)
  assert.match(baseCss, /data-route-accent='lab'[^}]*--pub-route-highlight:var\(--pub-lab-accent\)/)
  assert.match(baseCss, /data-route-accent='floor'[^}]*--pub-route-highlight:var\(--pub-floor-accent\)/)
  assert.match(baseCss, /data-route-accent='mind'[^}]*--pub-route-highlight:var\(--pub-mind-accent\)/)
  assert.match(motionCss, /\.pub-footer a:is\(:hover, :focus-visible\) \{ color: var\(--pub-route-highlight\); \}/)
  assert.match(motionCss, /\.pub-footer a:focus-visible \{ outline-color: var\(--pub-route-highlight\); \}/)
  assert.doesNotMatch(`${baseCss}\n${motionCss}`, /\.pub-footer[^}]*:hover[^}]*var\(--pub-accent\)/)
  assert.doesNotMatch(`${baseCss}\n${motionCss}`, /\.pub-lab[^}]*\.pub-footer|\.pub-footer[^}]*\.pub-lab/)

  assert.match(baseCss, /\.pub-wordmark i\{[^}]*background:var\(--pub-route-accent\)/)
  assert.match(motionCss, /\.pub-nav \.pub-nav-link:is\(:hover, :focus-visible, \[aria-current='page'\]\) \{ color: var\(--pub-route-highlight\); \}/)
  assert.match(pageCss, /--pub-font-body: 'DM Sans Variable', 'Segoe UI', sans-serif/)
  assert.match(pageCss, /--pub-font-wordmark: 'Inter Variable', Inter, 'Segoe UI', sans-serif/)
  assert.match(layout, /<footer className="pub-footer">[\s\S]*?<BrandWordmark \/>/)
})
