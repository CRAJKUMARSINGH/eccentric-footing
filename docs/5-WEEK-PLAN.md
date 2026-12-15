# Five-week plan — strap-beam capability

**Scope.** STRUDS supplies a footing plan or section but **not** the selected
strap beams in plan/sections. This plan builds the strap-beam capability — the
repo-owned supplement that draws the strap links STRUDS omits — from native
STRUDS inputs and checked reactions, with DXF as the drawing output.

Systems are **not** interchangeable: two isolated pads joined by a strap is a
different system from a bearing strip or a combined footing, and each needs its
own model and drawing rules. A corner column can be offset on two axes, and a
single horizontal strap in plan does not by itself resolve the perpendicular
eccentricity — treat the two offsets and their load paths as separate inputs.

The first regression uses a single 3 m × 4 m hall repeated over ten loaded
levels, four column positions and two pairs of pads. All foundation geometry is
illustrative; no ten-storey result may be inferred from the pad sizes.

## Week 1 — Kickoff (actionable immediately)

- [ ] **Reproduce the native export and register the expected views.** In a
  copied STRUDS job record the installed version, selected footing type, exact
  settings and commands, assigned strap IDs, and the available analysis and
  design result records; export the native plan, elevation and sections.
- [ ] **Add a DXF audit that reports model-space evidence on explicitly mapped
  layers.** A missing mapping yields **unverified**. A native drawing omission
  requires *verified presence* of the strap in a design result **and** *verified
  absence* in the corresponding view; if the design result itself is missing,
  record a design-data gap.
- [x] **Ground-floor sheet repetition for floors 2..10** (repo-side): generate
  the repeated storey sheets from one ground-floor source instead of hand-copying
  ten times. (`project_intake.py` `REPEAT` rows; covered by
  `tests/test_statement_diagnostics.py::test_ground_floor_template_exports_ten_levels`.)
- **Acceptance.** A reviewer can reproduce the tested selection and distinguish
  missing design data, missing drawing geometry and incomplete evidence.

## Week 2 — Validate and import the foundation geometry

- [ ] Define a versioned input record for pad bounds, column footprints and
  signed offsets, strap endpoints, width/depth, top and soffit levels, survey
  datum, source model, drawing revision and review state.
- [ ] Resolve column-to-pad references and validate units, plan orientation,
  support fit, separate pad boundaries, beam overlap with both connections and
  section-plane intersections. Extend the starter to vertical and skewed straps
  and mixed pad levels; keep explicit errors for unsupported geometry.
- [ ] Import the verified RAJAT geometry only after checking the plot-to-grid
  offsets and the founding-level datum. Preserve the original export as evidence.
- **Acceptance.** Valid horizontal, vertical and skewed layouts pass; unknown
  marks, disconnected straps, overlapping pads and invalid section cuts are
  rejected.

## Week 3 — Produce supplemental plan and sections

- [ ] Export a separate millimetre DXF with both pads and columns, strap plan
  outlines, longitudinal sections and transverse sections for the starter
  geometry.
- [ ] Add true section references, dimensions, eccentricity annotations,
  consistent level ticks, editable CAD layers and a view-sized preview.
- [ ] Show reinforcement and anchorage only when tied to verified design records
  with bar marks; show a drawing gap when required design data is not yet
  supplied.
- **Acceptance.** Independent measurements from the three DXF views reproduce
  the same strap width, depth, top, soffit and column offsets as the source.

## Week 4 — Verify analysis and connect it to drawings

- [ ] Obtain the ten-floor frame reactions by controlling service and ultimate
  load combinations; preserve signed forces, moments, axes and units per support.
  Validate equilibrium and compare to an independent reference case.
- [ ] Define the intended strap soil-contact and stiffness assumptions. Check
  both eccentricity directions, bearing/contact, settlement, strap flexure,
  shear and torsion as applicable, pad checks and reinforcement development with
  the responsible engineer. Compare supported analysis outputs to an independent
  benchmark before presenting design values.
- [ ] Propagate the verified calculation revision and supported member results
  into every drawing view and block stale associations.
- **Acceptance.** Analysis records, strap geometry and drawings trace to one
  revision; training checks and verified design results carry explicit statuses.

## Week 5 — Integrate with RAJAT review and archive

- [ ] Add the native export audit and supplemental views to the review workflow.
  Bundle the original DXF, reviewed mapping, discrepancy report, supplemental
  DXF and verified calculation references with separate provenance.
- [ ] Verify missing-view, unknown-layer, mixed-revision and no-design-result
  cases; check per-view geometry in CAD and regenerate against a fixed fixture.
- [ ] Use RAJAT's verified surveyed offsets, founding datum and validated
  controlling combinations before generating any construction issue. Require
  engineering review of the complete footing and strap system.
- **Acceptance.** A reviewer can trace a flagged missing strap view to the
  original export and verify the supplemental geometry against the approved
  inputs without altering the original.

## Starter commands

Run from the repository root with the collections extra installed.

```powershell
$sample = 'struds-design-automation/examples/Strap Footing Benchmark'
python scripts/strap_footing_draft.py "$sample/Geometry.json" draft "$sample/Supplemental Strap Draft.dxf"
python scripts/strap_footing_draft.py "$sample/Geometry.json" audit path-to-export.dxf --mapping path-to-reviewed-mapping.json
python scripts/strap_drafting_demo.py --out output/strap-drafting-demo
```

A reviewed mapping has the shape
`{"SB1":{"PLAN":["plan-layer"],"LONG":["long-section-layer"],"CROSS":["cross-section-layer"]}}`.
Use layers verified to represent the specific member and view; the starter checks
drawing evidence on declared model-space layers and does not treat general-purpose
layers or nested geometry as strap proof.

## Tracking

- [x] Week 1 — synthetic ten-floor / four-pad geometry and DXF audit scaffold.
- [ ] Week 1 — native export reproduction + layer mapping.
- [ ] Week 2 — versioned input record + validation.
- [ ] Week 3 — supplemental plan/sections with references and dimensions.
- [ ] Week 4 — reaction verification and closed-loop drawing revision.
- [ ] Week 5 — RAJAT review integration and archive.

See also `docs/strap-footing-five-week-plan.md` (systems) and
`docs/strap-drafting-five-week-plan.md` (drafting workflow).
