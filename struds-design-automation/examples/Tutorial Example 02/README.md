# Tutorial Example 02

Seven-storey institutional training and office building, G + 6. This is a separate assumed project. The planning drawings provide the starting geometry for a coordinated structural model.

## Planning basis

- Each floor has 25 labelled planning spaces, arranged five by five. Each nominal space is 6,000 × 6,000 mm before wall and core allowances. The drawing includes separate nominal 2,400 mm circulation bands.
- Two separated enclosed stair zones, a passenger lift, a service lift and a lift lobby occur on every floor. Toilet, riser and service rooms stack. Stair and shaft boundaries are layout reservations. Stair flights, doors, walls, ventilation and egress distances need architectural and fire coordination.
- Ground floor uses reception, admissions, auditorium and building services. Upper floors use training rooms, project halls, offices and meeting rooms. The assumed floor-to-floor height is 3.30 m.
- The DXFs are editable architectural planning drawings in millimetres. They contain neither structural member dimensions nor reinforcement.

## Design coverage to carry into STRUDS and STAAD

| Package | Model and drawing requirements |
| --- | --- |
| Gravity floor system | Slab panels by floor and bay, edge and interior beams, opening and trimmer beams, slab drops or thickening where selected, beam and slab reinforcement |
| Vertical and lateral system | Columns, lift and stair core or shear walls, coupling beams, diaphragms and collectors, floor drifts, torsion, load combinations and force envelopes |
| Stair and lift system | Stair flights, landings, landing beams, lift pit and pit walls, support reactions, lift equipment beam and supplier loads |
| Foundation and substructure | Individual, eccentric, combined or raft options as appropriate, grade and strap beams, plinth beams, pedestals, retaining walls and settlement/bearing checks |
| Secondary structures | Roof equipment and tank supports, parapets, canopy and entrance framing, service openings, pipe and shaft edge trim |
| Drawing issue | Per-floor framing and slab layouts, member schedules, sections, junction details, reinforcement and BBS, DXF source inventory and indexed vector plots |

The STRUDWIN installation includes STRUDS and its analysis executable. No Bentley STAAD.Pro installation was found in the checked locations. No STAAD run, STRUDS design results, or construction sheets are supplied with this architectural draft. Load inputs, component geometry, lateral system and design output still need to be built and verified.

Run `python "struds-design-automation/examples/Tutorial Example 02/draft_program.py"` from the repository root with the `collections` extra installed to regenerate the DXFs.

## Verma PDF intake exercise

The Verma office drawing exercise uses a supplied architectural PDF with the first floor on the left and ground floor on the right. The exercise files are under [Verma PDF Intake](Verma%20PDF%20Intake/). The original PDF is needed to repeat intake.

1. Open Drawing intake from the STRUDS app home page and upload the Verma PDF.
2. Paste the statements for either floor and preview page 1. Each file crops one plan and uses the 25 ft (7,620 mm) reference span from the same sheet.
3. Review the inferred centre lines and the provisional slab, lift, shaft and stair outlines against the source. Apply any corrections in the statements.
4. Export the millimetre DXF. The two saved review overlays illustrate the expected result.

The isolated Flask test client exercised upload, preview, column correction, invalid calibration and DXF download. Each DXF passed its CAD audit and has 9 column candidates, 6 centre lines, 1 slab outline and 3 opening reservations. The slab extents and the stair, lift and shaft interfaces need architectural confirmation before structural modelling.

## Verma structural layout draft

See the [user instruction record](user-instructions.md) and [draft design and framing schedule](Verma%20Draft%20Design/Draft%20Design.md). The Verma Draft Design folder includes editable ground and first floor coordination DXFs.

For native STRUDS model setup, use the [coordinate handoff](Verma%20Draft%20Design/STRUDS%20Geometry%20Handoff.json). The DXFs are CAD review drawings.
