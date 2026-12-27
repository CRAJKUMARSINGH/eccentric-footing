<!-- RCC-RULEBOOK:START -->
# RCC beam and column revision standard

Standing procedure for every project in this repository. Recorded 2026-12-21.
Applies to STRUDS, STAAD and independent checks. Units are mm, kN, kN·m and MPa unless the source explicitly says otherwise. This is a design and review procedure. The engineer of record approves the basis, exceptions and construction issue.

**Never transfer a passing section, group or reinforcement ratio from another project.** The trial sequence is reusable. The loads, constraints, detailing and verified outcome belong to one model revision only.

## 1. Establish the basis before selecting a section

1. Record the jurisdiction, adopted editions, amendments, governing load and seismic standards, ductility class, framing system and any stricter project limits. Verify the current BIS records at project start and after a standards change. Flag missing applicability decisions for review. Never silently apply a numerical default as a code requirement.
2. Freeze a read-only copy of geometry, analysis inputs, releases, offsets, diaphragms, supports, section orientations, material grades, cracking assumptions, load cases, combinations and design preferences. Include software version, source hashes, run ID and analysis timestamp.
3. Identify building, storey, grid, member number, start and end nodes, local axes, station, joint, group membership and governing combination. Beam numbers can repeat across floors. An ambiguous group or unknown units stops automatic revision. Confirm the active model and process before every write. Never use a global change to clear a local warning.
4. Record permitted widths, depths, cover, exposure, fire, headroom, architecture, joint and foundation limits. Check continuity with storeys above and below. Reject any candidate outside these limits before applying it. Missing limits permit a labelled exploratory calculation only.
5. Verify gravity, wall, equipment, stair, wind and seismic loads, both signs, torsion, mass, combinations, drift and model equilibrium. Check that the solver actually included each governing case. A single gravity combination does not establish a complete envelope.

## 2. Diagnose the failure first

| Observation | Required action | Stop or reject when |
|---|---|---|
| Beam links too close for the configured practical minimum | Recalculate required shear steel and try a larger link or more effective legs | No arrangement fits while meeting every maximum spacing rule |
| Beam exceeds maximum shear resistance | Revise the section, check reactions, torsion and demand, then reanalyse | Do not treat extra links as a cure for concrete shear capacity |
| Beam flexure, deflection, anchorage or crack check fails | Check effective depth, bars, stiffness, support and service loads independently | A shear-only change does not resolve these checks |
| Column exceeds the software steel target | Confirm gross area, actual bar area, lap zones, load case and project cap | Required or provided steel exceeds the governing cap |
| Column fails biaxial interaction or stability | Review concurrent actions, axes, slenderness, eccentricities and second-order effects | A smaller steel percentage alone cannot clear the failure |
| Joint, confinement or frame mechanism fails | Redesign the connected members and verify both framing directions | Do not accept isolated member passes |
| Solver assertion, stale file, missing demand or unidentified group | Preserve diagnostics and stop the affected branch | Never issue from Ignore, an empty report or an old receipt |

## 3. Beam decision sequence

Use IS 456 clauses 23, 26, 38, 40, 41 and 42 and the applicable seismic detailing provisions. For a rectangular web in ordinary beam shear, compare nominal stress Vu/(bw × d) using N and mm with the relevant concrete shear strength and Table 20 maximum. Use effective depth to the tensile steel centroid, not overall depth. Apply the correct critical section, torsion interaction and applicable capacity-design shear before selecting links.

1. For a spacing warning only, preserve the current bar layout as the baseline. For 8 mm two-leg links, trial 10, 12 and 16 mm diameter, then 4, 6 and 8 effective legs. Skip values that do not increase the selected property or cannot fit. Use one active option at a time. Read back the actual diameter, leg count, spacing, beam and division after redesign. A disabled control cannot change a design.
2. Compute the effective link area crossing the shear plane and required area per spacing. Verify minimum shear steel, the applicable upper spacing limits, first link, end and joint zones, hooks, bends, concrete placement and support of longitudinal bars. The observed 100 mm software minimum is a project setting. Do not impose it as a universal minimum or relax tighter seismic spacing. If the feasible spacing interval is empty, revise the arrangement or section.
3. For maximum shear failure use the project trial order below. Keep grades and scope unchanged. Recalculate flexure, compression steel, ductility, serviceability, effective depth, torsion, development, curtailment, joint anchorage and local support effects after each change.

## 4. Column decision sequence

Use IS 456 clauses 25, 26.5.3 and 39, including 39.6 and 39.7. Apply the governing seismic column, joint and confinement requirements where applicable.

1. Calculate provided longitudinal percentage as 100 × sum of actual bar areas / gross section area. Record required and provided values separately. The software maximum field is a limit, never an instruction to provide that percentage. Use unrounded values in checks.
2. The standing project ceiling is **4.0%**. Apply any stricter project, detailing, lap-zone or statutory restriction. IS 456 clause 26.5.3.1 gives general longitudinal limits of 0.8% and 6% with specific qualifications, including the usual 4% lap consideration. These general values do not override this project's ceiling. Check the applicable minimum independently, including the oversized-section provision when justified.
3. If only the software target is exceeded, trial a practical discrete cage within the approved ceiling for the identified group. Check bar spacing, distribution, cross-ties, splice congestion, couplers, anchorage, cover, confinement, constructibility and starter bars. Never raise the ceiling to pass a rounded display. **4.0093% exceeds 4.0%.**
4. At each governing station use concurrent Pu, Mux and Muy from the same combination. Obtain uniaxial capacities at that Pu using the actual section, cover, bar coordinates and strengths. Under IS 456 clause 39.6 check (abs(Mux)/Mux1)^αn + (abs(Muy)/Muy1)^αn ≤ 1.0. Determine αn from Pu/Puz under that clause. Do not combine unrelated maxima, extrapolate capacity outside the interaction surface, or use this formula for an unsupported axial regime.
5. Include minimum eccentricity, effective length and sway classification about both axes, slenderness and applicable additional moments or validated second-order analysis. Check column shear in both directions. A previous biaxial factor is historical. Require final, independently reproducible interaction results and governing cases.
6. If steel, interaction or stability still fails, resize in the relevant local direction. Check the standard trial order against weak-axis demand and the vertical load path. A specific engineer-approved directional trial takes precedence. Preserve the chosen centreline or face constraint and account for added eccentricity. Recheck every member in the group, affected joints and foundations.

## 5. Shared rectangular section trial order

This is the owner's preferred search order, not a universal code sizing rule. Each arrow requires a persistent failure and a fresh check. Keep adequate existing dimensions. Do not reduce material quality or silently change orientation.

- Raise width below 300 to 300 at the existing depth. Skip that step if width already meets or exceeds 300.
- Next increase depth by 150, then width by 50 once, then depth by 100 per subsequent trial.
- Beam example in mm: 230 × 450 → 300 × 450 → 300 × 600 → 350 × 600 → 350 × 700.
- Column example in mm: 230 × 300 → 300 × 300 → 300 × 450 → 350 × 450 → 350 × 550. The RAJAT 230 × 350 trial was a specific user-directed exception. It is not a default for future projects.
- Stop at the first feasible candidate for full reanalysis, or earlier at a project limit, infeasible aspect ratio, non-improving response, repeated candidate, unresolved warning or missing data. Escalate for an alternate framing or section solution. Never loop indefinitely or apply a change indiscriminately.

## 6. Seismic and system checks

Before accepting any candidate, confirm whether ductile detailing applies. Under IS 13920:2016 review clauses 6–9 and applicable amendments for beam geometry, end reinforcement, capacity shear, column dimensions, axial stress, joint shear, anchorage, confinement, splice locations and strong-column weak-beam requirements in each direction. Clause 7.1.1 of the base edition includes 300 mm and a beam-bar-diameter criterion. **Screen out 230 mm column dimensions where the 300 mm minimum governs.** A 300 mm trial can also be insufficient. Verify the adopted amended text and beam bar diameters. Do not presume that a gravity-only result establishes seismic compliance.

A larger beam may raise joint and column demands. A larger column changes stiffness, force distribution and foundation reactions. Update the analytical model, self-weight, mass, offsets, stiffness, load paths and support reactions. Regenerate analysis and envelopes. Recheck drift, stability, overturning, adjacent members, foundations, straps, punching, bearing and setbacks. Repeat until the analysed and detailed sections match and the entire affected system passes. A local STRUDS redesign has no authority to close this loop by itself.

## 7. Records and release

For each attempt retain a row with the following fields.

~~~text
run | model hash | revision | storey | member/group | nodes | local axes | station
combination | Pu | Mux | Muy | Vu | torsion | units | original section | trial section
grade | cover | bars | link diameter/legs/spacing | required % | provided % | cap
interaction before/after | shear demand/capacity | warning | decision | reason
analysis hash | calculation reference | report path | reviewer | date
~~~

Each row is TRIAL, FAIL, BLOCKED or VERIFIED. Missing evidence stays BLOCKED. Record the actual bar schedule and section adopted in the model. Require fresh analysis, signed-off inputs, independent governing calculations, model-to-drawing reconciliation, complete run receipts and engineer review before issue. A test pass verifies software behaviour only. Preserve the original model and rejected alternatives.

## 8. Grouping beams across storeys

**Group for a common detail only after individual analysis.** Keep the original members, stiffnesses, loads, results and identifiers in the model. Never average demand or design by copying one floor. A shared mark can simplify schedules, bar cutting and site work.

1. Start with parallel beams on the same directed grid segment at different elevations. Match section, span and local axes. The automatic screen uses X–Z plan coordinates rounded to mm in a Y-up deck. Separate bays, reversed connectivity, offsets, rotated sections and segmented spans need separate review before comparing signs or stations.
2. Compare direct member load patterns by case, direction, type, position and multiplicity. Treat self-weight, slab distribution, point reactions, wall openings and lateral actions separately in full analysis. Do not infer equivalence from matching distributed loads.
3. Check actual supports and continuity at both ends, material grades, cover, framing role, load path, detailing zones and joint constraints. Keep transfer, floating-column support, cantilever, setback, discontinuity, tank and special roof beams separate unless specifically justified. Unknown data prevents a shared design recommendation.
4. For every pair in a proposed group compare corresponding signed actions at the same normalized stations and combinations. Include both ends, supports, interior extrema and load or section changes. Use local axial force, both shears, torque and both moments. Preserve concurrent actions. The default screening difference is 5% of the larger absolute value, with a tiny numerical zero tolerance. This is a configurable software heuristic, not a code allowance. A chain of close matches cannot waive an outlying pair.
5. Detail to the governing positive and negative demands at each region. Keep the controlling storey, member, combination and station. Do not combine unrelated extrema as a simultaneous load. Recheck the proposed common cage on every member for strength, serviceability, anchorage, congestion and seismic requirements. Split the group if any member fails or common detailing becomes impractical.
6. A grouping result never authorises a bulk redesign. Recompute after any change to model, loads, dimensions or detailing. The engineer records accepted groups, exceptions and the individual checks before assigning a shared drawing mark.

The [beam grouping API guide](docs/BEAM-GROUPING.md) documents the read-only screen and its limits.

## Reference control

Check the [BIS standards portal](https://standards.bis.gov.in/) for adopted editions, amendments and supersession. Working clause references are [IS 456:2000](https://www.cracindia.in/admin/uploads/IS-456.pdf) and [IS 13920:2016](https://nfrlyconstruction.org/uploads/File/Codes/17072023-29_147_IS_13920-2016_DUCTILE_DETAILING_OF_RC_STRUCTURES.pdf_504314034.pdf). The linked copies are reading aids. Record the controlled editions used on each job. Revalidate the rules whenever the governing standards, software, materials or project constraints change.

Use the [member review sheet](docs/RCC-MEMBER-REVIEW-SHEET.md) to record each revision.
<!-- RCC-RULEBOOK:END -->

# eccentric-footing

Eccentric and strap footing design to IS 456, plus a portal-frame engine, with
gates that make the numbers hard to change by accident.

## Quickstart

```bash
pip install -e .[dev]
make verify                     # every gate (Windows: python -m tools.verify)
python -m struds.cli design --help
```

## What is where

| Path | Holds |
|---|---|
| `src/struds/api/` | the public design entry point (ADR 0006) |
| `src/struds/components/` | implementation, private |
| `src/struds/struds/` | STRUDS desktop pipeline (see `docs/OPERATIONS.md`) |
| `peb/` | portal-frame engine |
| `tests/golden/` | frozen engineering decisions |
| `tests/oracles/` | teaching references (ADR 0007) |
| `tools/` | gates; `tools.verify` runs all of them |
| `docs/adr/` | why things are the way they are |
| `docs/DESIGN-WORKFLOW.md` | the mandatory A-Z design register |
| `design-projects/rajat-villa/` | RAJAT VILLA input, output and review data |

## Gates

`make verify` — `python -m tools.verify` on Windows — runs: lint, docs,
codes-doc, docs-links, prose, repo, runbook, design, gate-api, gate-units,
gate-golden, gate-tolerance, pragma, session, matrix, changelog, pack-sync,
nav, test, packaged-test, gate, gate-footing, e2e.

`gate` and the golden and tolerance gates are the ones that surprise you. Read
`docs/CONTRIBUTING.md` before your first PR.

## Contracts

Units (ADR 0005) · API stability (`docs/audit/API-POLICY.md`) · goldens
(`docs/audit/GOLDEN-POLICY.md`) · holds (`docs/HOLDS.md`) · tolerances
(`docs/TOLERANCE.md`).

## History

Chronological log, append-only: `docs/ops/SESSION-LOG.md`. The live chat mirror
is `creat.md`.
