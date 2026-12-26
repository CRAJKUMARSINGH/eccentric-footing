# 0001 — `dev_ok` reports straight-bar development

Status: accepted, 15 Mar. Supersedes: none.

## Context
Every recorded pad fails `dev_ok`. Two readings: the check is wrong, or the pads
are. The generator this repo grew from applied a 0.67 hook factor, so it sized
footings against a hooked bar while the check sized against a straight one. Both
are defensible; the mix is not.

## Decision
`_check` reports the **straight-bar** requirement: `demand_si` is `Ld` from
IS 456 Cl 26.2.1 with no hook or bend reduction, `limit_si` is the available
embedment from the pad soffit to the reinforcement centroid. The 0.67 factor is
*not* applied in the check.

Consequences, all accepted:
- `dev_ok` is false on every pad the generator produced. Those pads genuinely
  lack embedment for straight bars.
- `dev_ok` becomes a `MAJOR` hold, not `CRITICAL` — a hooked bar is a real and
  ordinary remedy.
- `DesignRequest` gains `dev_bars_hooked: bool = False`, which applies the
  Cl 26.2.1 factor at the *demand* side, so the check stays a single comparison.
- The differential oracle's development divergence is a register entry, not a
  tolerance.

## Alternatives rejected
- *Apply the factor in the check.* Hides the optimism in the generator and makes
  `dev_ok` true for pads that will be detailed straight.
- *Leave `dev_ok` advisory.* It already is advisory in practice; naming it a hold
  is what stops it being ignored.

## Consequences
Sample decks fail until `dev_bars_hooked` is set. That is the intended signal.
The week-25 mutation run should kill a mutant that drops the factor.
