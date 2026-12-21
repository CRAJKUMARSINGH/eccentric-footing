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

## WS-1 review pass — closure status (2026-12-19)

WS-1 exit criterion: close or carry every published critical above. The offline
review spine reproduces **NOT OK** (`design-projects/rajat-villa/jinalaya/jinly_review.json`: verdict NOT OK,
deck lint PASS, 9 blocking columns, 284 WARN). Per the independence rule
(`design-projects/rajat-villa/jinalaya/OWNERS.md`, VEN.txt Part G) the `agents/freeze/ws2_geometry` marker
does **not** yet exist, so WS-1 publishes **no new findings** here — this section
only closes or carries the criticals already published.

| ID | Status | Evidence / reason |
|---|---|---|
| F-01 | **Carried** | No seismic (or wind) case in any deck: `jinly3.lint.json` WARN `no-lateral-load-case`; `jinly_review.json` action "Confirm lateral-load applicability (no seismic/wind case exists in the submitted analysis)". `JINLY/04_review/JINLY0.REV.json` F-01 (required `DEFINE 1893 ZONE 0.16 RF 5.0 I 1.5`) still open. Reason: the zone / importance factor (Banswara Zone III, temple `I = 1.5`) is a designer/geotech input WS-1 cannot invent. |
| F-03 | **Carried** | Beam-232 shear (`VY = 146.75 kN`, `tau > tau_c,max`) is recorded only against the **submitted** (rev-0) solver text, `JINLY/04_review/JINLY0.REV.json` F-03. Member 232 is **not** in the current consolidated blocking set (`jinly_review.json` blocking = the 9 columns). Reason: the revised decks have not been re-analysed, so the shear cannot be re-tested offline; needs the STRUDWIN phase-4 run on `jinly3s.bld`. |
| F-05 | **Closed (with evidence)** | Rev-0 finding was "no `DESIGN COLUMN` command" (`JINLY/04_review/JINLY0.REV.json` F-05). Every canonical revision deck now issues it: [jinly0.std:205](file:///e:/Rajkumar/eccentric-footing/design-projects/rajat-villa/jinalaya/jinly0.std#L205), jinly1.std:213, jinly2.std:223, jinly3.std:226 = `DESIGN COLUMN 1 TO 72 96 98 100 102 104 106 108 110 164 165 168 169 212 TO 217` — **90 members**, matching `columns_designed: 90` in `DESIGN_REPORT_01.assessment.json`. Caveat: the STRUDS-dialect variants (`jinly*s.std`) still carry a `DESIGN COLUMN -` placeholder, so coverage is confirmed on re-import. |
| F-08 | **Carried** | Shikhar is still an area/floor load only ([jinly2.std:187](file:///e:/Rajkumar/eccentric-footing/design-projects/rajat-villa/jinalaya/jinly2.std#L187) `_SHIKHAR FLOAD -90 GY`). `JINLY/04_review/JINLY0.REV.json` F-08 and `JINLY1.REV.cli.json` R-EQ-008 (CRITICAL, "area load only" → "geometry with mass and stiffness") remain open. Reason: modelling the drum (mass/stiffness/overturning) is a designer action, not a review-spine output. |
| F-09 | **Carried** | Worst columns J31/J33/J20 at `0.223 f_ck` axial (before lateral), `JINLY/04_review/JINLY0.REV.json` F-09 (required "M25 → M30"). The current consolidated blocking members are the 9 columns `[38,44,53,58,59,63,65,164,165]` from the submitted report's interaction-ratio FAILs. Reason: cleared only by STRUDS re-analysis of the upsized deck; not resolvable offline. |

Freeze gate: `design-projects/rajat-villa/jinalaya/agents/freeze/ws2_geometry` absent → **new findings held**;
the five criticals above are the only entries touched (closed/carried in place).
Reporter: ws1-review.

## G.TXT session handoff (applied this session)

- `revise3.py` written — generates jinly3.std + jinly3s.std.
- jinly3 lint: **PASS** (0 errors). Review status: **NOT OK** (9 fail columns cleared by STRUDS re-analysis only).
- `jinly2s.std` unit bug (KNS → KN) corrected.
- `IMPORT_RUNBOOK.md` updated with jinly3 section.
- `CONVENTIONS.md` updated with revision table and G.TXT session log.
- F-10 published and immediately resolved.
- Remaining live criticals: F-01 (seismic), F-03 (beam 232 shear), F-05 (column coverage), F-08 (shikhar), F-09 (column axial).
- Next step: import jinly3s.std → jinly3s.bld → phases 3-6.

## 2026-12-19 session handoff (Kiro — all four workstreams)

**WS-A (phases 3–6):**
- `design-projects/rajat-villa/jinalaya/jinly_pipeline.py` written — single-command phases 3–6 driver for jinlyNs.bld.
  Pre-flight (dry-run) passes: jinly2s.bld 87,320 B magic OK. Run `python design-projects/rajat-villa/jinalaya/jinly_pipeline.py --execute` on the live desktop when STRUDS is free.
- jinly3s.bld (87,320 B, magic 85 EB D1 3F) already imported (G.TXT session).
  `python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --execute` to drive phases 3–6 on it.

**WS-B (import hardening):**
- `import_jinly.py` rewritten with: instrumented per-run log, two-stage file-open counter,
  Correlate-load-cases handled for both appearances (stateful `handle_correlate()`),
  post-Correlate 60-second settle window, idempotent .bld guard. See IMPORT_RUNBOOK.md.

**WS-C (canonical tree + tracker):**
- Canonical tree confirmed: `src/struds/` (`__layer__ = "canonical"`, v0.1.1).
  `struds-design-automation/src/struds/` is legacy. No merge performed. Recorded in DUE-TASKS.md and CONVENTIONS.md.
- DUE-TASKS.md "Live desktop phases 3–6" entry updated with 2026-12-19 progress notes.

**WS-D (review + derive refresh):**
- jinly3.std (12,351 B) is the foundation-complete deck (START/END FOUNDATION DESIGN).
  Lint: PASS (9 checks all OK; 1 WARN no-lateral, 1 INFO pin-pin-members).
- jinly3s.std generated (14,142 B, byte-identical to jinly2s.std — same content, normalised format).
- jinly3_revision.json, jinly3_compare.json, jinly3.lint.json all written.
- review_runner.py (version 3) pipeline runs clean: NOT OK (9 FAIL columns from submitted report; cleared only by STRUDS re-analysis on jinly3s.bld).
- All jinly test suite green: 10/10 jinalaya_review, 20/20 std_sections, 19/19 qty, 18/18 workflow.

**Remaining open (explicitly parked with reasons):**
- Live phases 3–6 — needs live desktop; jinly2s.bld / jinly3s.bld are ready.
- Canonical jinly3.bld (from jinly3.std canonical deck) — import_jinly.py hardened but needs desktop run.
- F-01/F-03/F-05/F-08/F-09 findings — structural; need designer input.
- Footing phase-5 native export — still incomplete in run_struds_pipeline.py.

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
