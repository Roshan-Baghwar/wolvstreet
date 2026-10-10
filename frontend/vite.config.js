import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
// The API is same-origin /api/v1 (D-14): production hosting routes /api/* to
// the backend, and so does the dev server. The proxy must keep the browser's
// Host header (changeOrigin: false; Vite's string shorthand rewrites it): the
// backend establishes and accepts sessions only for the host of APP_ORIGIN,
// whose development default is http://localhost:5174 (D-40).
export default defineConfig({
  appType: 'spa', // One entry point; direct deep links fall back to index.html.
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true, // fail loudly instead of silently picking another port
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: false },
    },
  },
})
