# Tutorial — design an RCC staircase

**Goal.** Proportion a dog-legged RCC staircase (waist slab, steps, landings) and
get the flight and landing flexure, shear and deflection checks in one call. The
engine deepens the waist until both `Mu <= Mu,lim` and the span/depth limit pass.

**Engine.** `src/struds/components/staircase.py`, exposed as
`python -m struds.cli component staircase`. Pure Python and offline.

## Before you start

You need the floor-to-floor height, the riser and tread you want, the flight
width and the live load. Defaults match a typical residential/office flight
(3.30 m, 150 mm riser, 300 mm tread, 1.20 m wide, 3.0 kN/m² live).

## Quick start — one command

```powershell
$env:PYTHONPATH='src'
python -m struds.cli component staircase
```

Real output:

```json
{
  "type": "dog-legged",
  "geometry": {
    "floor_to_floor_mm": 3300.0, "total_risers": 22, "risers_per_flight": 11,
    "treads_per_flight": 10, "rise_mm": 150.0, "tread_mm": 300.0,
    "going_mm": 3000.0, "flight_width_mm": 1200.0, "waist_mm": 150.0,
    "landing_thk_mm": 150.0, "incline_deg": 26.57
  },
  "loads": {
    "waist_sw": 4.19, "step_sw": 1.88, "finish": 0.6, "dl": 6.67,
    "ll": 3.0, "service_kNm2": 9.67, "ultimate_kNm2": 14.5
  },
  "flight": {
    "L_eff_mm": 3124.0, "d_mm": 124.0, "Mu_kNm": 17.69, "Ast_req_mm2": 419.0,
    "main": {"dia_mm": 12.0, "n": 6, "spacing_mm": 192.0, "provided_mm2": 679.0},
    "pt_main": 0.548,
    "dist": {"dia_mm": 8.0, "n": 4, "spacing_mm": 320.0, "provided_mm2": 201.0},
    "Vu_kN": 22.65, "tau_v": 0.183, "tau_c": 0.505
  },
  "checks": {
    "ergonomic_2R+T": 600.0, "ergonomic_ok": true,
    "flight_Mu": 17.69, "flight_Mu_lim": 53.03, "flight_flexure_ok": true,
    "flight_span_depth": 25.19, "flight_span_depth_ok": true,
    "flight_shear_tv": 0.183, "flight_shear_tc": 0.505, "flight_shear_ok": true
  },
  "feasible": true
}
```

The 3.30 m floor divides into 22 risers at 150 mm; each flight has 11 risers and
10 treads. The waist settles at 150 mm, and every check passes.

## Reading the result

| Field | Meaning |
| --- | --- |
| `geometry.total_risers` | Riser count; forced even so the two flights match |
| `geometry.going_mm` | Horizontal run of one flight, `treads x tread` |
| `geometry.incline_deg` | Flight angle, `atan2(rise, tread)` |
| `loads.service_kNm2` / `ultimate_kNm2` | Load per m² of horizontal projection |
| `flight.main` | Main bars in the waist (bottom) |
| `flight.dist` | Distribution bars |
| `checks.ergonomic_2R+T` | `2 x riser + tread`; 600-640 is the comfortable band |
| `checks.flight_span_depth` | `L/d`, must be <= the applicable limit |

## Common changes

| Parameter | Default | Effect |
| --- | --- | --- |
| `floor_to_floor_m` | `3.30` | Sets the riser count (rounded to an even number) |
| `riser_mm`, `tread_mm` | `150`, `300` | Step geometry; drives the ergonomic check |
| `flight_width_m` | `1.20` | Width used for load take-down |
| `waist_mm` | `150` | Starting waist; the engine increases it in 25 mm steps if needed |
| `live_kNm2`, `finish_kNm2` | `3.0`, `0.6` | Imposed and finish load |
| `main_dia`, `dist_dia` | `12`, `8` | Trial bar diameters |

Example: a tighter flight with a 160 mm riser:

```powershell
python -m struds.cli component staircase riser_mm=160
```

## Desktop-only — build the flight in the model

**Desktop-only.** For the global model, build the staircase as its own run and
return the landing reactions to the frame. Follow
[the desktop runbook](../../STRUDS-RUNBOOK.md). Not run here.

## Related

- Plinth and lintel sizing below: [plinth-beam](plinth-beam.md), [lintel](lintel.md)
- Register step O (stairs and landings): [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
