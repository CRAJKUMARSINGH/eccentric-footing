# Oracles

An oracle is an independent computation of a number the engine also produces.
It exists so a golden can be wrong in public rather than only different.

Rules:

1. Nothing under this package imports `struds` or the engine modules. Plain
   arithmetic on published formulas only. Gate rule R21 enforces this.
2. Oracles speak their own units and their own symbols on purpose; copying the
   engine's parameter names would copy its mistakes.
3. A differential test (`tests/test_oracles.py`) compares each oracle against
   the public API on a grid of synthetic cases and names every divergence.
4. Divergence is recorded in `docs/audit/oracle_divergence.md` with a verdict:
   engine wrong, oracle wrong, or both approximating different physics.

Current oracles:

- `strap_detect_closed_form` — middle-third / inside-base classification for
  a rectangular pad under biaxial eccentricity, from the kern inequalities.
- `two_column` — two-column combined-footing statics: resultant location and
  per-end bearing from equilibrium alone (teaching reference, quarantined
  from the production path).
