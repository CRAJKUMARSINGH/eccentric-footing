# Tutorial — design an RCC lintel

**Goal.** Design an RCC lintel over an opening: the triangular equivalent wall
load, self weight, bearing, flexure, shear and deflection, with the end-bearing
stress on the masonry. The load height is capped at the clear span, so a tall
wall above the opening does not overstate the load.

**Engine.** `src/struds/components/lintel.py`, exposed as
`python -m struds.cli component lintel`. Pure Python and offline.

## Before you start

You need the clear opening, the bearing length, the wall height above the opening
and the masonry type. Defaults are a 1200 mm opening, 230 mm bearing, 2700 mm of
230 mm masonry above, and a 230 x 230 mm lintel.

## Quick start — one command

```powershell
$env:PYTHONPATH='src'
python -m struds.cli component lintel
```

Real output:

```json
{
  "type": "lintel",
  "geometry": {
    "clear_span_mm": 1200.0, "effective_span_mm": 1430.0, "bearing_mm": 230.0,
    "b_mm": 230.0, "D_mm": 230.0, "d_mm": 194.0,
    "wall_height_above_mm": 2700.0, "load_height_used_mm": 1200.0
  },
  "loads": {
    "masonry_kNm": 5.52, "self_kNm": 1.323, "live_kNm": 0.0,
    "service_kNm": 6.843, "ultimate_kNm": 10.264
  },
  "actions": {"Mu_kNm": 2.62, "Vu_kN": 7.34, "Mu_lim_kNm": 29.86},
  "main_steel": {"dia_mm": 12.0, "n": 2, "spacing_mm": 170.0, "provided_mm2": 226.0},
  "Ast_required_mm2": 38.0,
  "Ast_min_mm2": 91.0,
  "stirrups": "2-legged 8 mm @ 200 c/c (nominal)",
  "checks": {
    "depth_ok": true, "bearing_ok": true,
    "bearing_stress": 0.139, "bearing_stress_ok": true, "cover_ok": true,
    "shear_tv": 0.164, "shear_tc": 0.492, "shear_tc_max": 3.1, "shear_ok": true,
    "stirrups_required": false, "deflection_ok": true,
    "span_depth_basic": 20.0, "span_depth_actual": 7.4,
    "doubly_reinforced": false, "flexure_error": null
  },
  "feasible": true
}
```

`effective_span_mm` is `clear + bearing` (bearing-to-bearing, Cl 22.2), and
`load_height_used_mm` is the clear span, not the full 2700 mm wall. The required
steel (38 mm²) is below the minimum (91 mm²), so two T12 are provided and only
nominal stirrups are needed.

## Reading the result

| Field | Meaning |
| --- | --- |
| `geometry.effective_span_mm` | `clear_span + bearing` |
| `geometry.load_height_used_mm` | Wall height used for load, capped at clear span |
| `loads.masonry_kNm` | Equivalent wall load over that height |
| `checks.bearing_stress` | End-bearing stress on the masonry (MPa) |
| `checks.stirrups_required` | `false` means nominal links suffice |
| `checks.span_depth_actual` | `effective span / d`; basic limit is 20 for a simply supported span |

## Common changes

| Parameter | Default | Effect |
| --- | --- | --- |
| `clear_span_mm` | `1200` | The opening width |
| `bearing_mm` | `230` | End bearing; also sets the effective span |
| `wall_height_above_mm` | `2700` | Load height, capped at the clear span |
| `D_mm`, `b_mm` | `230`, `230` | Lintel section |
| `masonry_density_kNm3` | `20.0` | Masonry unit weight |
| `bar_dia` | `12` | Trial bar |

A wide opening:

```powershell
python -m struds.cli component lintel clear_span_mm=2400 D_mm=300
```

## Desktop-only — lintel in the model

**Desktop-only.** In a framed building the lintel is often designed with its
supporting masonry and the frame. Build and run it on the STRUDS/STAAD desktop
when the load path is not simply supported. Not run here.

## Related

- Plinth beam for tie action: [plinth-beam](plinth-beam.md)
- Register step P (lintels): [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
