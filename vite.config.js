import { defineConfig } from 'vite'

// Patch 009 R3 — dev proxy so the Vite dev server talks to the Flask API on
// :5000 without CORS rewriting. Production is served from dist/ by Flask itself
// (app_server.py /app/ route), so no proxy is involved there.
export default defineConfig(({ command }) => ({
  base: command === 'build' ? '/app/' : '/',
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:5000',
      '/parse': 'http://127.0.0.1:5000',
      '/design': 'http://127.0.0.1:5000',
      '/components': 'http://127.0.0.1:5000',
      '/component': 'http://127.0.0.1:5000',
      '/project': 'http://127.0.0.1:5000',
      '/download': 'http://127.0.0.1:5000',
      // Patch 012 — the newly ported surfaces (preview, intake, drafting, deploy).
      '/preview': 'http://127.0.0.1:5000',
      '/new-project': 'http://127.0.0.1:5000',
      '/new-building': 'http://127.0.0.1:5000',
      '/drafting': 'http://127.0.0.1:5000',
      '/workflow': 'http://127.0.0.1:5000',
    },
  },
}))
