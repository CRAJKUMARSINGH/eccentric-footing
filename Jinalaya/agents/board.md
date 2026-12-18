# agents/board.md — coordination board (VEN.txt Part G)

Live claims, handoffs and the published critical list. Append-only; the integrator
prunes expired claims.

## Published criticals — must not be discovered late (VEN.txt, publish F-01/F-03/F-05/F-08/F-09)

These change the work of every agent on the job.

| ID | Severity | Rule | One line |
|---|---|---|---|
| F-01 | CRITICAL | R-EQ-001 | No seismic load case. Banswara Zone III (Z=0.16, confirm vs 2016 map) but cases are DL/LL only; temple needs `I = 1.5`. |
| F-03 | CRITICAL | R-RCC-001 | Beam 232 fails in shear; solver text *"Nominal shear force exceeds tauc_max limit"*. 2-leg 8φ @ 135 does not satisfy the section. |
| F-05 | CRITICAL | R-COL-001 | Column design coverage incomplete against the full vertical set (see review for the exact member list). |
| F-08 | CRITICAL | R-EQ-008 | Shikhar exists only as `_SHIKHAR FLOAD -90 GY`. No stiffness, height, wind, overturning or drum-bearing check. |
| F-09 | CRITICAL | R-RCC-003 | Worst columns sit at/past the axial limit before lateral load: J31 ≈ 2005 kN on 600×600 ≈ 0.223 f_ck. |
| F-10 | RESOLVED | R-FDN-001 | **Foundation design block was missing through jinly2.** `START FOUNDATION DESIGN` added in jinly3 (G.TXT session). BEARING 174 kPa = lower-bound; replace with geotech SBC before construction issue. |

## G.TXT session handoff (applied this session)

- `revise3.py` written — generates jinly3.std + jinly3s.std.
- jinly3 lint: **PASS** (0 errors). Review status: **NOT OK** (9 fail columns cleared by STRUDS re-analysis only).
- `jinly2s.std` unit bug (KNS → KN) corrected.
- `IMPORT_RUNBOOK.md` updated with jinly3 section.
- `CONVENTIONS.md` updated with revision table and G.TXT session log.
- F-10 published and immediately resolved.
- Remaining live criticals: F-01 (seismic), F-03 (beam 232 shear), F-05 (column coverage), F-08 (shikhar), F-09 (column axial).
- Next step: import jinly3s.std → jinly3s.bld → phases 3-6.

## Claims

_None live._ New claims go to `agents/claims/<path-slug>.<agent>.claim` (YAML,
see VEN.txt G.2). Expired TTL -> reclaimable.

## Freeze markers

- `agents/freeze/ws2_geometry` — WS-2 geometry frozen. WS-1 may not publish
  findings before it exists (independence rule).
- `agents/freeze/bld_map_v1` — a human has confirmed the field map; the writer
  pins to it and refuses any other map.

## Handoffs

None. A handoff is complete only when the receiver acks here (VEN.txt G.5).
