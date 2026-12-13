# auto-struct deploy pack

RAJAT VILLA — despatchable lift + staircase design records, schedules and
black-and-white A4-landscape drawing PDFs (plus the source to reproduce them).

## Contents

### code
- `code/design_pdf.py`
- `code/lift_design.py`
- `code/lift_drafting.py`
- `code/make_pack.py`
- `code/pyproject.toml`
- `code/src/struds/__init__.py`
- `code/src/struds/cli.py`
- `code/src/struds/components/__init__.py`
- `code/src/struds/components/eccentric_footing.py`
- `code/src/struds/components/is456.py`
- `code/src/struds/components/liftwell.py`
- `code/src/struds/components/shear_wall.py`
- `code/src/struds/components/staircase.py`
- `code/src/struds/components/two_column.py`
- `code/src/struds/db/__init__.py`
- `code/src/struds/db/models.py`
- `code/src/struds/grammar/__init__.py`
- `code/src/struds/ir.py`
- `code/src/struds/parser.py`
- `code/src/struds/staad_generators.py`
- `code/src/struds/staad_openstaad.py`
- `code/staircase_design.py`

### documents
- `5-WEEK-PLAN.md`
- `BINDER-SPEC.md`
- `COMPONENT-ADDITION.md`
- `DEPLOY-NETLIFY.md`
- `DUE-TASKS.md`
- `STATEMENTS-GRAMMAR.md`
- `STRUDS-INPUT-BRIDGE.md`
- `TUTORIAL-16.md`
- `netlify.toml`

### lift
- `lift/RAJAT_VILLA_LIFT.dxf`
- `lift/RAJAT_VILLA_LIFT_DESIGN.json`
- `lift/RAJAT_VILLA_LIFT_DRAWINGS.pdf`
- `lift/RAJAT_VILLA_LIFT_SCHEDULE.csv`
- `lift/RAJAT_VILLA_LIFT_SKETCH.html`

### project
- `project/project_basis.json`

### site
- `site/_headers`

### staircase
- `staircase/STAIR-1_DESIGN.json`
- `staircase/STAIR-1_DRAWINGS.pdf`
- `staircase/STAIR-1_SCHEDULE.csv`
- `staircase/STAIR-2_DESIGN.json`
- `staircase/STAIR-2_DRAWINGS.pdf`
- `staircase/STAIR-2_SCHEDULE.csv`
- `staircase/STAIR-3_DESIGN.json`
- `staircase/STAIR-3_DRAWINGS.pdf`
- `staircase/STAIR-3_SCHEDULE.csv`

### starter
- `starter/__init__.py`
- `starter/excel_nodes.py`
- `starter/statements_grammar.py`
- `starter/strap_detect.py`
- `starter/struds_std.py`

## Reproduce

```
pip install -e .
python make_pack.py --extract
```

Each `*_DRAWINGS.pdf` is A4 landscape and monochrome; each folder also ships
the JSON design record and CSV schedule. NOT construction documents — a
qualified structural engineer's sign-off is required.
