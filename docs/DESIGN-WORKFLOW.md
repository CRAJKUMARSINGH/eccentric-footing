# Structural design procedure A-Z

Open **A-Z design workflow** from either application. Use one project ID and a unique revision for each task. Record the responsible designer. The register is shared when the applications run under the same Windows user or use the same STRUDS_WORKFLOW_DB path.

| Task | Required sequence | Starting evidence |
| --- | --- | --- |
| Fresh design | A, B, E through Z | Original brief, survey, drawings, loads and soil information |
| Revision | A, B, D through Z | Frozen prior issue and authorized changes |
| Review + revision | A through Z | Frozen submission and independent findings before edits |

## How to operate the register

1. Open or create a record at /workflow. Keep the baseline unchanged. A prior issue may come from an external archive. Identify it precisely and attach its register at B.
2. Complete the highlighted step. Record the person, finding or decision, reference and evidence file. The attachment limit is 12 MiB. For larger sets use a signed index with archive location, file hashes, dates and run IDs. Retain the originals.
3. Stop on missing data, failed checks, changes or stale evidence. Reopen the earliest affected step with a reason. This preserves history and invalidates downstream decisions. Never treat dry runs, draft calculations or empty receipts as verified analysis. Follow [the desktop runbook](../STRUDS-RUNBOOK.md) for execution and evidence checks.
4. For J through T account for every member. Attach a schedule with mark, storey, solver, input revision, load case, demand, capacity, serviceability, detailing, check outcome, drawing and checker. For an absent group record an exclusion and scope evidence. All groups cannot be excluded.
5. For the built-in RAJAT VILLA binders record E in Flask. For the packaged console paste the exact instructions at G. At Y generate both binders in one app. In the console use the same project and revision, check the instructions and build, then refresh the register.
6. Verify the stored PDFs against the manifest, attach the package review at Y and the signed authorization and transmittal at Z. The revision locks at Z. A new change needs a new revision.

The register stores attachments and binder snapshots in the local SQLite file at ~/.struds/workflow.sqlite3 by default. Protect this file and back it up with the project archive. Names are self-declared. The register checks order, file integrity and recorded decisions. Engineers remain responsible for verifying evidence content, identity, qualifications, signature validity and design adequacy. Standalone calculators, scripts and draft exports do not constitute issue authorization.

## Enforced decisions and handoffs

Open the local [Flask register](http://localhost:5000/workflow) or [packaged console register](http://localhost:8000/workflow).

- **Start and responsibility.** Preserve original inputs. Revisions require a distinct prior issue ID. For an external baseline, archive the files at B. Record exclusions with the brief.
- **Review and change control.** At C an independent reviewer enters unique finding IDs separated by commas or NONE for a documented clean review. Attach findings with severity, owner, member, impact and evidence. At D attach the authorized changes and map their impact on members, loads, drawings and tests. At W record zero open checks and a correction and retest reference for every C finding.
- **Execution.** At G enter the attested desktop run ID. A run belongs to one project and revision. H checks decode, draft and run evidence. U also checks list, design and aggregate evidence. The register rechecks recorded hashes at independent review, binder preparation and issue.
- **Component scope.** At I complete all eleven families J–T. Enter storey-qualified marks or controlled schedule IDs separated by commas. Examples include L02-B5, L03-B5 or BEAM-R2-01. For N/A provide a reason and evidence when that step opens. The app rejects an entirely excluded scope, conflicting decisions, and missing or extra references. The checker must verify the contents of each schedule.
- **Component design.** Record geometry, material, interface forces, service and ultimate cases, calculations, demand, capacity, reinforcement, drawing and check disposition. Use the [member revision rulebook](RCC-MEMBER-REVISION.md), [beam grouping procedure](BEAM-GROUPING.md) and [review sheet](RCC-MEMBER-REVIEW-SHEET.md). Send gaps in STRUDWIN coverage to STAAD. Return reactions to the global model before completing U.
- **When work stops.** Record a blocker with affected marks, responsible person and corrective action. The current step stays open. Supply resolution evidence to proceed. Reopen the earliest affected decision after changes. For example, revised column dimensions require updated stiffness, forces, reactions and footing checks. Return to G, or E or F if the basis or loads changed. The history retains superseded decisions.
- **Issue control.** A checker distinct from the named designer records X. At Y compare both binder snapshots from the same engine with the approved calculations and drawings. At Z record signed authorization and a transmittal for the exact package. Corrections after Z require a new revision. No register action sends files externally.

## Desktop evidence contract

Both applications must see the same output/runs folder. Set STRUDS_RUNS_ROOT to that absolute path for installations outside this repository. Follow the [desktop runbook](../STRUDS-RUNBOOK.md). Preserve real outputs inside the run folder before recording each receipt. Each stage must identify itself and list nonempty evidence files. The aggregate receipt must cover index.html. Missing evidence, empty files, stale receipts, declared failures, unconfirmed runs and declared dry or draft-only work block advancement. Reopen G for older records without run links. Never fabricate or backdate receipts.

The register verifies file integrity and recorded decisions. A named reviewer, a schedule ID and a stored file cannot establish professional qualifications, calculation accuracy or signature validity. A qualified engineer must confirm these before issue.

## Required work and evidence

### A. Commission

Record client brief, project, revision, responsible engineer, disciplines, deliverables and exclusions. Fresh design starts from original inputs.

### B. Freeze sources

Archive dated drawings, survey, soil report, loads and file register. For revisions preserve the exact previous issue, model, calculations and signed change request.

### C. Review the submission

Before editing, independently reproduce the baseline checks. Log each finding with ID, location, severity, evidence, owner and required correction. Record a clean review explicitly.

### D. Define changes

Compare baseline and requested scope. Map each change or finding to affected members, load paths, reactions, foundations, sheets and tests. Record reasons for retaining unaffected work.

### E. Approve design basis

Record applicable standards and editions, occupancy, materials, durability, units, levels, boundary survey, soil pressure convention, founding datum and hazard inputs. Resolve discrepancies with the engineer.

### F. Decode geometry and loads

Reconcile grid, levels, axes, offsets, openings and support marks against drawings. Trace dead, imposed, equipment, earth, water, wind and seismic actions to sources. List service and ultimate combinations.

### G. Draft model

Open an attested run per STRUDS-RUNBOOK.md. Attach decoded inputs, preflight and model comparison. Check connectivity, restraints, releases, stiffness, diaphragms, section orientation, units and load transfer.

### H. Run and verify

Attach live STRUDWIN analysis and RCC design receipts with run ID, model revision and fresh output inventory. Reconcile equilibrium, drift, stability, reactions and governing combinations. Resolve warnings. Dry runs cannot qualify.

### I. Allocate components

List every mark by storey, drawing and supporting member. Compare STRUDWIN coverage to actual results. Assign gaps to STAAD and an engineer. Record exclusions and interfaces. Include all special structures.

### J. Slabs and roofs

Check spans, support conditions, openings, action direction, strips, flexure, shear, punching where applicable, deflection, cracking and reinforcement continuity.

### K. Beams and transfers

Screen compatible storeys, then verify each member independently. Trace the governing concurrent actions and reanalyse changed sections. Check flexure, shear, torsion, deflection, anchorage, support congestion and transfer paths.

### L. Columns and joints

Apply the 4% project steel ceiling or any stricter limit. Check actual bar areas and concurrent actions independently. Verify effective lengths, slenderness, second-order effects, axial and biaxial interaction, joint forces, confinement, laps and continuity to foundations.

### M. Shear walls and cores

Confirm wall marks with a reviewer before extracting actions. Check axes, mesh, axial force, interaction, shear, coupling beams, openings, boundary zones and base transfer.

### N. Lift shaft and pit

Use supplier reactions and clearances. Check machine supports, guide forces, walls, pit slab, earth and water actions, uplift and waterproofing details.

### O. Stairs and landings

Confirm flight geometry, waist and finishes, support model, landing reactions, bending, shear, deflection, anchorage and frame interaction.

### P. Lintels

Schedule each opening, supported masonry and concentrated loads. Check bearing, bending, shear, deflection and end development.

### Q. Sunshades and balconies

Verify cantilever projection, parapets, finishes, drainage, load reversal, shear, deflection, top steel and anchorage into the supporting member.

### R. Plinth and tie beams

Check wall loads, span and soil support assumptions, differential movement, tie forces, flexure, shear and joint detailing.

### S. Special structures

List tanks, retaining walls, ramps, equipment supports and remaining items. Check governing operating and construction cases, uplift, stability, crack control and interfaces as applicable.

### T. Foundations and straps

Map support reactions to plot limits. Compare isolated, strap, combined, raft or pile options. Check net/gross basis, self-weight, eccentric contact, settlement, sliding, uplift, bending, one-way shear, reduced edge/corner punching, bearing and development. Design straps and connections explicitly.

### U. Reconcile the whole model

Return changed sections, masses and reactions to the global model. Repeat affected analysis and design until consistent. Attach final STRUDWIN and STAAD evidence, receipts, run status and aggregate index. Resolve all omissions.

### V. Coordinate details

Audit native drawings for every component. Supplement omitted or inaccurate views. For every eccentric footing attach one A4 sheet per mark with 15 mm clear margins, plan, both sections, elevation and reinforcement. Reconcile bar counts, clear cover, spacing, layer order, development, straps and levels with the checked design.

For every component compare native views with the approved geometry, governing design records and reinforcement schedule. Record missing, distorted or contradictory details in the drawing register. Draft supplemental views for each gap and identify which native views they supersede. Keep unresolved items on hold.

**Permanent eccentric footing rule.** Use the supplementary tool at `/drafting/eccentric` for every eccentric footing in fresh designs, revisions and review plus revision. Use the Flask button for RAJAT VILLA working records or import checked millimetre records in either app. Confirm project, revision and marks. Use one A4 page per footing with 15 mm clear margins on all four sides. Print at 100 percent and measure the 20 mm check line.

1. Verify the actual offset column in plan, sections A-A and B-B through the column and front elevation. Reconcile both signed offsets and all four projections with the grid, property limits and survey.
2. Count both sets of bottom bars in plan and section. X bars run along X and are distributed across Y. Verify diameter, clear cover, longitudinal bars and cut bars. The review drafter assumes X below Y. Confirm layer order and both effective depths. Resolve every difference between scheduled pitch and the equal pitch drawn between bar centres at clear cover. Retain the checked calculation and schedule references.
3. Coordinate bends, anchorage, laps, starter bars, any required top steel, strap reinforcement, connections, levels and bar bending schedules separately. The flat-pad tool cannot establish those details. Sloped or stepped pads require a separate checked detail.
4. At V record the drawing register reference and disposition of all gaps. Enter eccentric marks in page order and attach the combined supplementary PDF. Enter NONE only when the scope contains no eccentric footing. Retain the editable DXFs, individual PDFs and input JSON with the revision. A successful format check does not establish engineering adequacy.

### W. Close findings

Attach check register with zero unresolved items. For revisions include before/after comparisons, affected checks and superseded sheets. For review + revision link every finding to correction and retest.

### X. Independent check

A different engineer verifies governing cases, model, calculations, constructability and closure. Attach signed check record. Binder preparation may now begin.

### Y. Verify binder package

Compare generated Binder A calculations and Binder B drawings and schedules to checked drafts. Attach the package manifest with filenames, hashes and review record. Resolve mismatches before signing.

### Z. Record signed issue

Attach engineer-signed issue authorization and transmittal for this exact package. Archive sources, evidence, issue register, superseded copies and project-objective update. Start a new revision for subsequent changes.
