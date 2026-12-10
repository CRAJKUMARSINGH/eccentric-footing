# Five-week implementation plan for eccentric-pad strap drawings

## Scope

Add a repo-owned supplement for cases where STRUDS supplies a footing plan or section without the selected strap beams. Use native STRUDS inputs and checked reactions for future model work. Use DXF as drawing output. Keep RAJAT VILLA construction issue on hold under its existing project basis.

| Week | Work | Acceptance evidence |
| --- | --- | --- |
| 1 | Build a synthetic 3 × 4 m hall repeated over ten floors. Place four column footprints at corresponding pad corners. Explicitly select two strap links between isolated pads. Draft the foundation plan and longitudinal and transverse sections from sample geometry. Define an evidence checklist for native STRUDS exports. | DXF reopens in millimetres. Ten levels, four pads, four columns, two plan straps and both section types for each strap are independently checked. A missing export is reported as unverified. |
| 2 | Record the installed STRUDS version and design settings. Run the test configuration in a disposable native model. Capture footing schedule, plan and sections. Compare every selected strap ID and endpoint with the three view types. Record present, missing, unreadable or unavailable per view. | Reproducible evidence archive records the native view and export used for each finding. Test a control with a known visible beam. |
| 3 | Define explicit pad, column and strap geometry records with provenance. Map verified RAJAT IDs, centre lines, surveyed offsets, footing limits and elevations. Validate coincident endpoints, footprints, pad overlap and attachment geometry before drafting. | Round-trip imported coordinates and dimensions against source records. Refuse project-specific drafting if required geometry or links are unresolved. |
| 4 | Add plan, longitudinal and transverse sheets to the draft drawing workflow. Show strap marks, pad marks, dimensions, elevations and section references. Represent any non-bearing clearance only when supported by the reviewed design inputs. | Verify sheet and schedule consistency, CAD editability and legibility. Compare sample outputs against reviewed source geometry. |
| 5 | Add regression cases for missing views, mirrored and biaxial corner cases, invalid topology and changes to inputs. Wire drafting into separate review output with provenance and approval status. Verify analysis and detailing inputs before any issue. | Repeatable test and review package with diagnostics. Maintain construction hold for unresolved RAJAT survey, datum, reactions or system verification. |

## Native output evidence

For each selected strap, record the two pad IDs, column IDs and the native detail setting used. Inspect the on-screen plan and section first, then the corresponding export. Check for a marked strap between the expected pads in plan, continuity and levels in the longitudinal section, and a marked width/depth view in the transverse section. Keep an unavailable export distinct from an export inspected and found to omit the strap. A repo-authored view supplements native evidence and cannot establish what the native application exported.

## Week 1 prototype

Run from the repository root with the existing collections extra installed.

```powershell
python strap_drafting_demo.py --out output/strap-drafting-demo
```

The geometry and elevations are synthetic. The four-column support grid measures 3,000 × 4,000 mm centre to centre. Ten hall levels use synthetic 3,000 mm spacing. The two links are explicit drafting selections. Sample dimensions carry no checks for soil pressure, load transfer, reinforcement, anchorage or construction. The native capability remains unverified until the Week 2 run.
