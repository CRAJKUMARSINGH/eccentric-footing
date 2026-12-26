# 0004 — Holds are findings; overrides are signed

- **Status:** Proposed
- **Date:** 2027-05-31
- **Reviewer:** —
- **Supersedes:** —
- **Superseded-by:** —

## Context
Values that are real but not in the code — a bearing pressure, an anchor
capacity, a development length — must be recorded at the point of use, with
provenance, and must survive to the output. A `logging.warning` does not
survive; a comment does not reach the consumer. ADR 0001 fixes the severity of
the one hold that fires on nearly every run; this ADR fixes the mechanism.

## Decision
A hold is a first-class record, not a log line.

- A hold carries `hold_id`, `check`, `severity`, `clause`, `detail`.
- Severity is `CRITICAL | MAJOR | MINOR`. `CRITICAL` and `MAJOR` require a
  clause; a clause-less `CRITICAL` is demoted to `MAJOR` in the same PR.
- The store deduplicates by `(hold_id, check)` — one hold per value per run,
  not one per use.
- `CRITICAL` blocks. `MAJOR` blocks the envelope and stamps `DRAFT`.
  `MINOR` is informational and never blocks.
- Overrides live in `docs/audit/overrides.json` with `hold_id`, `by`, `on`,
  `reason`, `clause`. An override without a reason is rejected by `P10`.

## Alternatives
- **`logging.warning`.** Zero structure, invisible to gates, invisible to the
  envelope. Lost immediately.
- **Raise on every hold.** Unusable — a single run produces dozens, mostly
  benign. Lost on ergonomics.
- **Unsigned overrides.** Faster to apply and indistinguishable from a deleted
  check six months later. Lost on auditability.

## Consequences
- Holds reach the envelope, the gate report and the audit pack, so a hand-entered
  value cannot quietly become a load-bearing assumption.
- Two files now gate a submission (`HOLDS.md`, `overrides.json`) and both need
  review attention.
- Deduplication means a hold that should have fired 40 times fires once; the
  `detail` must therefore name the count where it matters.
- Severity drift is a live risk in both directions. `P09` compares emitted
  severity to the published table, and every demotion is visible in the diff.
