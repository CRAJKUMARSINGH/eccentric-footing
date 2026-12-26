# 0005 — SI throughout, converted only at the boundary

- **Status:** Proposed
- **Date:** 2027-05-31
- **Reviewer:** —
- **Supersedes:** —
- **Superseded-by:** —

## Context
Every published disaster in this class of software is a unit error: `kN` read as
`N`, `kNm` divided by `kN` and stored as `mm`. A single imperial leak is enough.
See `UNITS.md` for the canonical table; this ADR records why it is enforced
rather than documented.

## Decision
Internal units are `kN`, `kNm`, `MPa`, `mm`, `mm²`, `mm⁴`. Nothing else.

- No unit suffixes on intermediate variables — the suffix is the type's job.
- Conversion happens in exactly two places: the input parser and the output
  formatter. No conversion inside the solver.
- A `gate_units` AST scan rejects a variable name that implies a non-SI unit
  (`*_psi`, `*_ksi`, `*_ft`, `*_in`) outside those two modules.
- `m` for metre is banned in code; `mm` is the only length unit. `e3`/`e-3`
  scaling is explicit and local.

## Alternatives
- **A unit-carrying numeric type** (`pint`, `astropy.units`). Correct and
  heavyweight; also slow enough to matter inside the 40-iteration growth loop,
  and it does not stop the wrong unit being *chosen*. Lost on cost-to-value.
- **Suffixes on every variable** (`span_mm`). Verbose, and the suffixes rot —
  `span_mm` holding metres is a classic. Lost on consistency.
- **Convention only, in a doc.** The current state before the gate; it drifted
  within weeks. Lost on evidence.

## Consequences
- The solver reads as physics, not as bookkeeping, and a reviewer can check a
  line without checking a conversion.
- The `m`/`mm` ban means every imported value from a drawing is multiplied by
  `1e3` at the parser and nowhere else — including where the source was already
  in `mm`. That redundancy is the point.
- The AST scan is a heuristic and will occasionally flag a legitimate name;
  the allowlist lives in the gate config, not in the source.
- Imperial input is supported only by the parser. An imperial-only source
  document gets converted once and the original is not retained in the record.
