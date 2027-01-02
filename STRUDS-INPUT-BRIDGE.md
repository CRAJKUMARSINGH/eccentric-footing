# STRUDS input bridge — native `.std` + OpenSTAAD, DXF is output only

**Finding.** STRUDS does **not** accept DXF. A drawing exported from CAD cannot
be handed to STRUDS to "import the model". The correct bridge is the reverse:
the repo **writes a native STAAD command file** (`.std`), STRUDS opens that, and
DXF is produced only on the way **out**.

## What STRUDS reads vs. writes

| Direction | Format | Role |
| --- | --- | --- |
| **In** | STAAD `.std` command file (SI: `UNIT METER KN`) | the bridge — geometry, members, supports, loads, combos |
| **In** | `RAJAT.bld` (STRUDS binary model) | the native working model |
| **In** | `.fds` / `.cds` (STRUDS binary design data) | footing / column design records |
| **Out** | `DETAILED FOOTING DESIGN.html`, `RAJATFDR.html` | design reports / schedules |
| **Out** | `.dxf`, binder PDFs | drawings — **never** re-imported into STRUDS |

DXF is a delivery format, not an input. Feeding DXF back into STRUDS is not a
supported route.

## The bridge, end to end

```
   repo data ──► generate native .std ──► STAAD.Pro / STRUDS ──► design output
                (staad_generators.py)          │                    │
                                               │                    ├─► HTML schedules
                                               │                    └─► DXF drawings ─► binders
                                               └─ OpenSTAAD preflight / automation
```

### 1. Generate the native `.std`

`src/struds/staad_generators.py` builds STAAD command files parametrically:
shear wall, lift core, staircase, sunshade and slab-from-node-table. Via the CLI:

```powershell
struds gen shear-wall wall_length=4.5 wall_height=3.2 thickness=200 fck=25 --out model.std
```

or through the HTTP API (`POST /staad/generate/<kind>`, `POST /staad/slab`), or
in Python:

```python
from struds.staad_generators import generate_shear_wall
open("model.std", "w").write(generate_shear_wall(4.5, 3.2, 200).text)
```

Each generator emits geometry (`JOINT COORDINATES`, elements, members), material
(`ISOTROPIC CONCRETE`, `STRENGTH FCU`, `E = 5000·√fck`), `SUPPORTS`, load cases
(Dead / Live / Wind) and the IS 875 `LOAD COMB` block.

### 2. Open it in STAAD.Pro / STRUDS

Open the generated `.std`, run the analysis and the concrete design. This is the
step that runs **on the STRUDS machine** — it is a desktop application, not a
library call.

### 3. Automate the desktop when needed

- `src/struds/staad_openstaad.py` — OpenSTAAD preflight / live bridge.
- `run_struds_pipeline.py` — phased desktop automation entry point
  (`python run_struds_pipeline.py --phase 1-6 --execute`). It refuses to run
  against a phase whose model has no geometry and stops after a failed phase.

### 4. Take the design output out

STRUDS writes the report HTML (`DETAILED FOOTING DESIGN.html` is cp1252-encoded;
`RAJATFDR.html` is UTF-8) and drawing exports. Those feed the reports, the
schedules and the binders. DXF and PDF are outputs — they are never sent back
into STRUDS.

### Delegated-run intake JSON

`python tools/lane_entry.py --execute` takes a separate JSON intake file. It is
not the native `.std`, an OCR result, or a generated handoff. The required
fields are `member_schedule.beam_section` and
`member_schedule.column_section`; use only section names verified against the
intended STRUDS model. `project`, `building` and `version` may identify the
model when available. The file may be saved anywhere on the Windows machine;
pass its full path with `--intake`.

The committed `output/STRUDS Five Storey Sandbox Handoff.json` is project
geometry, not a lane intake, because it does not contain `member_schedule`.
There is no committed `intake.json` template with verified member sections, so
do not use test section names or guessed values for a live run.

## Rules

- **Never** plan a STRUDS workflow that begins with "import the DXF". There is no
  such step.
- Units are always SI metres/kilonewtons in the generated `.std`
  (`UNIT METER KN`); convert CAD millimetres before generating.
- Keep the generated `.std` and the STRUDS output side by side — the `.std` is
  the reproducible input, the HTML/DXF is the evidence.

## Related inputs

Generators: `src/struds/staad_generators.py` · OpenSTAAD bridge:
`src/struds/staad_openstaad.py` · Desktop pipeline: `run_struds_pipeline.py` ·
STAAD tutorial: `output/pdf/03 - Bentley STAAD Pro Command File Tutorial.pdf` ·
Slab node schema: `STATEMENTS-GRAMMAR.md` §2.
