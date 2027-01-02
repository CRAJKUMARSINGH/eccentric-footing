# Tutorial — design an RCC lift well

**Goal.** Design an RCC lift shaft: the walls as shear panels under the machine
and guide loads, plus the pit base slab. The engine couples the wall design
(reusing the shear-wall engine) with the base-slab flexure and span/depth checks.

**Engine.** `src/struds/components/liftwell.py`, exposed as
`python -m struds.cli component lift_well`. The root module `lift_design.py`
holds the project take-down and `lift_drafting.py` the sketch; the Flask app
serves the sketch at `/lift`. Pure Python and offline.

## Before you start

You need the shaft clear size, the wall thickness, the number of levels and the
lift equipment weights (rated load, car, counterweight, machine). Defaults are an
1800 x 1800 mm shaft, 200 mm walls, two levels at 3300 mm, and a 544 kg lift.

## Quick start — one command

```powershell
$env:PYTHONPATH='src'
python -m struds.cli component lift_well
```

Real output (abridged to the key blocks):

```json
{
  "type": "lift_well",
  "geometry": {
    "clear_x_mm": 1800.0, "clear_y_mm": 1800.0, "wall_mm": 200.0,
    "levels": 2, "floor_height_mm": 3300.0, "total_height_mm": 6600,
    "pit_depth_mm": 1500.0, "base_thickness_mm": 250.0, "perimeter_m": 8.0
  },
  "loads": {
    "wall_self_weight_kN": 264.0, "equipment_kN": 26.43, "P_service_kN": 290.43,
    "Pu_wall_kN": 108.91, "V_base_kN": 29.04, "Mu_wall_kNm": 23.96
  },
  "wall": {
    "geometry": {"thickness_mm": 200.0, "length_mm": 2000.0, "height_mm": 6600.0},
    "web_vertical": {"dia_mm": 10.0, "n": 11, "spacing_mm": 195.0, "provided_mm2": 864.0},
    "web_horizontal": {"dia_mm": 10.0, "n": 34, "spacing_mm": 198.5, "provided_mm2": 2670.0},
    "checks": {
      "thickness_ok": true, "min_ratio_ok": true, "shear_ok": true,
      "axial_stress": 0.272, "boundary_elements_required": false
    },
    "feasible": true
  },
  "base_slab": {
    "span_mm": 2000, "d_mm": 220, "Mu_kNm": 8.78, "Ast_req_mm2": 300.0,
    "mesh": {"dia_mm": 10.0, "n": 6, "spacing_mm": 190.0, "provided_mm2": 471.0}
  },
  "checks": {
    "wall_thickness_ok": true, "wall_shear_ok": true, "wall_boundary_elements": false,
    "base_flexure_ok": true, "base_span_depth": 9.09, "base_span_depth_ok": true
  },
  "feasible": true
}
```

The equipment load (26.43 kN) is small next to the wall self weight (264 kN);
the axial stress (0.272 MPa) stays below the boundary-element threshold, so no
boundary elements are required. The pit base is a 250 mm slab with a T10 mesh.

## Reading the result

| Field | Meaning |
| --- | --- |
| `geometry.total_height_mm` | `levels x floor_height` |
| `geometry.perimeter_m` | Shaft perimeter used for the wall take-down |
| `loads.equipment_kN` | Combined machine plus lift load, factored by `lift_factor` |
| `loads.V_base_kN` | Seismic base shear from `seismic_coeff` |
| `wall.checks.axial_stress` | Walked-back from `P_wall` over the wall area |
| `wall.checks.boundary_elements_required` | `true` when axial stress exceeds `0.2 x fck` |
| `base_slab.span_mm` | Pit slab span (shaft clear size) |

## Common changes

| Parameter | Default | Meaning |
| --- | --- | --- |
| `clear_x_mm`, `clear_y_mm` | `1800`, `1800` | Shaft clear size |
| `wall_mm` | `200` | Wall thickness; must meet the shear-wall minimum |
| `levels`, `floor_height_mm` | `2`, `3300` | Shaft height |
| `rated_load_kg`, `car_kg`, `counterweight_kg`, `machine_kg` | various | Equipment take-down |
| `pit_depth_mm`, `base_thickness_mm` | `1500`, `250` | Pit geometry |
| `seismic_coeff` | `0.10` | Base-shear coefficient |
| `lift_factor` | `1.5` | Equipment load factor |

A four-level shaft:

```powershell
python -m struds.cli component lift_well levels=4
```

## The sketch

The Flask app serves the project lift sketch at `GET /lift`, produced by
`lift_design.py` and `lift_drafting.py`. It shows the shaft in plan and elevation
with the pit, for a project record.

## Desktop-only — the lift in the frame

**Desktop-only.** The guide rails, machine supports and openings need the full
model; build and run the shaft with its frame on the STRUDS/STAAD desktop when it
is not freestanding. Follow [the desktop runbook](../../STRUDS-RUNBOOK.md). Not
run here.

## Related

- The wall engine it reuses: [shear-wall](shear-wall.md)
- Register step N (lift shaft and pit): [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
