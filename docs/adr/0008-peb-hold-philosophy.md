# ADR-0008: PEB Engineering Hold System

**Status:** Accepted
**Date:** 2026-12-24
**Deciders:** PEB module owners
**Tags:** peb, holds, ifc, quality-gate, IS-800

## Context

A PEB design can be numerically complete while still missing critical
engineering information: soil data, verified sections, STAAD verification,
crane data, engineer sign-off. Releasing drawings or STAAD models in that
state creates construction risk, and a green optimizer run says nothing
about any of it.

The module already evaluates hold groups in `peb/checks.py` and derives an
overall `issue_status`. This ADR freezes the philosophy and the release gate
so the optimizer, the sample portfolio, CI and the Design Envelope all treat
holds the same way.

## Decision

Every evaluation carries an explicit register of open holds. Holds are
collected centrally in `peb/checks.evaluate_holds` and written by
`write_hold_register`. Nothing invents missing data or fakes approval.

### Hold groups

1. **STAAD verification** — `.ANL` present, zero analysis errors, reactions
   and member forces parsed, equilibrium residuals acceptable.
2. **Code checks** — IS 800 member checks (buckling, shear, bending, N-M
   interaction, classification, slenderness) on the governing envelope.
3. **Connection checks** — knee, ridge and base plate (IS 800 Cl 10 and
   related clauses).
4. **Anchor layout** — tension, shear, interaction, edge distance, embedment
   and pedestal clearance.
5. **Soil / foundation** — stays open unless SBC, founding depth and a
   geotechnical source reference are supplied; once supplied, pad bearing,
   factor of safety, pedestal and shear checks run.
6. **Fabrication dimensions** — buildable lengths, bracket elevation, bolt
   gauge and weld limits; approximate or illustrative section tables surface
   here, never silently.

### Overall issue status

| Status             | Meaning                                                        |
|--------------------|----------------------------------------------------------------|
| `SCREENING-ONLY`   | Any hold is fail, input-missing or STAAD-pending               |
| `REVIEW-READY`     | All technical holds cleared; engineer sign-off still required   |
| `FOR-CONSTRUCTION` | Technical holds cleared **and** sign-off complete              |

### Release rules

- Blocking holds (open soil data, failed STAAD, failed member checks) keep the
  status at `SCREENING-ONLY` and block construction release: no drawing issue
  and no construction-grade STAAD export.
- The sample portfolio inputs are illustrative. Missing foundation data and
  missing sign-off must keep the soil and sign-off holds open; CI asserts the
  samples are never `FOR-CONSTRUCTION`.
- Approximate section table entries (`illustrative-builtup`, `approximate`)
  must surface under the fabrication / section authenticity holds, never pass
  silently.
- The optimizer may only screen geometry. Optimizer output never clears a
  hold; a hold clears only when the underlying evidence exists.

### Public contract

- `peb.run` writes `05_report/results.json` including `holds` and
  `issue_status`.
- `reports/envelope` copies the status line and the open-hold list into the
  Design Envelope so the hand-over artefact cannot claim more than the
  register supports.
- `peb.foundation` (the footing bridge) sizes pads from envelope reactions but
  inherits the same source label (`estimated-portal` vs `staad-anl`); estimate
  path pads are screening evidence only.

## Consequences

- A red or open hold is a visible, first-class output, not a warning string.
- Tests may assert that holds stay open on the samples; they may not assert
  `FOR-CONSTRUCTION` without real input data.
- Adding a hold group requires updating `docs/HOLDS.md` and this ADR's list in
  the same change.
