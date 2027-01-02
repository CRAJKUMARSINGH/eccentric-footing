# Tutorial — design a plinth tie beam

**Goal.** Design a plinth beam that carries the wall above it and ties the
footings together: wall plus self weight, flexure, shear and deflection, plus the
buried-exposure cover check.

**Engine.** `src/struds/components/plinth_beam.py`, exposed as
`python -m struds.cli component plinth_beam`. Pure Python and offline.

## Before you start

You need the span, the section, the wall height and thickness above, and the
masonry type. Defaults are a 3000 mm span, a 230 x 450 mm beam and 2700 mm of
230 mm masonry. The cover default is the buried-exposure value.

## Quick start — one command

```powershell
$env:PYTHONPATH='src'
python -m struds.cli component plinth_beam
```

Real output:

```json
{
  "type": "plinth_beam",
  "geometry": {
    "span_mm": 3000.0, "b_mm": 230.0, "D_mm": 450.0, "d_mm": 404.0,
    "wall_height_mm": 2700.0
  },
  "loads": {
    "wall_kNm": 12.42, "self_kNm": 2.587, "live_kNm": 0.0,
    "service_kNm": 15.008, "ultimate_kNm": 22.511
  },
  "actions": {"Mu_kNm": 16.88, "Vu_kN": 33.77, "Mu_lim_kNm": 129.48},
  "main_steel": {"dia_mm": 12.0, "n": 2, "spacing_mm": 150.0, "provided_mm2": 226.0},
  "Ast_required_mm2": 118.0,
  "Ast_min_mm2": 190.0,
  "checks": {
    "width_ok": true, "depth_ok": true, "cover_ok": true,
    "shear_tv": 0.363, "shear_tc": 0.355, "shear_tc_max": 3.1, "shear_ok": true,
    "stirrups_required": true, "deflection_ok": true,
    "span_depth_basic": 26.0, "span_depth_actual": 7.4,
    "doubly_reinforced": false, "flexure_error": null
  },
  "feasible": true
}
```

Note the shear line: `shear_tv` (0.363) is just above `shear_tc` (0.355), so the
design is `shear_ok` overall but `stirrups_required` is `true`. The link steel
carries the excess above the concrete capacity.

## Reading the result

| Field | Meaning |
| --- | --- |
| `loads.wall_kNm` | Wall load per metre: density x thickness x wall height |
| `loads.self_kNm` | Beam self weight per metre |
| `checks.cover_ok` | Buried-exposure cover check |
| `checks.shear_ok` vs `stirrups_required` | Below `tc_max`, but links needed above `tc` |
| `checks.span_depth_actual` | `span / d`; basic limit 26 for continuous, here simply supported |

## Common changes

| Parameter | Default | Effect |
| --- | --- | --- |
| `span_mm` | `3000` | Longer span raises `Mu` with the square |
| `b_mm`, `D_mm` | `230`, `450` | Section; more depth lowers flexure and shear stress |
| `wall_height_mm` | `2700` | Wall load height |
| `wall_thickness_mm` | `230` | Wall thickness |
| `live_kNm` | `0.0` | Any imposed load on the beam |

A heavier wall raises both flexure and shear:

```powershell
python -m struds.cli component plinth_beam wall_height_mm=3300
```

## Desktop-only — plinth as a tie in the model

**Desktop-only.** The plinth also ties footings and resists differential
movement; where it participates in the frame, model it and run it on the
STRUDS/STAAD desktop. Follow [the desktop runbook](../../STRUDS-RUNBOOK.md). Not
run here.

## Related

- Foundations below it: [eccentric-footing](eccentric-footing.md)
- Register step R (plinth and tie beams): [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
