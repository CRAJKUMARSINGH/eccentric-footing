// Patch 011 E5 / patch 012 — the one place the solver verdict maps onto a badge
// class. Shared by the Shell strip and the automation dashboard so the two can
// never disagree, and importable by the Vitest smoke without a DOM.
export const SOLVER_BADGE = {
  READY: 'b-completed',
  BUSY: 'b-running',
  UNPINNED: 'b-blocked',
  UNAVAILABLE: 'b-failed',
}

// A refusal is anything that is not an unambiguous READY.
export const solverBlocked = (state) => Boolean(state) && state !== 'READY'

// Human label for the verdict, defaulting rather than showing blanks.
export const solverLabel = (state) => state || 'UNKNOWN'
