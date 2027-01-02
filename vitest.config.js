// patch 012 (patch 010 §C6) — Vitest config for the SPA.

// A UI smoke, not a second correctness engine: the component tests assert that
// each stateful page renders what its API returns and keeps its own invariants
// (see docs/migration-parity.md §C6). Every number still comes from a mocked
// Flask response — never a design formula re-implemented in JS (§C8).
import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.js'],
    include: ['src/**/*.test.{js,jsx}'],
    css: false,
    restoreMocks: true,
    unstubGlobals: true,
  },
})
