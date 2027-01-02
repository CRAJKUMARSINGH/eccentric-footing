# Tutorial — design a sunshade (chhajja)

**Goal.** Design a cantilever RCC sunshade as a 1 m wide strip: bottom (top-face)
steel for the cantilever moment, shear and deflection checks, and a reminder to
check the supporting beam for the shade's torsion.

**Engine.** `src/struds/components/sunshade.py`, exposed as
`python -m struds.cli component sunshade`. Pure Python and offline.

## Before you start

You need the projection (cantilever length), the band length and the slab
thickness. Defaults are a 750 mm projection, 1200 mm band and 150 mm thickness
with a 1.5 kN/m² finish and 0.75 kN/m² live load.

## Quick start — one command

```powershell
$env:PYTHONPATH='src'
python -m struds.cli component sunshade
```

Real output:

```json
{
  "type": "sunshade",
  "geometry": {
    "projection_mm": 750.0, "band_length_mm": 1200.0, "thickness_mm": 150.0,
    "d_mm": 125.0, "design_strip_mm": 1000.0
  },
  "loads": {
    "self_kNm2": 3.75, "finish_kNm2": 1.5, "live_kNm2": 0.75, "ultimate_kNm2": 9.0
  },
  "actions": {"Mu_kNm_per_m": 2.53, "Vu_kN_per_m": 6.75, "Mu_lim_kNm_per_m": 53.89},
  "main_steel": {"dia_mm": 10.0, "n": 8, "spacing_mm": 137.1, "provided_mm2": 628.0},
  "Ast_required_mm2": 57.0,
  "Ast_min_mm2": 180.0,
  "checks": {
    "thickness_ok": true, "cover_ok": true,
    "shear_tv": 0.054, "shear_tc_max": 3.1, "shear_ok": true,
    "deflection_ok": true, "span_depth_basic": 7.0, "span_depth_actual": 6.0,
    "doubly_reinforced": false, "flexure_error": null,
    "beam_torsion_note": "check the supporting floor beam for the shade torsion"
  },
  "feasible": true
}
```

The required steel (57 mm²) is below the slab minimum (180 mm²), so the minimum
governs and the design carries T10 at 137 mm.

## Reading the result

| Field | Meaning |
| --- | --- |
| `geometry.projection_mm` | Cantilever length |
| `geometry.design_strip_mm` | Analysis strip width (1000 mm) |
| `actions.Mu_kNm_per_m` | `w_u x projection² / 2` per metre |
| `actions.Vu_kN_per_m` | `w_u x projection` per metre |
| `Ast_required_mm2` vs `Ast_min_mm2` | The larger governs the provided steel |
| `checks.deflection_ok` | Cantilever span/depth (basic 7 for a cantilever) |
| `checks.beam_torsion_note` | The supporting beam must be checked for torsion |

The `beam_torsion_note` is not optional: a cantilever shade puts a torsion into
the supporting beam, and the shade design does not cover it.

## Common changes

| Parameter | Default | Effect |
| --- | --- | --- |
| `projection_mm` | `750` | Longer projection raises `Mu` with the square of length |
| `band_length_mm` | `1200` | Band length along the wall |
| `thickness_mm` | `150` | More depth lowers `Mu` demand and helps deflection |
| `finish_kNm2`, `live_kNm2` | `1.5`, `0.75` | Working loads |
| `bar_dia` | `10` | Trial bar |

The equivalent STAAD shell/series model can also be generated:

```powershell
python -m struds.cli gen sunshade band_length=1200 projection=750 thickness=150 `
    column_spacing=3000 column_size=230 beam_width=230 beam_depth=450 stub_height=300
```

That writes a `STAAD SPACE` deck for the shade and its supporting stub, which is
handy when the shade must be analysed with its beam.

## Desktop-only — analyse the shade with its frame

**Desktop-only.** When the shade and its supporting beam must be analysed
together, import the generated deck and run it on the STRUDS/STAAD desktop.
Follow [the desktop runbook](../../STRUDS-RUNBOOK.md). Not run here.

## Related

- Lintel below the shade: [lintel](lintel.md)
- Register step Q (sunshades and balconies): [DESIGN-WORKFLOW.md](../DESIGN-WORKFLOW.md)
