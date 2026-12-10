# Five-week implementation plan — corner pads and strap drawings

## Scope

Use two separate isolated pads connected by a strap beam as the first supported
foundation system. A continuous bearing strip or a combined footing is a
different system and needs its own model and drawing rules. A corner column
can be offset on two axes. A single horizontal strap in plan does not by itself
resolve the perpendicular eccentricity. Treat the two offsets and their load
paths as separate engineering inputs.

The first regression uses a single 3 m × 4 m hall repeated on ten loaded levels,
four column positions and two pairs of pads. The outer-column footprints are
near pad corners. All foundation geometry is illustrative. No ten-storey
analysis results may be inferred from the pad sizes.

## Week 1 — Reproduce the native export and register expected views

- [x] Save independent training geometry with stable pad, column and strap IDs.
- [x] Add a DXF audit that reports model-space evidence on explicitly mapped
  layers. A missing mapping yields unverified.
- [ ] In a copied STRUDS job, record the installed version, selected footing type,
  exact settings and commands, assigned strap IDs, and the available analysis
  and design result records. Export the native plan, elevation and sections.
- [ ] Review layers, block references, and paper-space viewports and record a
  view-to-member mapping. Capture a minimal anonymized DXF reproduction and
  associated report evidence. A native drawing omission requires verified
  presence of the strap in a design result and verified absence in the
  corresponding view. If the design result itself is missing, record a
  design-data gap. If the export route or mapping is unknown, report unverified.
- **Acceptance.** A reviewer can reproduce the tested selection and distinguish
  missing design data, missing drawing geometry, and incomplete evidence.

## Week 2 — Validate and import the foundation geometry

- [ ] Define a versioned input record for pad bounds, column footprints and
  signed offsets, strap endpoints, width and depth, top and soffit levels,
  survey datum, source model, drawing revision and review state.
- [ ] Resolve column-to-pad references and validate units, plan orientation,
  support fit, separate pad boundaries, beam overlap with both connections and
  section plane intersections. Extend the starter to vertical and skewed
  straps and mixed pad levels. Keep explicit errors for unsupported geometry.
- [ ] Import the verified RAJAT geometry only after checking the plot-to-grid
  offsets and founding-level datum. Preserve the original export as evidence.
- **Acceptance.** Test valid horizontal, vertical and skewed layouts and reject
  unknown marks, disconnected straps, overlapping isolated pads and invalid
  section cuts.

## Week 3 — Produce supplemental plan and sections

- [x] Export a separate millimetre DXF with both pads and columns, strap plan
  outlines, longitudinal sections and transverse sections for the starter
  geometry.
- [ ] Add true section references, dimensions, eccentricity annotations,
  consistent level ticks, editable CAD layers and a view-sized preview.
- [ ] Show reinforcement and anchorage only when tied to verified design
  records with bar marks. Show a drawing gap when required design data has
  yet to be supplied.
- **Acceptance.** Independent measurements from the three DXF views reproduce
  the same strap width, depth, top, soffit and column offsets as the source.

## Week 4 — Verify analysis and connect it to drawings

- [ ] Obtain the ten-floor frame reactions by controlling service and ultimate
  load combination. Preserve signed forces, moments, axes and units for each
  support. Validate equilibrium and compare to an independent reference case.
- [ ] Define the intended strap soil-contact and stiffness assumptions. Check
  both eccentricity directions, bearing/contact, settlements, strap flexure,
  shear and torsion as applicable, pad checks and reinforcement development
  with the responsible engineer. Compare supported analysis outputs to an
  independent benchmark before presenting design values.
- [ ] Propagate the verified calculation revision and supported member results
  into every drawing view and block stale associations.
- **Acceptance.** Analysis records, strap geometry and drawings trace to one
  revision. Training checks and verified design results have explicit statuses.

## Week 5 — Integrate with RAJAT review and archive

- [ ] Add the native export audit and supplemental views to the review workflow.
  Bundle the original DXF, reviewed mapping, discrepancy report, supplemental
  DXF and verified calculation references with separate provenance.
- [ ] Verify missing-view, unknown-layer, mixed-revision, and no-design-result
  cases. Check per-view geometry in CAD and regenerate against a fixed fixture.
- [ ] Use RAJAT's verified surveyed offsets, founding datum and validated
  controlling combinations before generating any construction issue. Require
  engineering review of the complete footing and strap system.
- **Acceptance.** A reviewer can trace a flagged missing strap view to the
  original export and verify the supplemental geometry against the approved
  inputs without altering the original.

## Starter commands

Run from the repository root with ezdxf installed.

```powershell
$sample = 'struds-design-automation/examples/Strap Footing Benchmark'
python strap_footing_draft.py "$sample/Geometry.json" draft "$sample/Supplemental Strap Draft.dxf"
python strap_footing_draft.py "$sample/Geometry.json" audit path-to-export.dxf --mapping path-to-reviewed-mapping.json
```

A reviewed mapping has the shape
`{"SB1":{"PLAN":["plan-layer"],"LONG":["long-section-layer"],"CROSS":["cross-section-layer"]}}`.
Use layers whose geometry was verified to represent the specific member and
view. The starter checks drawing evidence on declared model-space layers.
It does not interpret general-purpose layers or nested geometry as strap proof.
