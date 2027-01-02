# Tutorial — design an eccentric pad footing

**Goal.** Proportion and verify one rectangular RCC pad footing under a service
axial load plus a biaxial moment, and get a full IS 456 / IS 1904 verdict set
(bearing, contact, one-way shear, punching, flexure, development) — including the
boundary (`edge_x` / `edge_y` / `corner`) positions where the pad crosses the
plot line and the column sits at the pad edge.

**Engine.** `src/struds/components/eccentric_footing.py`, exposed through the
public API in `src/struds/api/`. It is pure Python and offline: no STRUDS, STAAD
or network is needed.

This is the flagship component, so it is the pilot tutorial for the set. Every
command and every number below was run on this repository.

## Before you start

Run from the repository root. The engine lives under `src/`, and a bare `import
struds` can resolve to the packaged copy under `struds-design-automation/`
instead, so put `src/` first on the path:

```powershell
$env:PYTHONPATH='src'      # Windows PowerShell
```

```bash
export PYTHONPATH=src      # macOS / Linux
```

`pip install -e .` also works and is the cleaner option once you have done it.

## Quick start — one command

```powershell
python -m struds.cli component eccentric_footing P_kN=1079.369 Mx_kNm=35.684 `
    col_x_mm=230 col_y_mm=450 net_sbc_kpa=250 df_mm=750
```

That is FG9 from the RAJAT VILLA schedule: 1079.369 kN service axial, 35.684 kN·m
service moment, a 230 × 450 mm column, 250 kN/m² **net** SBC at 750 mm founding
depth. The command prints the full result as JSON. Abridged here (the real output
also carries every `mesh` and `checks` key):

```json
{
  "type": "pad_footing",
  "geometry": {
    "length_mm": 2000.0, "width_mm": 2450.0, "depth_mm": 625.0,
    "col_x_mm": 230, "col_y_mm": 450, "d_mm": 569,
    "position": "center", "outer_overhang_mm": 50.0,
    "overhang_mm": {"x_left": 885, "x_right": 885, "y_bot": 1000, "y_top": 1000}
  },
  "loads": {
    "P_kN": 1079.369, "Mx_kNm": 35.684, "My_kNm": 0.0,
    "self_weight_kN": 102.77, "P_total_kN": 1182.14,
    "ex_mm": 0, "ey_mm": 30, "kern_m": 0.074, "mode": "full_contact"
  },
  "checks": {
    "bearing_ok": true, "qmax_kpa": 259.1, "qmin_kpa": 223.4,
    "sbc_gross_kpa": 263.5, "contact_fraction": 1.0, "contact_ok": true,
    "punch_ok": true, "punch_tv": 0.715, "punch_tau_all": 1.25,
    "oneway_y_ok": true, "flexure_y_ok": true, "dev_ok": true,
    "col_bearing_sig_mpa": 15.64, "col_bearing_all_mpa": 22.5
  },
  "feasible": true, "governing": null
}
```

The engine starts from a 2000 × 2000 × 600 mm pad and grows it in 50 mm plan /
25 mm depth steps until every check passes. Here it settles at 2000 × 2450 ×
625 mm with a full-contact trapezoidal pressure (q_max 259.1 kPa against the
263.5 kPa gross capacity) and `feasible: true`.

## Reading the result

| Field | Meaning |
| --- | --- |
| `geometry.*_mm` | Final pad plan, depth and effective depth `d_mm` |
| `geometry.overhang_mm` | Cantilever projection of the pad past the column face, all four sides |
| `loads.self_weight_kN` | Pad + soil overburden the engine added to the axial load |
| `loads.ex_mm` / `ey_mm` | Resultant eccentricity about each axis |
| `loads.kern_m` | Kern limit; `mode` is `full_contact` or `partial_contact` |
| `checks.bearing_ok` | `q_max ≤ SBC` **gross** (`sbc_gross_kpa` = net + overburden) |
| `checks.contact_ok` | Contact fraction ≥ 2/3 (IS 1904:2021 Cl 15) |
| `checks.punch_ok` | Punching at the `d/2` perimeter |
| `checks.oneway_*_ok` | One-way shear in each direction |
| `checks.flexure_*_ok` | Flexure past `Mu,lim` falls back to doubly reinforced |
| `checks.dev_ok` | Anchorage of the bottom steel from the column face |
| `feasible` | `true` only when all of the above pass |

Any failed check carries its own `*_ok` flag and the numeric demand and limit,
so a downstream report can quote the ratio rather than re-derive it.

## Boundary pads — `edge_x`, `edge_y`, `corner`

A boundary footing puts the overhang on the constrained side(s): the boundary
overhang is the cover only, so the column is genuinely eccentric about the pad
centroid and bearing has to carry it. Try FG9 as an edge pad:

```powershell
python -m struds.cli component eccentric_footing P_kN=1079.369 Mx_kNm=35.684 `
    col_x_mm=230 col_y_mm=450 net_sbc_kpa=250 df_mm=750 position=edge_x
```

It fails, and the message is the design story:

```text
struds.errors.CodeViolation: bearing_ok: bearing_ok at every cap
(6000 mm plan, 750 mm depth — capped by founding depth): qmax 2813.4 > SBC 263.5 kPa
```

The pad cannot grow the overhang it needs, because the cover-only overhang pins
the compressed strip and the founding depth caps the depth at 750 mm. A single
eccentric pad is acceptable only when **all three** of these hold:

1. Eccentricity inside the kern — `e ≤ L/6` (trapezoidal pressure, no uplift).
2. Peak pressure inside SBC — `q_max = (P/A)(1 + 6e/L) ≤ SBC`.
3. Contact fraction ≥ 2/3 of the base area.

When one fails, or the plot boundary prevents growing the pad into the kern, the
answer is not a bigger isolated pad — it is a **strap** or **combined** footing
that transfers the out-of-balance moment to a stiffer neighbour:

```powershell
python -m struds.cli component strap_footing
python -m struds.cli component combined_footing
```

Both are covered by their own tutorials (see **Related**). The geometry of the
strap decision, with real spans and moments, is in
[the strap-beam analysis](../tutorial_16_strap_analysis.md).

## Verify a stated geometry (check)

`design` grows a pad; `check` gives a single-pass verdict on one you already
have. This is the path for proof-checking an existing drawing. In Python:

```python
from struds.components.eccentric_footing import check

r = check(P_kN=1079.369, Mx_kNm=35.684, col_x_mm=230, col_y_mm=450,
          length_mm=2000, width_mm=2450, depth_mm=625,
          net_sbc_kpa=250, df_mm=750)
print(r["feasible"], r["checks"]["qmax_kpa"], r["checks"]["punch_ok"])
```

```text
True 259.1 True
```

`check` never resizes: it reports the verdict on exactly the geometry you hand
it, which is what a proof check needs.

## From Python — the typed API

The supported surface is `struds.api`, with frozen `DesignRequest` /
`DesignResult` objects (see [API.md](../API.md)):

```python
from struds.api import design
from struds.api.types import ColumnStub, Constraints, DesignRequest, Loads, Soil

req = DesignRequest(
    column=ColumnStub(bx=230.0, by=450.0),
    loads=Loads(N=1079.369, Mx=35.684),
    soil=Soil(sbc_kpa=250.0),                      # net SBC, kPa
    constraints=Constraints(max_iterations=200),
    start_L=2000.0, start_B=2000.0, start_D=600.0,  # optional seed
)
res = design(req)
print(res.L, res.B, res.D)          # 2000.0 2450.0 625.0
print(res.rebar.bar_suggestion)     # T12@147 along B, T12@119 along L
```

Two things to know:

- **Seed the start geometry** (`start_L/B/D`) if you want the same answer the
  CLI gives. Left out, the engine seeds a small pad
  (`max(4 × column, 1200 mm)`) and grows from there, which converges to a
  different (larger) plan.
- **Raise `Constraints.max_iterations`.** Its default of 40 is too small for a
  footing of this size; the CLI works because it leaves the budget unset and
  lets the engine size it. Use 200.

## Whole-project batch — RAJAT VILLA

To design every boundary footing in the project in one pass and write the
reports under `design-projects/rajat-villa/output/FOOTING DESIGN/`:

```powershell
python scripts/generate_edge_footing_designs.py
```

That script owns the project sizing (cover-only overhang, compact near-square
pads, self-weight in the pressure equilibrium) and the FG → position map, which
comes from `project_basis.FG_POSITION`, not from hard-coded values.

## Parameter reference (`design` / `check`)

| Parameter | Default | Meaning |
| --- | --- | --- |
| `P_kN` | required | Service axial load at the column base, kN |
| `Mx_kNm`, `My_kNm` | `0.0` | Service biaxial moments, kN·m |
| `col_x_mm`, `col_y_mm` | `230`, `300` | Column section, mm |
| `length_mm`, `width_mm`, `depth_mm` | `2000`, `2000`, `600` | Starting pad, mm |
| `net_sbc_kpa` *or* `sbc_gross_kpa` | — | Supply exactly one; the rest is derived |
| `df_mm` | `750` | Founding depth; also the depth ceiling |
| `fck`, `fy` | `25`, `415` | Concrete / steel grades, MPa |
| `cover_mm`, `bar_dia` | `50`, `12` | Cover and trial bar, mm |
| `position` | `center` | `center` / `edge_x` / `edge_y` / `corner` |
| `outer_overhang_mm` | derived | Boundary overhang; defaults from the bearing requirement |
| `held` | `False` | Strap-held pad: drop placement eccentricity from the bearing solve |
| `iterate`, `max_iterations` | `True`, `None` | Growth switch and pass budget |
| `max_dimension_mm`, `max_depth_mm` | `6000`, `2000` | Hard caps on the search |

Other keywords (`gamma_*`, `pcc_*`, `patch_*`) are in the module docstring.

## Where the rules live

- Contact and pressure: ADR [0002](../adr/0002-partial-contact-solver.md)
- Growth algorithm: ADR [0003](../adr/0003-growth-algorithm.md)
- Public API freeze: ADR [0006](../adr/0006-public-api.md) and
  [API-POLICY](../audit/API-POLICY.md)
- Finding codes (`F101`, `F104`, …): [FINDINGS.md](../FINDINGS.md)
- Prose and link conventions: [STYLE.md](../STYLE.md)

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `No module named 'struds.api'` | `struds` resolved to the packaged copy | Put `src/` first: `$env:PYTHONPATH='src'`, or `pip install -e .` |
| `design_typed() got an unexpected keyword argument 'P_kN'` | Called `struds.api.design` with kwargs | Build a `DesignRequest`, or use `struds.components.eccentric_footing.design` |
| `CodeViolation: … at every cap` | Bearing will not close within depth/plan caps | Use `edge_*`/`corner` deliberately, or move to strap / combined |
| Typed `design` raises but the CLI passes | `Constraints.max_iterations` default (40) too low | Set `Constraints(max_iterations=200)` |

## Related

- Strap beam, worked end to end: [TUTORIAL-16](../../TUTORIAL-16.md)
- Design API index: [API.md](../API.md)
- Onboarding and repo map: [ONBOARDING.md](../ONBOARDING.md)
