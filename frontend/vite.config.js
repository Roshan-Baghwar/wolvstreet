import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
// The API is same-origin /api/v1 (D-14): production hosting routes /api/* to
// the backend, and so does the dev server. The proxy must keep the browser's
// Host header (changeOrigin: false; Vite's string shorthand rewrites it): the
// backend establishes and accepts sessions only for the host of APP_ORIGIN,
// whose development default is http://localhost:5174 (D-40).
//
// WOLVS_E2E_PROXY_DEBUG=1 (a browser-suite diagnostic run only, Issue #98;
// off by default) also logs each proxied request's lifecycle to stderr with a
// UTC timestamp: sent upstream, answered (status), ended, failed, or closed by the
// browser before an answer. Method and path only, never a query string,
// header, cookie or body.
const proxyTrace = process.env.WOLVS_E2E_PROXY_DEBUG === '1'
let proxyIds = 0
function traceProxy(proxy) {
  const ids = new WeakMap()
  const log = (req, event) => {
    try {
      process.stderr.write(`[e2e-proxy] ${new Date().toISOString()} ${event} #${ids.get(req) ?? '?'} ${req.method} ${req.url.split('?')[0]}\n`)
    } catch { /* a diagnostic never breaks the proxy */ }
  }
  proxy.on('proxyReq', (_proxyReq, req, res) => {
    ids.set(req, (proxyIds += 1))
    log(req, 'sent upstream')
    res.on('close', () => { if (!res.writableFinished) log(req, 'browser closed before the answer was sent') })
  })
  proxy.on('proxyRes', (proxyRes, req) => log(req, `answered ${proxyRes.statusCode}`))
  proxy.on('end', req => log(req, 'ended'))
  proxy.on('error', (err, req) => log(req, `failed ${err?.code ?? err?.name}`))
}

export default defineConfig({
  appType: 'spa', // One entry point; direct deep links fall back to index.html.
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true, // fail loudly instead of silently picking another port
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false, ...(proxyTrace && { configure: traceProxy }) },
    },
  },
})
