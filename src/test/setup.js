// patch 012 (patch 010 §C6) — shared Vitest setup.

// jsdom has no canvas backend; the calculator's plan view calls getContext('2d').
// A no-op 2D context keeps that pure-presentation draw from throwing without
// pulling in the heavy `canvas` native dependency.
import '@testing-library/jest-dom/vitest'
import { afterEach } from 'vitest'
import { cleanup } from '@testing-library/react'

const ctxStub = new Proxy(
  {},
  {
    get: (target, prop) => (prop in target ? target[prop] : () => {}),
    set: (target, prop, value) => {
      target[prop] = value
      return true
    },
  },
)

if (typeof HTMLCanvasElement !== 'undefined') {
  HTMLCanvasElement.prototype.getContext = () => ctxStub
}

afterEach(() => cleanup())

// A Response-shaped stand-in for the fetch mock. The SPA only reads ok / status
// / statusText / headers.get / json / text / blob.
export const jsonResponse = (data, init = {}) => ({
  ok: init.ok ?? true,
  status: init.status ?? 200,
  statusText: init.statusText ?? 'OK',
  headers: { get: (h) => (h.toLowerCase() === 'content-type'
    ? init.contentType ?? 'application/json'
    : init.headers?.[h.toLowerCase()] ?? null) },
  json: async () => data,
  text: async () => (typeof data === 'string' ? data : JSON.stringify(data)),
  blob: async () => new Blob([JSON.stringify(data)]),
})

// Route a mocked fetch by URL substring. `routes` maps a substring to a value
// (wrapped in jsonResponse) or a function returning a Response-shaped object.
export const fetchRouter = (routes) => (url) => {
  const u = String(url)
  const key = Object.keys(routes).find((k) => u.includes(k))
  if (!key) return Promise.resolve(jsonResponse({}, { ok: false, status: 404, statusText: 'Not Found' }))
  const hit = routes[key]
  return Promise.resolve(typeof hit === 'function' ? hit(u) : jsonResponse(hit))
}
