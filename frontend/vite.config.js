import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig(({ command, mode }) => {
  if (command === 'build' && mode !== 'development') {
    const value = loadEnv(mode, process.cwd(), 'VITE_').VITE_API_BASE_URL
    let url
    try { url = new URL(value) } catch { /* Report configuration without its value. */ }
    if (!url || url.protocol !== 'https:' || ['localhost', '127.0.0.1', '[::1]'].includes(url.hostname) || url.username || url.password || url.search || url.hash) {
      throw new Error('Production builds require VITE_API_BASE_URL with an explicit HTTPS API URL. Use --mode development only for local verification.')
    }
  }
  return {
  appType: 'spa', // One entry point, including direct public and admin deep links.
  plugins: [react()],
  server: {
    port: 5174,
    strictPort: true, // fail loudly instead of silently picking another port
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
  }
})
