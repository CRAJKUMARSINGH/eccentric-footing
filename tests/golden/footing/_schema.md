# Footing golden fixture schema

Each `rajat_fgNN.json` under this directory pins one RAJAT VILLA footing-group
case against the public `struds.api` surface.

```
{
  "id": "FG<n>" or "FG<n>_FG<m>",      # footing group(s) this row speaks for
  "description": "<why this case exists>",
  "request": {                          # exactly the DesignRequest fields
    "column":    {"bx", "by", "cover_mm"},
    "loads":     {"N", "Mx", "My"},
    "soil":      {"sbc_kpa", "gamma_soil"},
    "material":  {"fck", "fy"},
    "constraints": {"position", "outer_overhang_mm",
                    "max_depth_mm", "max_plan_mm", "max_iterations"}
  },
  "expected": {
    "L", "B", "D",                       # final pad geometry (mm)
    "q_max_kpa", "q_min_kpa",
    "contact_fraction", "status",         # ContactStatus member name
    "single_pad_ok", "strap_recommended",
    "tolerance": {"L_mm", "B_mm", "D_mm", "q_kpa"}
  }
}
```

A boundary edge/corner case that a single isolated pad cannot close is pinned
as `"expected": {"raises": "CodeViolation", "governing_field": "<check id>"}`;
the raised exception must carry that field and a `.result` attempt.

Rules:
- Every RAJAT footing group FG1..FG10 has exactly one fixture row that pins its
  outcome. Shared column groups may be covered by a twin-pair id (`FG1_FG3`);
  when a twin-pair row exists, an explicit single-group twin row (FG3, FG5,
  FG10) may additionally pin that group's own identity with its own request.
- Numbers come from the engine via `python -m tools.seed_goldens --write`,
  then a human reads the diff (see `docs/audit/GOLDEN-POLICY.md`).
- Tolerances are those of `docs/TOLERANCE.md` sections 1 and 2.
