# ADR-0007 Partial-Contact Soil Pressure under Eccentric Loading

**Status:** Accepted
**Date:** 2026-12-24
**Deciders:** Structural design engine owners
**Tags:** foundation, eccentric-footing, bearing, IS-456

---

## Context

When a column load resultant falls outside the kern (middle-third) of a
rectangular pad, part of the base lifts off.  The classic elastic four-corner
formula produces tensile stresses in those zones; soil cannot sustain tension.
Continuing to use the full-area elastic distribution is both unsafe (it
under-estimates peak pressure) and non-compliant with common practice
(IS 1904:2021 Cl 15, Eurocode 7 §6.5.4, ACI 336.2R).

The design engine must therefore:

1. Detect when any part of the base would go into tension.
2. Solve for a reduced contact area so the resultant stays inside the
   compression zone.
3. Return a clear status code that upstream rules and reporting can act on.
4. Converge fast enough for iterative pad growth (the search runs up to 200
   passes per pad, each calling the solver once).

---

## Decision

Adopt a **rigid-base, compression-only linear pressure distribution** solved
by successive adjustment of the neutral-axis (zero-pressure line).

### Algorithm

**Step 1 — eccentricities.**

```
e_x = My / N         (along the pad length L, produced by My)
e_y = Mx / N         (along the pad width  B, produced by Mx)
```

Both are in metres; the total axial load `N` includes pad and soil
self-weight.

**Step 2 — kern test.**

If `|e_x| ≤ L/6` and `|e_y| ≤ B/6`, the resultant lies inside the kern.
Use the trapezoidal four-corner formula directly:

```
q_corner = N/(L·B) ± 6·N·e_x/L²·B ± 6·N·e_y/B²·L
```

Status → `FULL_CONTACT`.

**Step 3 — partial-contact solver (resultant outside kern).**

Assume a linearly-varying pressure diagram that is zero along a straight
neutral axis and rises to `q_max` at the compression-extreme corner.  The
neutral axis is parameterised by its intercepts on the two plan axes.
Enforce:

- Vertical equilibrium:  `∫q dA = N`
- Moment equilibrium about both centroidal axes:
  `∫q·x dA = N·e_x`,  `∫q·y dA = N·e_y`

The integrals are evaluated over the trapezoidal/triangular compression zone
analytically (not numerically) for speed.  The intercepts are found by
Newton–Raphson iteration starting from the kern-edge estimate.  Convergence
tolerance is `|ΔN/N| < 1 × 10⁻⁶`.

Status → `PARTIAL_CONTACT`.

**Step 4 — special cases.**

| Condition | Status | Action |
|-----------|--------|--------|
| `N ≤ 0` or net uplift | `NO_NET_COMPRESSION` | Pad must grow or load path changes |
| Resultant beyond the physical pad boundary | `RESULTANT_OUTSIDE` | Pad plan must grow |
| Solver stalls (no convergence in 100 inner iterations) | `SOLVER_DID_NOT_CONVERGE` | Raise `CodeViolation` |

### Contact-fraction limit

IS 1904:2021 Cl 15 and standard practice require at least two-thirds of the
base to remain in contact:

```
contact_fraction = compressed_area / (L × B) ≥ 2/3
```

This is enforced as a separate `contact_ok` check inside the growth loop; a
pad whose contact fraction falls below the limit triggers further growth even
when `q_max` is below the SBC.

### Public contract

```python
# Flat-kwargs engine (primary):
bearing_pressure(P, length, width, ex=0.0, ey=0.0) -> dict
# keys: qmax, qmin, mean, kern, status, reason, contact_fraction, pressures, model

# Typed façade (structured callers):
bearing_pressure_typed(L, B, N, Mx, My) -> PressureResult
# PressureResult.status ∈ ContactStatus enum
```

The `model` key on the engine result carries the solved pressure field object
so ULS section checks can integrate actual pressure demands rather than using
a uniform `q_max` surrogate.

### Integration with the growth engine

The status drives the governing-failure key returned to the growth loop:

| Solver status | governing key | Loop action |
|---|---|---|
| `FULL_CONTACT` or `PARTIAL_CONTACT`, `q_max ≤ SBC` | — (proceed to section checks) | No bearing growth |
| `FULL_CONTACT` or `PARTIAL_CONTACT`, `q_max > SBC` | `bearing_ok` | Grow plan |
| `PARTIAL_CONTACT`, `cf < 2/3` | `contact_ok` | Grow plan |
| `RESULTANT_OUTSIDE` | `bearing_ok` | Grow plan |
| `NO_NET_COMPRESSION` | `bearing_ok` | Raise CodeViolation |
| `SOLVER_DID_NOT_CONVERGE` | `bearing_ok` | Raise CodeViolation |

---

## Consequences

**Benefits:**

- Bearing assessment is physically correct under all eccentricity levels —
  no tensile zones, no under-estimate of `q_max`.
- ULS section checks (flexure, shear, development) integrate the actual
  non-uniform pressure diagram, not a conservative uniform `q_max`.
- The status-code / governing-key design means the growth engine and the
  reporting layer share one vocabulary; no ad-hoc string matching.
- Edge and corner pads use the same solver; the boundary overhang produces
  geometric eccentricity that the solver handles identically to load
  eccentricity.

**Trade-offs / limitations:**

- The solver assumes rigid-pad behaviour (plane pressure surface).  For very
  flexible pads or heavily non-uniform subgrades, a Winkler-spring approach
  would be more appropriate — that is out of scope here.
- The partial-contact formula assumes a straight neutral axis (the common
  assumption for rectangular sections, e.g. IS 456 Annex E analogy).
  Strictly, for biaxial eccentricity the neutral axis may curve; the error
  is conservative because the straight-axis model over-estimates the
  compression zone slightly.
- Punching-shear perimeter reduction for edge/corner pads uses `clip-to-pad`
  only (IS 456 Cl 31.6.2).  IS 456 does not provide an explicit ks-correction
  for 2- or 3-sided critical sections; the 4-sided ks is retained, which is
  conservative on corner pads.  This is noted in the per-pad design reports.

---

## Alternatives considered

| Alternative | Rejected because |
|---|---|
| Uniform `q_max` surrogate (use `q_max` for all ULS integration) | Over-estimates mid-span moments significantly on large eccentric pads, wasting steel; does not detect uplift correctly. |
| Full FEM soil-structure interaction | Disproportionate for IS 456 spread footings at this project scale; requires soil spring calibration data not available. |
| Winkler-spring analytical model | More accurate for flexible pads, but adds a stiffness parameter the project has not calibrated; rigid-pad is the IS 456 / standard practice baseline. |
| Meyerhof's oblique resultant method | Applies to inclined load on shallow foundations (sliding), not to the vertical-load biaxial moment case here. |

---

## References

- IS 1904:2021 §15 (eccentrically loaded foundations)
- IS 456:2000 Cl 31.6.2 (punching shear), Cl 34.1 (bearing), Cl 34.2.4 (one-way shear)
- Tomlinson & Woodward, *Foundation Design and Construction*, 7th ed., §4.4
- Bowles, *Foundation Analysis and Design*, 5th ed., §8.4
- `src/struds/components/contact.py` — solver implementation
- `src/struds/components/eccentric_footing.py` — integration with the design loop
- `tests/test_contact_solver.py` — invariant tests for the contact solver
- `tests/test_eccentric_footing_golden.py` — RAJAT VILLA golden fixtures
