# Jinalaya — STRUDS .std → .bld import runbook

## Files
- `jinly0.std` — submitted design (as-found), STRUDS-ready: starts with
  `STAAD SPACE JINLY`, joints +3 m in Y (first-quadrant rule; supports land at
  y=0), `UNIT METER KN` everywhere, `PRINT ANALYSIS RESULTS` before FINISH.
- `jinly1.std` — revision 1: 9 FAIL columns upsized (~13–18 % linear).
- `jinalaya.py` — versioning + `struds_ready()` + `revise_from_assessment()`.
- `design_review.py` — verdict/compare/stage_bld reports (other agent).
- `import_jinly.py` — automated import driver (this doc's procedure).
- `ocr/*.json` — RapidOCR text harvested from the 10 drawing PDFs
  (~2 800 lines; drawings are vector, no text layer — OCR on 200 dpi renders).

## Verdict on submitted design: **NOT OK**
9 columns IR > 1.0 (members 38, 44, 53, 58, 59, 63, 65, 164, 165);
218 beams cover 25 mm < 30 mm screen; 66 columns steel 0.37 % < 0.8 % min.
`jinly1.std` is the drafted correction.

## Import procedure (what import_jinly.py automates)
1. strudwin.exe → STARTUP → **FNEW** (id 2153) → Project Name `JINLY` → OK (1000)
2. 'Skeleton' floor dialog → **Close** (id 1)  *(floors can be added later)*
3. Main window → `WM_COMMAND 40365` = File > Import > STAAD.Pro (*.std)
4. 'Deleting old building' / 'No floors are generated' info dialogs → OK (id 2)
5. 'Building File Open' (filetype 'STAAD.Pro File (*.std)') → set Edit id 1152
   to the .std path (pywinauto `set_edit_text` — WM_SETTEXT does NOT stick) → Open (id 1)
6. 'Correlate STAAD to STRUDS Load Cases':
   - ListBoxes by control id: **1246 = Available (STAAD)**, **2216 = Imported (STRUDS)**,
     **1248 = Selected**
   - select pair with **LB_SETCURSEL = 0x186** (NOT 0x185 — that is LB_SETSEL and
     silently selects index 0), then **>> button id 205**, repeat until Available empty
   - map `LOADTYPE DEAD`→`DL`, `LOADTYPE LIVE REDUCIBLE`→`LL`
   - OK (id 1). Full mapping avoids the 'remaining loads → Dead Load?' prompt.
7. 'Loading Building File' progress → .bld should appear beside the .std.

## Known import errors already fixed in jinly0.std
- `MEMBER INCIDENCES` → `Error, Invalid command!` → **missing `STAAD SPACE`
  header** (see root cause below). Decks are rebuilt from a STAAD *report*
  echo, which dropped the analysis-type command; `jinalaya.ensure_staad_header`
  now prepends `STAAD SPACE JINLY` at generation and `import_jinly.py` repairs
  the target in place before submitting.
- `PRINT ANALYSIS REULTS is not found` → added `PRINT ANALYSIS RESULTS`
- `Staad input unit is not in METER KN` → `UNIT METER MTON` → `UNIT METER KN`
- `Node ... negative co-ordinate` → all joints shifted +3 m in Y
- `Support node ... should be at zero level` → shift keeps supports at y=0

## ROOT CAUSE of the jinly0 import failure (2026-12-17, resolved)
`jinly0.err` first error: `E=> 53: MEMBER INCIDENCES` /
`*=> Error, Invalid command! Command ingored.` — then a full cascade
(`Beam # N is not found in structure` for every group/section statement).
The `STAAD SPACE` analysis-type header was absent (lines 1–52, i.e. everything
up to and including the joint block, were accepted; the importer then rejected
the first block it could not place). Without the header it never entered the
structural context, created zero members, and every downstream `GROUP` /
`MEMBER PROPERTY` statement collapsed. `jinly0.App.log` reaches
`End loading STAAD model`, so the loss was deck content, not the environment —
the earlier "importer is environmentally broken" note was wrong.

Proven fix + evidence: `jinalaya_struds.py` re-emits the deck in STRUDS' own
round-trip dialect (`jinly0s.std`, line 1 `STAAD SPACE JINLY`) and that
imported successfully → `jinly0s.bld` / `.CTL` / `.STB`. The raw report-echo
decks (`jinly0/1/2.std`) now also start with `STAAD SPACE JINLY`
(`jinalaya.ensure_staad_header`, applied at generation and in
`import_jinly.py`), so the first documented error cannot recur; whether the raw
echo dialect imports without the further dialect normalisation is still to be
confirmed by an import run.

Remaining deck gaps (from `jinly0.lint`):
`DESIGN BEAM` members 333–335 are not covered by the `FC`/`FYMAIN` lists, and
there is no unfactored `LOAD LIST 1 2` reaction print.

Things to try if an import still fails:
1. Confirm the submitted `.std` starts with `STAAD SPACE` (the lint check
   `staad-space-header` is ERROR if not).
2. Diff against a known-good import (e.g. `RAJAT VILLA\RAJAT.std`).
3. If another agent's elevated STRUDS session is mid-import, wait — do not
   launch a second instance.

## After .bld exists
- `run_struds_pipeline.py` now supports `configure(project=…, building=…, version=…)`
  (other agent's edit) → point it at Jinalaya with building `jinly`, version `0`.
- Then phases: attach sections → analyse → RCC design → save `jinly0D.fds`.
- Revision loop: new STAAD report → `jinalaya.revise_from_assessment()` →
  `jinlyN.std` → import → `jinlyN.bld`.

## Version-2 import — DONE (2026-12-17 ~23:49)

`jinly2s.bld` (87 320 B, magic `85 EB D1 3F`) + `.CTL`/`.STB` produced by
importing `jinly2s.std`. Two defects had to be fixed first:

1. **Double Y-shift** — `jinalaya_struds.py` applied `SHIFT_Y = +3` to every
   deck, but `jinly2.std` is already normalized (supports at y=0). Result:
   `STAAD Import Error — Support node 19 should be at zero level`.
   Fix: `support_shift()` now computes the shift from the support joints
   (supports land at y=0); jinly0/jinly1 output verified byte-identical.
2. **Missing MEMBER INCIDENCES** — `jinly2.std` uses the singular
   `MEMBER INCIDENCE` keyword; the parser only matched the plural, so the
   emitted deck had joints+properties but zero members and STRUDS hit a
   fatal VC++ assert after load-case correlation. Fix: prefix match on
   `MEMBER INCIDENCE`. Deck now carries 308 incidence lines.

Also: `import_jinly.py` assert handler now prefers the button labelled
Ignore (the VC++ dialog's `&Ignore`); previously it clicked id 5 first,
which is `&Abort` and killed the process. And `jinly0.bld` was restored
from `jinly0.bak` after a truncated 0-byte write.

Next per runbook: attach sections → analyse → RCC design → `jinly2D.fds`
via `run_struds_pipeline.py configure(project=…, building=…, version=…)`.
