# Beam and column revision review sheet

Copy into the run folder for each proposed revision. Keep unchecked items open. Mark an item inapplicable only with the reviewer's reason. Use the [revision standard](RCC-MEMBER-REVISION.md) for decisions.

| Identification | Record |
|---|---|
| Building, model hash, revision, run ID | |
| Storey, grid, nodes, local axes, group members | |
| Solver, version, analysis time, units | |
| Adopted codes, amendments, seismic applicability | |
| Source of architectural, clearance and material constraints | |
| Designer, independent reviewer, review date | |

## Trial ledger

Use one row per section, station and governing combination. Attach solver output with units, signs and the actual reinforcement layout.

| Trial | Location and case | Warning and demand | Before → after | Capacity and utilization | Result and evidence |
|---|---|---|---|---|---|
| 01 | | | | | BLOCKED |

## Before redesign

- [ ] Confirm member and affected group against the drawing and model. Preserve the prior files and hashes.
- [ ] Reconcile units, applied loads, analysis warnings, equilibrium, supports, offsets, material grades, cracked properties and governing combinations.
- [ ] Record current dimensions, cover, clear spans, available headroom, detailing zones and maximum permissible dimensions.
- [ ] Classify the warning and select the first admissible trial. Document skipped candidates.

## Member checks

- [ ] Beam demand at critical sections includes applicable torsion and seismic capacity shear. Compare concrete maximum separately from required link steel.
- [ ] Check each support and span for flexure, shear, serviceability, anchorage and bar fit. Verify the actual link diameter, effective legs and spacing for every zone.
- [ ] Column steel percentage is independently recomputed from the cage. Record required steel, provided steel, governing cap, minimum and splice checks.
- [ ] Check simultaneous axial force and both moments at each governing location. Attach capacities, interaction calculation and second-order assessment.
- [ ] Verify both column axes, shear, confinement, splices, joint geometry, joint shear and frame mechanism where applicable.

## Before release

- [ ] Model sections match accepted trials. Regenerate loads, mass, stiffness, analysis, design envelopes, support reactions and affected foundations.
- [ ] Reconcile member schedules, bar details, quantities, drawings and calculations with the same revision.
- [ ] Record all failed trials, unresolved software assertions, limitations and review decisions.
- [ ] Verify freshness, receipts and independent engineering review. No open safety checks remain.

**Disposition**  BLOCKED / FAIL / TRIAL / VERIFIED

**Reviewer, date, signature and evidence references**  ____________________
