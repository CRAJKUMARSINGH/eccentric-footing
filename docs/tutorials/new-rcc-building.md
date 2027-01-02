# Tutorial — design a new RCC building

**Goal.** Take a small, human-editable building *brief* and turn it into a full
preliminary RCC package: the frame model deck, beam/column/slab schedules, a
preliminary foundation schedule, an optional GA drawing set, and a calculation
report. This is the fastest way to go from "a 5-storey 2x5-bay frame" to a model
to feed the desktop solver.

**Engine.** Pure Python and offline. The driver is
`scripts/generate_building_design.py`; it wires the root modules `building.py`
(brief to model spec to deck), `loads.py`, `foundation.py`, `schedules.py`,
`report.py` and `drawings.py`. No STRUDS, STAAD or network is needed for this
step.

## Before you start

You need one Python dict, the *brief*: a regular RCC frame described by its grid,
storeys and two member sizes. Nothing is case-specific in the driver, so the
same command works for any regular building.

Run from the repository root. If you omit `--brief`, the built-in
TASK-01 brief (a 2-bay by 5-bay, 5-storey frame) is used.

## Quick start — one command

```powershell
python scripts/generate_building_design.py --outdir out/tutorial_building
```

It prints a summary of everything it wrote:

```json
{
  "deck": "out\\tutorial_building\\02_model\\task01.std",
  "model": {
    "joints": 60,
    "members": 115,
    "supports": 10
  },
  "footings": 10,
  "footings_ok": 10,
  "beams": 65,
  "columns": 1,
  "slabs": 4,
  "report": "out\\tutorial_building\\08_report\\report.md",
  "drawings": {
    "dir": "out\\tutorial_building\\07_drawings",
    "files": [
      "out\\tutorial_building\\07_drawings\\ga_frame_plan.dxf",
      "out\\tutorial_building\\07_drawings\\foundation_plan.dxf",
      "out\\tutorial_building\\07_drawings\\foundation_section_F11.dxf"
    ],
    "count": 3
  }
}
```

The brief's 2x5 grid with 5 storeys becomes 60 joints, 115 members and 10 fixed
supports. Ten tributary footings are sized and all ten pass. The deck is ready to
import.

## What it writes

| Folder | Contents |
| --- | --- |
| `02_model/<name>.std` | Deterministic STAAD/STRUDS deck (structure + loads + seismic + wind) |
| `04_design/` | `beams.csv`, `columns.csv`, `slabs.csv`, `schedules.md` |
| `05_foundation/` | `footings.csv`, `footings.md` (preliminary pad sizes) |
| `07_drawings/` | GA frame plan, foundation plan and a footing section, as DXF |
| `08_report/` | `report.md` and the HTML calculation report |

The report is the human deliverable: it carries the load table, the member
schedules and the foundation schedule in one place.

## The brief

The brief is a small JSON file. The built-in default is:

```json
{
  "name": "task01", "unit": "METER KN", "input_width": 79,
  "material": "CONCRETE",
  "grid_x": [0.0, 4.089],
  "grid_z": [0.0, 3.050, 5.490, 8.080, 12.190],
  "base_y": 0.0, "storey_height": 3.0, "storeys": 5,
  "column": {"yd": 0.30, "zd": 0.60},
  "beam": {"yd": 0.45, "zd": 0.30},
  "support_type": "FIXED"
}
```

| Field | Meaning |
| --- | --- |
| `name` | Project id; names the deck and the report |
| `grid_x`, `grid_z` | Grid coordinates in metres (x across, z along) |
| `base_y` | Support level |
| `storey_height`, `storeys` | Uniform storey height and count |
| `levels` | Optional explicit level list; wins over `base_y`/`storeys` |
| `column`, `beam` | Section `yd` (depth) and `zd` (width) in metres |
| `support_type` | `FIXED` or `PINNED` |
| `property_line` | `true` puts boundary columns on the plot line, so footings become `edge_x`/`edge_z`/`corner` |

Member layout is deterministic, level-major: columns at every grid point for
every storey, then beams at every floor and roof level in both directions.

Write the brief to a file and pass it:

```powershell
python scripts/generate_building_design.py --brief my_brief.json --outdir out/my_building
```

## Use the real reactions, not the estimate

By default the foundation schedule is sized from **tributary-area estimates**:
each column carries its share of slab, finish, partition, live load and a 20%
wall allowance, plus column self-weight. That is fine for a first pass.

For a real design, analyse the deck first, then feed the resolved service
reactions back in:

```powershell
python scripts/generate_building_design.py --brief my_brief.json `
    --reactions jan.json --outdir out/my_building
```

`jan.json` is `{"rows": [{"mark", "l", "b", "p", "mx", "mz", "position"}]}`:
one row per column with its service axial load and moments. When you supply it,
the footings are sized from the analysis output instead of the estimate. This is
the reconcile step (register U) done in code.

## Desktop-only — build and run the model

These steps need Windows and the solver; they were not run here.

**Desktop-only.** Import `02_model/<name>.std` into STRUDWIN, build the model, and
run the live RCC analysis and design pass. That produces the true member forces
and reactions that replace the tributary estimate above. Follow
[the desktop runbook](../../STRUDS-RUNBOOK.md) for the attested run, receipts and
staleness checks. A dry run never counts as a design.

**Desktop-only.** Any component STRUDWIN does not cover goes to STAAD. List the
gaps, design them there, and return the reactions to the global model before the
final reconcile.

## Browser alternative

`GET /new-building` on the Flask app (port 5000) runs the same brief through a
form and shows the summary block. Use it when you do not want to hand-write JSON.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `drawings.error` in the summary | `ezdxf` not installed | The DXF step is optional; `pip install ezdxf` to enable it. The rest of the run is unaffected. |
| Footing sizes look small | Tributary estimate, not analysis | Analyse the deck, then re-run with `--reactions` |
| `--outdir` missing | It is required | Add `--outdir out/<name>` |

## Related

- Component-level design: [eccentric-footing](eccentric-footing.md), [staircase](staircase.md)
- Revising the result: [revision](revision.md)
- Proof-checking a result: [proof-check](proof-check.md)
- Design register: [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
