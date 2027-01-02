# Tutorial — design a rectangular shear wall

**Goal.** Design a rectangular RCC shear-wall panel (IS 456 Cl 32): minimum web
reinforcement both ways, in-plane flexure steel toward the boundary, and the
in-plane shear check. The engine also reports whether boundary elements are
required from the axial stress.

**Engine.** `src/struds/components/shear_wall.py`, exposed as
`python -m struds.cli component shear_wall`. Pure Python and offline.

## Before you start

You need the wall thickness, length and height, and the design actions: axial
`Pu`, in-plane moment `Mu` and in-plane shear `Vu`. The defaults are a 200 x 1800
x 3300 mm panel with zero actions, which exercises the minimum-reinforcement
path.

## Quick start — one command

```powershell
$env:PYTHONPATH='src'
python -m struds.cli component shear_wall
```

Real output:

```json
{
  "type": "shear_wall",
  "geometry": {
    "thickness_mm": 200.0, "length_mm": 1800.0, "height_mm": 3300.0,
    "Ag_mm2": 360000.0, "d_eff_mm": 1440.0
  },
  "actions": {"Pu_kN": 0.0, "Mu_kNm": 0.0, "Vu_kN": 0.0},
  "web_vertical": {"dia_mm": 10.0, "n": 10, "spacing_mm": 194.4, "provided_mm2": 785.0},
  "web_horizontal": {"dia_mm": 10.0, "n": 18, "spacing_mm": 191.2, "provided_mm2": 1414.0},
  "Ast_flexure_mm2": 0.0,
  "Ast_vert_total_mm2": 432.0,
  "checks": {
    "thickness_ok": true, "min_ratio_ok": true,
    "shear_stress_tv": 0.0, "shear_tc": 0.338, "shear_tc_max": 3.1, "shear_ok": true,
    "axial_stress": 0.0, "boundary_elements_required": false
  },
  "feasible": true
}
```

With no actions, the design is the minimum: 0.12% of `Ag` in each direction
(`MIN_RATIO = 0.0012`), spread over two faces, at 200 mm maximum spacing. The
effective depth is `0.8 x length` (Cl 32.2.1).

## Reading the result

| Field | Meaning |
| --- | --- |
| `geometry.Ag_mm2` | Gross section, `thickness x length` |
| `geometry.d_eff_mm` | Effective depth, `0.8 x length` |
| `web_vertical` / `web_horizontal` | Web steel each way, two faces |
| `Ast_flexure_mm2` | Extra vertical steel for in-plane flexure at the boundary |
| `Ast_vert_total_mm2` | Governing vertical steel, `max(min, flexure)` |
| `checks.shear_stress_tv` | `Vu / (t x d_eff)` |
| `checks.shear_tc` / `shear_tc_max` | Concrete shear capacity and Table 20 ceiling |
| `checks.boundary_elements_required` | `true` when `axial_stress > 0.2 x fck` |

## Apply real actions

Give the wall its design actions from the analysis:

```powershell
python -m struds.cli component shear_wall thickness_mm=200 wall_length_mm=1800 `
    wall_height_mm=3300 Pu_kN=800 Mu_kNm=450 Vu_kN=250
```

Larger `Pu` raises the axial stress and can switch boundary elements on; larger
`Mu` adds boundary flexure steel; larger `Vu` drives `shear_stress_tv`.

| Parameter | Default | Meaning |
| --- | --- | --- |
| `thickness_mm` | `200` | Wall thickness; floor check `thickness_ok` |
| `wall_length_mm` | `1800` | In-plane length |
| `wall_height_mm` | `3300` | Storey height |
| `Pu_kN`, `Mu_kNm`, `Vu_kN` | `0` | Design actions |
| `cover_mm`, `bar_dia` | `25`, `10` | Cover and trial bar |

## Desktop-only — design the core in the frame

**Desktop-only.** In a real building the wall actions come from the global
analysis and the wall is part of a core, so openings, coupling beams and base
transfer need the full model. Build and run it on the STRUDS/STAAD desktop and
follow [the desktop runbook](../../STRUDS-RUNBOOK.md). Not run here.

## Related

- Lift shaft walls reuse this engine: [lift](lift.md)
- Register step M (shear walls and cores): [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
