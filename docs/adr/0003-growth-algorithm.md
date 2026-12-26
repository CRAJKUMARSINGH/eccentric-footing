# 0003 — Deterministic growth, capped, with an explicit violation

- **Status:** Proposed
- **Date:** 2027-05-31
- **Reviewer:** —
- **Supersedes:** —
- **Superseded-by:** —

## Context
An under-sized footing must be grown until it passes or until growth stops being
useful. Free growth hides the difference between "solved" and "made enormous";
unbounded growth turns a bad input into a 40-second run and a 9 m pad.

## Decision
Growth is a fixed sequence, and exhausting it is a failure with a code.

- Step is `50 mm`, rounded up to the next `100 mm` on application.
- Order is width `B` first, then length `L`, alternating one step per
  iteration — so a biaxial deficiency grows both axes rather than one.
- `MAX_ITER = 40`. Reaching it raises `CodeViolation("growth_cap")` carrying
  the last dimension pair and the governing check.
- Each axis is separately capped by `MAX_B_MM` / `MAX_L_MM`; hitting either is
  `CodeViolation("size_cap")`.
- No automatic retry. The caller re-runs with different inputs.

## Alternatives
- **Proportional growth.** Fewer iterations to a pass, but it obscures which
  axis was deficient and makes the growth trace unreadable. Lost on diagnosis.
- **Grow only the governing axis.** Cheaper, but the governing axis flips
  mid-run on eccentric cases and the trace becomes incoherent. Lost on
  determinism.
- **Return the last dimensions on cap.** Produces a footing that looks valid and
  is not. Lost on honesty — this is the reason for `CodeViolation`.

## Consequences
- The run is reproducible and the growth trace diffs cleanly between versions.
- 40 iterations at 50 mm reaches `+2 m` per axis from any start, which covers
  the realistic range; anything beyond it is an input problem, not a sizing one.
- `CodeViolation` is a *third* outcome alongside pass and fail. Every consumer
  must handle three states, and the ones that were written for two are a live
  bug class — week 13's `CodeViolation` test is the guard.
- Alternating growth over-grows the non-governing axis on strongly eccentric
  cases. Accepted: over-size is cheap, under-size is not.
