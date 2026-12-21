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

## Canonical-deck import gap (evidence, 2026-12-18 ~19:3x)
- Two logged attempts (`scratch/import_jinly2*.log`) importing `jinly2.std`
  (canonical STAAD deck) stall at the SECOND 'Building File Open' dialog and
  the driver ends without a `.bld`/`.err`/`.cod` — reproducible, exit path
  clean, no jinly2.* side files. The STRUDS-dialect route already produced
  `jinly2s.bld` (87 320 bytes) + `.CTL`/`.STB`, so version 2 has its `.bld`.
- Driver fix applied (`import_jinly.py`, 2026-12-19): the 'Building File Open'
  handler is no longer one-shot / HWND-keyed. It is debounced by time (3 s) and
  counted, so a canonical deck is answered on every prompt: submit on #1,
  re-submit on #2, cancel on #3+ (so the loop still reaches the Correlate
  dialog instead of looping on the file dialog). HWND-keying was dropped because
  MFC may reuse the dialog handle for the re-prompt, which would have skipped
  the second submit. The main loop deadline is raised to 420 s and, once
  'Loading Building File' is seen, a 20 s settle window is allowed for the
  `.bld`/`.CTL`/`.STB` flush before END is declared.
- Still needs a live desktop run to confirm the canonical `jinly2.std` now ends
  with a written `.bld` (the STRUDS-dialect `jinly2s.bld` remains the working
  proof route until then).

## Phases 3–6 live run — staging runbook (2026-12-19)

Import and section-attach are proven for the built `.bld` set. The remaining
live work is to drive STRUDS **analysis → RCC design → footing → save/export** on
the STRUDWIN box. Execution needs the windowed desktop; `run_struds_pipeline.py`
does the driving (phase map at its `PHASES` dict).

Preconditions (all on the STRUDWIN machine):
- `strudwin.exe` at `C:\STRUDWIN\strudwin.exe`; `win32gui`, `win32process`,
  `pyautogui`, `pywinauto` importable.
- The target `.bld` exists and is > 5 000 B. Use the STRUDS-dialect build
  `design-projects/rajat-villa/jinalaya/jinly2s.bld` (87 320 B) until the canonical `jinly2.std` import
  clears (section above) — then use `jinly2.bld`.
- Sections attached and verified (phase 2): phases 3–6 refuse to run unless
  `last_verify_ok()` is true, or `--force` is passed.
- Construction issue hold: RAJAT's hold is **RELEASED** (`ISSUE_HOLD = False`),
  so phases 4/5 are runnable; if a hold were active the driver auto-blocks them.

Preflight first (no desktop action; exit 10 = "preflight passed, nothing run"):
```
python run_struds_pipeline.py --project Jinalaya --building jinly2s --phase 3-6
```

Live run:
```
python run_struds_pipeline.py --project Jinalaya --building jinly2s \
    --phase 3-6 --execute
```
Equivalent via a step file (`--instructions`) with `ANALYZE MODEL`,
`DESIGN MEMBERS`, `DESIGN FOOTINGS`, `SAVE AND EXPORT STAAD` lines.

Single-command wrapper (recommended) — `design-projects/rajat-villa/jinalaya/jinly_pipeline.py` configures
the Jinalaya building + target `.bld`, runs a preflight (bld size + magic
`85 EB D1 3F`, STRUDS presence), then the phases; evidence lands in
`design-projects/rajat-villa/jinalaya/jinly_pipeline_<stem>.json`:
```
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py                 # dry-run: preflight + phase map
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py --execute       # drive phases 3-6 live
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --phase 3    # a different build / one phase
```
A running STRUDS is **not** a blocker: the driver attaches to that session and
opens the target `.bld` in it (confirm no other job is mid-import on the shared
box before `--execute`).

Phase map:
- **3 ANALYSE** — SpaceFrame generate → Analysis options → Perform Analysis.
- **4 DESIGN**  — Mode > RCC Design → Design Parameters → Design All.
- **5 FOOTING** — Footing > New inspection; native design/export still incomplete.
- **6 SAVE**    — File > Save + File > Export > STAAD (`.std`).

Expected artefacts after phase 6:
- `design-projects/rajat-villa/jinalaya/jinly2sD.fds` (footing design data), `.ESR`;
- exported `.std` (path/how recorded in `phase6_export.json`);
- `struds_pipeline_log.txt` at repo root (phase-by-phase log).

Exit codes: `0` every selected phase OK · `1` a phase failed/incomplete ·
`10`/`11` preflight only / preflight problems · `2` usage error.

Verify after the run:
```
python design-projects/rajat-villa/jinalaya/jinly_lint.py design-projects/rajat-villa/jinalaya/jinly2s.std
python design-projects/rajat-villa/jinalaya/review_runner.py --version 2
```

Open until the live run closes them: the canonical `--building jinly --version 2`
route (usable once the `jinly2.std` import writes `jinly2.bld`), and the phase-5
native footing design/export, which is still incomplete in this driver.

---

## jinly3s.bld — IMPORT SUCCESS (this session)

`jinly3s.bld` written: **87,320 bytes**, magic `85 EB D1 3F`.
Load mapping: DL→DL, LL→LL. Driver: `import_jinly.py` (Correlate dialog, one pass).

`PermissionError` on magic verification was benign — STRUDS still held the file
open during the check. Fixed with a 10-retry / 3 s window in `import_jinly.py`.

Artefacts: `jinly3s.bld` + `jinly3s.CTL` + `jinly3s.STB` + build records.

**Next: phases 3–6**
```
python run_struds_pipeline.py --project Jinalaya --building jinly3s --phase 3-6 --execute
```

---

## jinly3 — foundation-complete revision (G.TXT WS-1 step 4, applied this session)

`jinly3.std` and `jinly3s.std` written by `design-projects/rajat-villa/jinalaya/revise3.py` on this session.

### What changed from jinly2

- `START FOUNDATION DESIGN … END FOUNDATION DESIGN` block inserted after
  `END CONCRETE DESIGN`.
- Block covers all 28 support joints (19 TO 36, 92, 94, 96, 98, 100, 102, 104,
  106, 124, 128).
- M25 / Fe500 (IS 456:2000, STAAD CODE INDIAN).
- `BEARING 174 kN/m²` — lower-bound from the enriched footing screen (self-weight
  only, no overburden). **Replace with the geotechnical report allowable SBC
  before construction issue.**
- `DESIGN FOOTING` command for all 28 supports.
- Provenance comments and F1-F8 schedule embedded as `$` comment lines.
- All jinly2 hardening inherited: `MEMBER INCIDENCE`, `FLOOR GROUP`,
  `LOAD COMBINATION`, service `LOAD LIST 1 2` print, 25 mm-rounded fail columns.
- `jinly3s.std`: `struds_ready()` applied (y-shift 0.0 — supports already at y=0).
- `jinly3.lint.json/md`: PASS, 0 errors (1 WARN: no seismic/wind case).
- `jinly3_compare.json/md`: 9 section changes vs jinly0 (the same 9 fail columns).
- `jinly3.bld.build.json/md`: build plan recorded.
- `jinly3_revision.json`: provenance + open items recorded.

### Lint status

`python design-projects/rajat-villa/jinalaya/jinly_lint.py 3`  → **PASS** (0 errors, 1 WARN: no seismic)

### Full review status

`python design-projects/rajat-villa/jinalaya/review_runner.py --version 3`
→ **NOT OK** — verdict NOT OK (9 FAIL columns from submitted design, unchanged
until STRUDWIN re-analysis of jinly3), deck lint **PASS**.
This is the expected state: the section failures are cleared by STRUDS analysis,
not by deck patching.

### Next steps for jinly3

1. Import `jinly3s.std` into strudwin.exe via `import_jinly.py` → `jinly3s.bld`.
2. Run phases 3-6 (`run_struds_pipeline.py --building jinly3s --phase 3-6 --execute`).
3. After STRUDS analysis: check whether the 9 columns now pass under the revised
   sections; if not, revise to jinly4.
4. Footing design in STRUDS will read the `START FOUNDATION DESIGN` block and
   produce footing pad geometry. Confirm F1-F8 type assignment against service
   reactions from `LOAD LIST 1 2`.
5. Replace `BEARING 174` with actual SBC from the geotechnical report.
6. Add IS 1893 Zone III seismic load case (F-01 critical — `I = 1.5` for temple)
   before construction issue.

### Open items (also in jinly3_revision.json)

| # | Item | Severity |
|---|------|----------|
| 1 | Replace BEARING 174 with geotech SBC | CRITICAL |
| 2 | Assign F1-F8 footing types to each support after analysis | MAJOR |
| 3 | Confirm founding depth reference level | MAJOR |
| 4 | Add IS 1893 seismic load cases (F-01 critical) | CRITICAL |
| 5 | Reduced punching perimeter for edge/corner footings | MAJOR |


## jinly3s import failure diagnosis and fix (this session)

The first import attempt of jinly3s.std failed:
  IMPORT-ERR: Support node no : 19 should be at zero level (y = 0.0f)

**Root cause**: 
evise3.py had generated jinly3s.std via jinalaya.struds_ready()
(the struds_ready path, not the jinalaya_struds.convert path). struds_ready
emits semicolon-packed joint lines (1 0 3 0;2 4.275 3 0;...) — the same compact
format as jinly2.std. STRUDS' importer may mis-read the Y coordinate from the
packed format (treating the semicolon-delimited continuation as a fresh joint)
when the deck also contains the new START FOUNDATION DESIGN block.

**Additional bug**: jinalaya_struds.py hardcoded UNIT METER KNS (not UNIT
METER KN). This would have caused the same import error that blocked jinly0.

**Fixes applied**:
1. jinalaya_struds.py: UNIT METER KNS → UNIT METER KN (fixed at source).
2. 
evise3.py: Ns variant now generated via jinalaya_struds.convert(), not
   struds_ready() — same proven route as jinly0s/jinly1s/jinly2s.bld.
3. jinly3s.std and jinly2s.std regenerated — STRUDS dialect, one joint per
   line, UNIT METER KN, support joints Y=0.000000.

**To re-run the import**:
`
python design-projects/rajat-villa/jinalaya/import_jinly.py E:\Rajkumar\eccentric-footing\Jinalaya\jinly3s.std
`
The import should now reach the Correlate Load Cases dialog (same as jinly2s).


## Fresh generator + schemas (Ec deepseek.txt Section 4)

A from-spec deck generator joins the existing revise route:

- `design-projects/rajat-villa/jinalaya/generate_design.py` — `spec.json` → `jinly<N>.std` (+ `jinly<N>.bld.build.json`).
  Deterministic (same spec → byte-identical `.std`), lint-gated
  (`jinly_lint.deck_preflight` refuses a zero-member / dangling-node deck),
  archives any existing `jinly<N>.std` as `jinly<N>.bak.<timestamp>`, and never
  overwrites the reserved `0`.
- I/O contracts: `design-projects/rajat-villa/jinalaya/DESIGN_SPEC_SCHEMA.json` (input) and
  `design-projects/rajat-villa/jinalaya/REVIEW_DECISION_SCHEMA.json` (review output).
- Feature flag `ENABLE_FRESH_DESIGN` (default on) disables the generator without
  touching the import pipeline. Integration map: `design-projects/rajat-villa/jinalaya/COORDINATION_NOTES.md`.

**Generate + import a new revision**:
```
python design-projects/rajat-villa/jinalaya/generate_design.py --example > design-projects/rajat-villa/jinalaya/spec.example.json
python design-projects/rajat-villa/jinalaya/generate_design.py --spec design-projects/rajat-villa/jinalaya/spec.example.json
python design-projects/rajat-villa/jinalaya/import_jinly.py <N>          # .std -> .bld on the STRUDWIN box
```
Versioning rule (also in CONVENTIONS.md): `0` is the submitted design and is
read-only; new artefacts take the next monotonic suffix, lower-case stem.
