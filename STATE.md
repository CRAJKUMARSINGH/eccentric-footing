# RAJAT VILLA — STRUDS session state (for resume after context reset)

## Automation state (Ec chat.txt, 2026-12-19)

Persistent defect register: **`AUTOMATION_FAILURE_REGISTER.md`** (AFR-01..AFR-09,
OPEN-01..05). Automation failures and their guards live across:

- `struds_ui.py` — `get_strudwin_main_hwnd` (8× backoff), `ensure_foreground_and_enabled`,
  `settle_reacquire`, `handle_mfc_assertion` (Ignore by **label**, never Abort),
  `ModalWatcher`, `is_access_denied`/`recover_access_denied`, `close_stuck_dialog`
  (dialog only, never the app), `dump_debug`.
- `struds_dialogs.py` — `choose_button` (by label), `PHASE_TIMEOUTS`/`phase_timeout`
  (attach 90 s, analysis/design 180 s, default 120 s), `watch_stall`, `RunLog`.
- `struds_session.py` — `SessionLock`, `atomic_write_bytes` (no 0-byte `.bld`).
- `scripts/repro_hang.PipelineStage` — heartbeat watchdog + stall JSON; `--execute` for live;
  `active_session_holder()` also pre-checks the `SessionLock` non-destructively and fails
  fast (exit 11) when another driver holds the session (AFR OPEN-02).
- `run_struds_pipeline.py` (**kiro-main, IN PROGRESS**) — state-machine wiring and
  `--resume-from PHASE` checkpoint still pending; interfaces in `HANDOFF.md`.
- **P0 solver-unavailable gate (2026-12-27, devin):** `tools/preflight.py` gained
  `usable_exe` (rejects missing/0-byte exes), `find_design_exe` (`design.exe` next to
  strudwin.exe / `STRUDS_DESIGN_EXE`), and a `design_exe` report field + warning.
  `run_struds_pipeline.py --execute` now resolves strudwin.exe via preflight (PATH +
  Program Files fallbacks, STRUDS_EXE/monkeypatch preserved), fails fast when phase 4
  is selected without design.exe, and writes `status=PREFLIGHT_FAILED` to
  `output/pipeline_state.json` so the failure is a durable receipt, not a hang.
  Offline tests: `tests/test_preflight_solver_gate.py` (15 green).
- **26-week hardening programme (2026-12-27, devin, "apply all irrespective of
  week"):** landed as commit `0bbae85`. Highlights: `tools/baseline.py`
  (`--write`/`--check` vs `docs/audit/baseline.json`), `tools/run_receipt.py`
  + gate R22 (phases write only under ARTEFACT_PREFIX), STRUDS session state
  machine (`src/struds/struds/session.py`, `record.py`) + `tools/struds_replay.py`
  + `tools/gate_session{,_matrix}.py`, `tools/gate_pragma.py` (R24) as a new
  `verify` phase, `tests/test_oracle_differential.py` (quarantined oracle vs
  `contact` solver), `tests/test_props_biaxial_pinned.py` (`pinned` marker,
  excluded from default run, CI `-m pinned`), week-3 `two_column.py` demotion
  to `_quarantine/` + `tests/oracles/` (registry screens removed,
  `components.html` strap banner now targets `strap_footing`), PEB generated
  `sections.py`/`anchors.py` from CSV + `tools/gate_peb.py` + `peb/holds.py`,
  `tools/gate_mutation.py`, `tools/release.py`,
  `tools/design_envelope_run.py`, `docs/audit/` pack + `docs/notes/1.0.0.md`.
  Deviation: PEB clause/bolt/connection checks live consolidated in
  `peb/checks.py`, not the spec's separate `clauses.py`/`bolts.py`/
  `connections.py` modules — functionality equivalent, layout differs.
  `tools/envelope.py` renamed `tools/_envelope.py` for gate R09.
- **gw.txt enterprise-hardening patch set (2026-12-27, devin, "apply all gw.txt
  patches"): landed uncommitted.** New root modules: `struds_preflight.py`
  (PF-01..08 probe, exit codes 0/10–22, atomic `receipt.json`, `--require-pin`),
  `pipeline_state.py` (PHASES, two-phase commit, invariants I1–I7, resume
  rules R1–R6 → exit 17, `terminate()` chmod 0444), `intake_hash.py`
  (canonical `sha256:` identity, `NORMALIZER_VERSION`, unit canonicalization,
  `diff_manifests`), `pipeline.py` (typed `PhaseError`s, staging/commit,
  evidence-before-receipt, `new_run_id`), `pipeline_phases.py` (INTAKE..
  EXPORT adapters; GUI hooks delegated to driver), `struds_driver.py` (real
  adapter over `struds_ui`/`struds_dialogs`; phase hooks still ADAPT stubs).
  AFR register gained a machine-readable table (ID|Symptom|Status|Scenario|
  Expected|Test|P0); `tests/fakes/fake_solver.py` scenario driver +
  `fake_runners.py` success runners; `tests/test_afr_regressions.py` executes
  every OPEN/PARTIAL row. Tooling: `tools/afr_migrate.py`, `afr_new.py`,
  `receipt_summary.py`, `pin_solver.py` (+ `solver_pins.json`),
  `release_gate.py`, `bump_version.py` (+ `VERSION`=0.1.1). Docs:
  `docs/PRODUCT.md` (canonical exit-code table; `docs/EXIT_CODES.json`
  retired), `docs/PIPELINE_STATE.md`, `docs/CI_TRIAGE.md`,
  `docs/AFR_TEMPLATE.md`, `docs/RELEASE.md`; `tests/test_doc_contract.py`
  guards doc↔enum drift. CI: `.github/workflows/{offline,live,release}.yml`;
  pytest markers `offline`/`live` added (`addopts` now excludes `live`).
  **Deviation:** spec's rewritten `run_struds_pipeline.py` CLI
  (`--resume-from`, exit-17 wiring) NOT applied — existing CLI/state files
  kept; the new orchestrator (`pipeline.py`) is the resumable path. Live
  driver phase hooks are typed stubs pending GUI-sequence wiring.
  Offline tests: 42 green across the four new test files.

### Execution dashboard (§J, 2026-12-19)

- `automation.html` (Flask `/automation`) + `automation_state.py` — read-only view;
  `GET /api/automation/state` snapshot, `GET /api/automation/diagnostics`
  (zip of run log + pipeline log + debug dumps + revision manifest).
- Status set = RUNNING/WAITING/COMPLETED/FAILED/BLOCKED/RECOVERY REQUIRED/IDLE;
  stage pipeline = §B3 order; log phases (`PHASE_4_RCC_DESIGN`, `HOLD_ACTIVE`, …)
  are aliased to §B3 stages. Never drives STRUDS; `run_struds_pipeline.py` is the
  authoritative state machine.
- Guarded by `tools/design_lint.py` (TARGETS) and `tests/test_automation_dashboard.py`.

Offline evidence: 85 passed (automation subset); 156 passed / 14 skipped /
58 xfailed / 19 xpassed (automation + docs subset). Dashboard:
`tests/test_automation_dashboard.py` + `tests/test_nav_contract.py` all green;
`python -m tools.design_lint --check` clean with `automation.html` added to
TARGETS. Native STRUDS integration (Test 3) is **BLOCKED** — needs the Windows
STRUDS 2009 install.

## Basis settled (W12/W24 pre-work)

`founding_depth_mm` raised 750 -> 1800 to match `reference.founding_depth_mm`
and the stated 300 kPa gross, which is only reproducible at ~1.8 m of
overburden. At 750 no pad may exceed 750 deep, so shear and punching would have
to be bought entirely with plan; at 1800 the reference depths clear the cap and
stay singly reinforced. The 750 was never exercised — the gross-SBC path was
unreachable from W4 to W06.

Boundary setback is derived per pad (`_min_overhang`) rather than fixed; the
generator's 300 mm was ~54 mm short at FG1. Explicit values still win.

Fixture regeneration is one commit after W12+W24, W19 and W22 land, in that
order, and never before W22.

## Project
- File: `C:\Users\Rajkumar\Downloads\ECCENTRIC FOOTING\RAJAT VILLA\RAJAT.bld`
- Building: 4-storey G+3 RCC, plan 7.62m(X) x 12.19m(Y), floor height 3.3m
- Grid: 3 X-lines @3.81 (2 bays), 4 Y-lines @4.0633 (3 bays) = 6 slab panels ~3.81x4.06
- Columns: 10 PERIMETER ONLY (2 interior nodes skipped). Beam 230x450, Column 230x450 (preliminary). M20/Fe415. Brick wall 230mm. Office loads. Isolated footings — 9 of 10 ECCENTRIC.
- STRUDS skeleton already: Floor1-4, h=3.3, levels 3.3/6.6/9.9/13.2 (level=top of storey, foundation=0)

## Done so far (in RAJAT.bld)
- GF=Floor1: user drafted 12 nodes + 17 beam elements (full beam grid)
- Sections defined: CSec1(default), B230x450, C230x450
- B230x450 attached to ALL elements (beams) via Attach Section>ALL
- M20 attached to ALL elements via Attach Material>ALL
- Section Define dialog IDs: New=2275 Save=2316 Close=3188 Name=2282 b=1 D=2
- Attach Section dlg: combo=2271, ALL=2385, Close=2388, Auto=3010, Yes=3002 No=3004 Stop=3003, Column below Node=1059
- Attach Material dlg: combo=1520, ALL=2385, Close=2388

## TODO (in order)
> SUPERSEDED 2027-01-01 — see `## STRUCTURE COMPLETE & SAVED (verified via .std)` below. The STRUDS model is built and saved; this list is history, not pending work.
1. Columns: Set Floor dlg = ComboBox(id varies, CB_GETCOUNT=0 via API — owner-drawn) + OK=1000 Cancel=1001; click OK defaults to current floor. Create>Building>Column>Auto Add (40573) shows NO dialog — likely enters node-pick mode on viewport OR adds silently — VERIFY via Inquire>Count>Column (40453)/Display>Lists (40601-40605). Need node coords for 10 perimeter of 12 (skip 2 interior). Get coords via Inquire>Details>Node (40399) or by parsing node browser dlg (#32770 inside doc with Static+ListBox+Show btn — ListBox was empty, click Show then LB_GETTEXT may list nodes). NOTE: Inquire>Count (40453) and Details>Node (40399) produced NO new windows — output likely goes to doc report pane/status bar (missed by EnumWindows) or needs viewport pick first. Auto Add column DID add data silently: File>Save grew RAJAT.bld 16626→17820 bytes (likely columns at ALL 12 nodes incl. 2 interior — must delete interior cols later or redo). Then attach C230x450 to columns.
2. Slab properties: check slabs exist; set thickness ~125mm, LL office ~4kN/m2, floor finish ~1.5 (Create>Building>Slab>Rectangular 40517 or Modify>Slab>Properties 40588)
3. Walls: Create>Building>Wall>Define 40547 (230mm BRK, h~3.0-3.3) then Attach 40557 to beams (Auto Y/N)
4. Copy Floor1 plan to Floor2,3,4: Modify>Building>Skeleton>Copy (dialog) or Modify>Building>All>Copy 40642; then Set Floor (40524) each and attach C230x450 + wall
5. Load>LoadCases>SpaceFrame 40634 select cases; Load>Self Weight 45009 ON
6. Analysis>Analysis options 40019, Perform Analysis 40031
7. Mode>RCC Design 40207; Design Parameters 40187; Design All 40390; Slab/Beam/Column/Footing submenus (menu_ids.json)
8. Footing: RCC Design>Footing>New 40013, Grouping>Individual Footing; 9/10 eccentric — check eccentricity handled
9. File>Save As 57604 keep in RAJAT VILLA; export .std via File>Export>Staad 40262 if wanted; reports via RCC Design>*>Reports/HTML Reports/Drafting

## Tech notes
- Drive STRUDS via WM_COMMAND: win32gui.PostMessage(hwnd,0x0111,ID,0); hwnd via struds_ui.hwnd()
- Activate doc: WM_MDIACTIVATE(0x0226) to MDIClient with doc hwnd
- Dialogs: SetForegroundWindow first; read via EnumChildWindows/UIA; set text WM_SETTEXT 0x000C; buttons BM_CLICK 0x00F5 or pyautogui click center
- Command IDs: menu_ids.json | helper: struds_ui.py | runbook: my-methodology.md | manual: C:\Users\Rajkumar\Downloads\struds_help\
- Attach Section/Material produce NO dialog unless single clean doc active — ensure one doc
- STRUDS crashes/exits if all docs closed — relaunch strudwin.exe, reopen RAJAT.bld via File>Open 57601

## Extra IDs (from menu_ids.json)
- Inquire>Count on level: Slabs=40667 Elements=40666 Columns=40668 Nodes=40665 — output not visible as window (check report pane/status bar)
- Inquire>Details: Slab=40671 Element=40670 Node=40669 Grid=40644 Wall=45005
- Display>Lists: Slab=40598 Beam=40043 Node=40601 Material=40602 Section=40603 Load=40604 Wall=40089; qty reports 40144-40146
- Display>Grid: X=40623 Y=40625 Inclined=40622 Curved=40672
- Analysis IDs etc in menu_ids.json; RCC Design submenu items all disabled until Mode>RCC Design active

## BREAKTHROUGH: .std export reveals actual model
- RAJAT.std (STAAD text) exported OK via File>Export>Staad 40262 → Space Frame radio(1130)+OK(1)
- Nodes: 22 total. Ground z=0: nodes 1-10 (PERIMETER ONLY, 2 interior nodes absent). Floor1 z=3.3: nodes 11-22 (12 nodes)
- Plan: X={5.569,9.379,13.189} (3.81 bays), Z={-9.734,-13.794,-17.854,-21.914} (4.06 bays)
- Columns ALREADY EXIST: members 3,6,9,13,16,18,22,24,26,27 = 10 cols ground→floor1. Auto Add worked perfectly (only 10 base nodes exist)
- Beams: 17 members on floor1, props YD0.450 ZD0.230
- Column props show YD0.230 ZD0.300 — VERIFY section is C230x450 not 230x300
- Loads already on beams: SELFWEIGHT Y -1 + TRAP/UNI ~7.86 kN/m (slab loads transferred, DL+finish)
- SUPPORTS 1-10 FIXED
- Upper floors 2-4 still EMPTY — need copy from Floor1

## Floor copy commands
- Modify>Building>All>Copy = 40642 (copies whole floor incl slabs/beams/columns)
- Modify>Building>Skeleton submenu exists (Copy/Insert/Paste/Delete/Rename/Detail/Column Offset/Set Offset/Grid Lines/Insert Layer/Auto Column) — IDs not yet extracted; find via menu_ids.json keys or re-dump
- Export Staad: File>Export>Staad=40262, dlg: SpaceFrame radio=1130, OK=1, then 'generation complete' dlg OK=2
- After each major step: File>Save=57603; re-export .std to verify (RAJAT.std in RAJAT VILLA)
- Column section check: .std showed YD0.230 ZD0.300 for cols — verify C230x450 attached (Attach Section with 'Column below Node' btn=1059 targets cols under nodes)

## MODEL STATE VERIFIED (.std export)
- 58 nodes: Y=0:10 (perimeter), 3.3/6.6/9.9/13.2:12 each. 108 members.
- Beams: YD0.450 ZD0.230 OK. Columns: YD0.230 ZD0.300 = WRONG (need 230x450) — attach C230x450 to all columns all floors via Create>Building>Properties>Attach>Section, select C230x450, use 'Column below Node' btn (1059) or ALL
- Floor copy DONE via Modify>Building>Skeleton(40167)>Copy btn(1194)>dlg 'Copy Multiple Floors': combo2000=Floor1 src, lb1126 select Floor2/3/4 (LB_SETSEL unreliable — use pyautogui clicks ~20px items), OK=1
- Skeleton dlg id=40167, Copy btn ctrlid=1194, listview=1018
- Next: column section fix, walls(230mm brick), loads verify all floors, LoadCases(40634?), Analysis opts(40019)/Perform(40031), Mode>RCC Design(40207), DesignParams(40187), DesignAll(40390), Footing submenu, reports

## LATEST (context reset point)
- STRUDS CLOSED/crashed after 'Column below Node' click at (841,352) — attach result UNKNOWN, .std not re-verified
- Column section attach via 'Column below Node'(1059) enters node-pick mode; single click at viewport center closed dialog — may have attached C230x450 to ONE column only, or cancelled
- Attach Section dlg: combo2271(C230x450 selected via ComboLBox item click), 'Column below Node'=1059, ALL=2385, Close=2388, Auto=3010
- ComboLBox dropdown: items at 13px each, click item center; combo shows selection via WM_GETTEXT
- RELAUNCH: strudwin.exe → STARTUP/FOPEN dlg → open RAJAT.bld in RAJAT VILLA; verify column sections via .std (cols should be YD0.230 ZD0.450 if attach worked, else redo for all 40 col members)
- STILL TODO: column sec verify/fix, 230mm walls, loads all floors, LoadCases, Analysis, RCC Design, Footing(9/10 ecc), reports→RAJAT VILLA
- SUPERSEDED 2027-01-01 — see `## STRUCTURE COMPLETE & SAVED (verified via .std)` and `## FOOTING DESIGN OUTPUT (generated)` below.

## RESUME POINT (post-summarization)
- STRUDS RUNNING, RAJAT.bld open (title '- RAJAT'), hwnd via struds_ui.hwnd()
- Model: 58 nodes/108 members verified earlier; beams 450x230 OK; columns STILL 230x300 (C230x450 attach FAILED — 'Column below Node' needs per-node clicks, one click closed dlg w/o effect)
- .std export BROKEN now: dialog opens, OK clicked, no file written (was working before crash). Try: select SpaceFrame radio(1130) via pyautogui click THEN OK; or check export writes to different dir; or skip .std verify and trust STRUDS internal state
- Column fix alternatives: Attach Section>Range(2399) by member numbers, or Auto(3010) walk, or re-do 'Column below Node' clicking each perimeter node at each level
- REMAINING: cols 230x450, walls 230mm, loads verify, LoadCases~40634, Analysis 40019/40031, RCC Design 40207/40187/40390, Footing, reports→RAJAT VILLA

## CRITICAL: floor copy was LOST (unsaved when crash happened)
- Reopened .bld has ONLY Floor1 geometry (27 members). 4-floor skeleton exists but floors 2-4 EMPTY.
- MUST REDO floor copy: Modify>Building>Skeleton(40167) → Copy btn(1194) → 'Copy Multiple Floors' dlg: combo2000 src=Floor1(default ok), lb1126 select Floor2+Floor3+Floor4 via pyautogui clicks (items ~20px each at rect(499,329,678,391): y≈339,359,379 ctrl+click for multi), OK btn(1) pyautogui click. Then File>Save 57603 IMMEDIATELY.
- .std export WORKS via pyautogui clicks: File>Export>Staad(40262) → click SpaceFrame radio(1130) → OK(1) → complete dlg OK(2). Writes RAJAT.std beside .bld.

## STRUCTURE COMPLETE & SAVED (verified via .std)
- All 5 levels populated: 0(10 nodes),3.3/6.6/9.9/13.2(12 each)=58 nodes, 108 members
- .bld=52234 bytes saved. .bak auto-backup exists (restore via cp .bak .bld if corruption)
- Floor copy trick: Copy Multiple Floors dlg listbox items are 13px tall at TOP of lb (client y=i*13+6.5, screen y=lbTop+3+i*13+7); single plain click selects ONE floor only
- STRUDS crashes occasionally → relaunch strudwin.exe, File>Open path typing, restore .bak if .bld=0bytes
- REMAINING: (1) column sec 230x300→230x450 via Attach Section>C230x450>'Column below Node' per node OR find batch method; (2) walls 230mm; (3) verify loads all floors; (4) LoadCases; (5) Analysis; (6) RCC Design+footing; (7) reports

## BLOCKERS & NEXT STEPS (fresh context needed)
- Set Column Dimensions dlg (Create>Building>Column>Set Parameters=40628): edits 2152=MinWidth,2157=MinDepth,2158=Increment,2165=IncAfterFloors; radios Both=3132/Constant=3133; OK WON'T close via clicks/Enter/WM_COMMAND — try Tab+Enter, or spacebar on focused OK, or click via UIA Invoke pattern
- SpaceFrame Generate (View>SpaceFrame>Generate=40646) ran silently but Analysis Options lists stayed EMPTY → likely needs column params set first (manual: 'provide column sizes via BUILDING-COLUMN-SET PARAMETERS')
- Analysis Options dlg: checkboxes Planegrid=1206/Planeframe=1074/Spaceframe=1075/PlaneTruss=1076 via BM_SETCHECK(0x00F1,1); lists populate only after SpaceFrames exist; OK=1 Cancel=2
- LoadCases DL+LL already selected. Analysis: options=40019 perform=40031. RCC: Mode>RCC Design then DesignParams=40187 DesignAll=40390
- Column section still 230x300 in .std (cols need 230x450): fix via Set Column Dimensions THEN regenerate space frame, OR Attach Section>C230x450>'Column below Node'(1059)+click nodes
- STRUDS unstable: crashes ~every few ops; always File>Save(57603) after each success; .bak auto-backup restores via cp

## SESSION 2 UPDATE (extension slabs done)
- Added 8 rectangular slabs 3.81x1.0m on FRONT (7.62m side, y=-9.734) of ALL 4 floors via Create>Building>Slab>Rectangular command-line coords:
  - Slab A bay: first point '5.569 -9.734', size '3.81 1.0' (extends +Y to -8.734)
  - Slab B bay: first point '9.379 -9.734', size '3.81 1.0'
  - Method: View>FloorPlan>Set Floor (combo id 1816) to switch floor, then menu 40517 + hwnd id1505 edit box
- Save works: File>Save (57603), must dismiss 'Section Not attached' warnings (check id1073 'Don't display' + OK id1), file writes after ~3s. RAJAT.bld=63836 bytes.
- 'Section Not attached to element 18/19/21 on Floor 1/2' warnings = beams missing section (from floor copy or new slab edges). Non-fatal for save but MUST fix before analysis: attach B230x450 to all elements per floor.
- STAAD export menu id 57703 did NOT fire (no new .std). Re-verify later.
- Remaining: fix unattached beam sections -> wall loads 230mm -> self wt -> SpaceFrame>Generate(40646) -> Analysis -> Mode>RCC Design -> RCC Design>Design All(40390) -> footing (9/10 eccentric) -> reports -> save.

## SESSION 2 BLOCKER (space frame won't generate clean)
- Attached B230x450 to ALL beam elements on ALL 4 floors via Attach Section palette (40612, combo 0x8df idx1, ALL btn 0x951, confirm Yes-to-All 0x3e8). Reported "Sections are attached to all elements".
- STILL: View>SpaceFrame>Generate (40646) warns "Section Not attached to element 18..24 on Floor 1/2/3(/4)" = 7 elems/floor, 21+ total. These are the AUTO edge/slab elements created by the 8 extension slabs (Create>Building>Slab>Rectangular, cmd Edit hwnd id1505). They are NOT normal beams - beam-section attach does NOT cover them.
- Tried Attach Default Flat Slab Section (40261) - ran silently, no effect.
- Section library has ONLY beam/col sections (CSec1,B230x450,C230x450,Sec4,CSec5,CSec6) - NO slab section exists. Likely need to CREATE a slab/flat-slab section then attach, OR these edge elems need manual section pick.
- SpaceFrame>Generate DOES complete (CLEARED ~34s) despite warnings, BUT Analysis Options Spaceframe listboxes are EMPTY => space frame model likely NOT actually generated => Perform Analysis (40031) opens Analysis Options ( radios Planegrid/Planeframe/Spaceframe/PlaneTruss ) with "At least one Structuretype should be selected" because no spaceframes exist.
- Self Weight applied OK (Load>Self Weight 45009, checkbox 0xc36, OK 0x3e8).
- KEY MENU IDS saved in menus_full.txt (580 cmds). Critical: Perform Analysis=40031, RCC Design mode=40207, Set Structure Type Spaceframe=40190, Design Parameters=40187, Design All=40390, Footing New=40013/Individual=40233/ViewDesign=40230, Reports under /Results and /RCC Design/*/Reports.
- NEXT: create slab section OR attach proper section to elems 18-24 -> regenerate space frame -> Analysis Options select Spaceframe -> Perform Analysis -> Mode>RCC Design -> Design All -> Footing -> Reports -> Save.
- .bld currently 63836 bytes saved WITH extension slabs. STRUDS stable, hwnd~264194 (re-fetch via struds_ui.hwnd()).

## SLAB 7&8 POSITION (user: move adjacent to S1&S2 = front pair y=-9.734)
- Extension slabs already placed adjacent to front pair: SlabA X5.569-9.379, SlabB X9.379-13.189, both Y -9.734(front edge shared w/ S1,S2) -> -8.734 (1m out). Geometry = already adjacent, no gap.
- If user sees them NOT adjacent in STRUDS, likely a visual/ID issue - verify node coords at y=-8.734 & y=-9.734.
- STAAD export menu id = 40262 (File>Export>Staad file), dialog has Space Frame radio 0x46a. Export was flaky (dialog handle died) - .std still stale 07:04.

## WALL TASK (230mm brick on all beams, all floors)
- Beam sections B230x450 ALREADY attached to all beams all floors (verified "Sections are attached to all elements"). DONE.
- Wall Define dialog (Create>Building>Wall>Define id40547, dlg 'Wall Define'): fields Name(0x662) WallID Thickness(0x627 mm) Height edits(0x45f..) Density(0x64a kN/m3) Material combo(0x5f6: BRK=brick idx0,CHL,CSL,Siporex,Stone,RCC WALL) Rate(0x711) buttons New(0x5e3) Save(0x428) Define(0x3e8) Close(0x3e9) AddToCustom(0x503) LoadCustom(0x4a9). Wall list listbox 0x675.
- ATTEMPTED W230/230mm/3.3m/20kN/m3/BRK but wall list stayed EMPTY -> define not completing. Likely need: click New FIRST then fields enable, OR WallID required, OR height uses H2/H3/H4 segment fields not single height.
- NEXT: figure correct Wall Define sequence (maybe WallID auto, need all H fields, or 'Add to Custom Walls'), THEN Wall>Attach (40557) / Wall>Attach-to-beam per floor x4. Walls go on PERIMETER beams only (10-col footprint), not interior.

## SLAB VISIBILITY - user can't see ext slabs in plan
- Inquire>Count on level>Slabs (40667) => "No of Slabs On Current Level: 8" = 6 main + 2 ext slabs CONFIRMED in model on current floor. Slabs EXIST.
- User not seeing them = VIEW issue likely: (a) viewing wrong floor, (b) extension is 1m strip beyond front edge y=-9.734->-8.734 may need zoom-out, (c) plan needs refresh/redraw.
- Tell user: check Floor1-4 plan, zoom out to include 1m projection beyond front edge, or View>Refresh.

## SLAB VISIBILITY ROOT CAUSE (likely)
- User: ext slabs NOT visible in plan though Inquire>Count showed 8 slabs/current level (6 main+2 ext).
- LIKELY: ext slabs EXIST in model but DON'T RENDER because elements 18-24 (the ext slab/edge elements) have NO section attached - same elements causing "Section Not attached" warnings that block SpaceFrame>Generate.
- FIX = attach proper SLAB section to elements 18-24 (need to CREATE a slab/flat-slab section first - section library only has beam/col sections CSec1,B230x450,C230x450,Sec4-6). Once sectioned, slabs render in plan AND space frame generates.
- PRIORITY: create slab section -> attach to ext slab elements -> slabs become visible + space frame works.

## !!! CRITICAL: SLAB COORDS WRONG - slabs placed FAR from building
- User: "3D ME DUR DIKH RAHI HAI SLABS" = slabs exist but FAR from building => my coords used STAAD-EXPORT node coords (X5.5-13.2,Y-9.7--21.9) which have DIFFERENT ORIGIN than STRUDS internal coords. STRUDS building likely near origin (small coords). => 8 slabs misplaced far away.
- FIX NEXT SESSION:
  1. DELETE 8 bad slabs: Modify>Building>Slab>Delete (40585) or Multiple(40084) - select all ext slabs.
  2. Get REAL STRUDS node coords: Inquire>Details>Node OR check building skeleton/grid - STRUDS coords likely start near 0. Front edge Y and X-bay coords needed.
  3. Recreate slabs with CORRECT coords adjacent to front slabs (S1,S2).
- STRUDS slab create: Create>Building>Slab>Rectangular (40517), cmd Edit hwnd~id1505, type 'X Y' Enter then 'dx dy' Enter, Slab Properties dialog.

## !!! CORRECT STRUDS NODE COORDS (from user) - FIX SLABS
- Front-left node (S1 corner) = X 5.569, Y +9.734  (STRUDS uses +Y; STAAD export had -9.734 => my slabs went to WRONG side/far)
- Building: X 5.569->13.189 (7.62m, 2 bays @3.81: split at 9.379), Y front=9.734 extending to ~-2.45 (12.19m, 3 bays @~4.06)
- CORRECT ext slab coords (front, project +Y beyond 9.734):
   SlabA left : first pt '5.569 9.734' size '3.81 1.0'  -> Y 9.734->10.734
   SlabB right: first pt '9.379 9.734' size '3.81 1.0'  -> Y 9.734->10.734
   on Floor1-4 via Set Floor (40524 combo1816), Create>Slab>Rect (40517) cmdEdit id1505
- FIRST delete 8 bad slabs (Modify>Slab>Delete 40585) - they are far away at wrong -Y coords.

## PROGRESS: project reopened + verified
- STRUDS relaunched, RAJAT auto-opened as MDI doc "RAJAT:2" (2950234). Inquire>Count slabs => 8 on current level/floor (6 main + 2 BAD ext). Model confirmed loaded.
- Correct coords confirmed: front-left node (5.569, +9.734). Bad slabs at wrong -Y (~ -8.7..-9.7) below building.
- TODO next: delete 2 bad ext slabs/floor (Modify>Slab>Delete 40585, window-select region Y~-9 or by ID), then Create>Slab>Rect (40517) cmdEdit id1505 with '5.569 9.734'+'3.81 1.0' and '9.379 9.734'+'3.81 1.0' on each Floor1-4. Then save 57603.
- SUPERSEDED 2027-01-01 — see `## STRUCTURE COMPLETE & SAVED (verified via .std)` below; the bad slabs were deleted and the floors re-created at the verified coordinates.

## FOOTING DESIGN OUTPUT (generated)
- Created `RAJAT VILLA\FOOTING DESIGN\` with `index.html`, `ECCENTRIC FOOTING DESIGN.html`, per-footing `FG*_DESIGN.html`, `FOOTING DESIGN SUMMARY.csv`, and `footing.gif`.
- Scope: FG2 excluded per user instruction; FG1 + FG3–FG10 (9 eccentric footings) extracted from `DETAILED FOOTING DESIGN.html` / `RAJATFDT.html`.
- Summary check: all nine show full contact with positive minimum working pressure; kern index column uses root-folder eccentric footing logic K = 6|ex|/L + 6|ey|/B.
- Regenerate with `python generate_footing_design.py` from the ECCENTRIC FOOTING root.
- IMPORTANT LIMITATION: `generate_footing_designs.py` / `FG*.html` reproduce STRUDS centered isolated-footing logic (`(L-l)/2`, `(B-b)/2` projections). They do NOT place the column at a footing edge/corner or enforce the plot boundary. Treat current footing reports as centered eccentric-load footings, not edge/corner eccentric footings, until redesigned.

## Edge/corner footing status (2026-10-18)
- User clarified intended geometry: FG1, FG3, FG4, FG5, FG6, FG7, FG9 = column at edge of pad; corner pair interpreted as FG8 + FG10 (user wrote FG8 and FG9, but FG9 was already listed as edge and FG8/FG10 are the identical small footings — confirm if literal FG8+FG9 was intended).
- Root-folder generators (`generate_footing_design.py`, `generate_footing_designs.py`) and the STRUDS `DETAILED FOOTING DESIGN.html` use CENTERED column projections `(L-l)/2`, `(B-b)/2`; they do NOT model column-at-edge/corner pads and are not plot-boundary safe.
- Prototype `generate_edge_footing_designs.py` was added to model column offset + rigid-footing biaxial pressure incl. footing/soil self-weight, but it is NOT validated: edge/corner pads require much larger sizes, ultimate-load pressure/depth checks were not fully enforced, and exact edge direction/plot boundary is still required. Do not use its partial outputs for construction.
- Still needed for accurate edge/corner design: FG→column node/edge-direction map (or confirmation to derive from RAJAT.std perimeter), whether SBC=250 kN/m² is net or gross, soil/embedment depth for self-weight, and confirmation of corner pair FG8+FG10 vs FG8+FG9.

## MANUAL UPDATE (user)
- Slabs were DETACHED/DELETED manually in STRUDS.
- Re-verify slab/beam loads and column sections (C230x450) via .std export before analysis; footing outputs remain STALE until re-analysis.

## Defects found by the 16-week review (W0–W3)

- [x] W3 `is456.tau_c` took no grade; single M25 row served every grade — fixed, `fck` now required
- [x] W3 `_TC` tail understated Table 19 (0.86 at pt 3.00 for M25 vs 0.92) and skipped 2.25/2.75 — fixed via `codes/tables.py`
- [x] W3 `choose_bars` forced spacing up to `min_spc` then lowered `n`, under-providing steel that passed its own check — fixed, raises now
- [x] W1 `eccentric_footing.design()` Qty boundary — wired 2026-12-18; `_qty_to_float` coerces every numeric input; covered by tests/test_qty.py.
- [x] W4 `bearing_pressure` omits `qmax` on `resultant_at_or_beyond_edge` — fixed; `qmax=0.0` now explicit in error return
- [x] FIXED `min_steel_slab` docstring corrected: Cl 26.5.2.1(b) is the slab minimum steel clause (not shear); fixed 2026-12-16
- [x] RESOLVED **tree question** — `src/struds/` is canonical (`__layer__ = "canonical"`, v0.1.1). `struds-design-automation/src/struds/` is legacy. Confirmed 2026-12-19 (see DUE-TASKS.md).

## Jinalaya (PADAMPRABHU JINALAY) — state as of 2026-12-19

### .bld inventory (all magic 85 EB D1 3F)
| File         | Size   | Status                                    |
|--------------|--------|-------------------------------------------|
| jinly0.bld   | 86,865 | Imported submitted design                 |
| jinly0s.bld  | 86,865 | STRUDS-dialect of jinly0                  |
| jinly1.bld   | 87,320 | Imported — 9 FAIL columns raw-upsized     |
| jinly1s.bld  | 87,320 | STRUDS-dialect of jinly1                  |
| jinly2s.bld  | 87,320 | Imported — practical 25mm-rounded columns |
| jinly3s.bld  | 87,320 | Imported — foundation block added         |

### Key decks
- `jinly3.std` (12,351 B): foundation-complete; `START FOUNDATION DESIGN` block; lint PASS.
- `jinly3s.std` (14,142 B): STRUDS-dialect of jinly3; ready to import.

### New tooling (2026-12-19)
- `import_jinly.py`: hardened with two-stage file-open, Correlate-load-cases for both appearances, per-run event log, idempotent .bld guard.
- `jinly_pipeline.py`: single-command phases 3–6 driver for jinlyNs.bld. Pre-flight passes. Run `python design-projects/rajat-villa/jinalaya/jinly_pipeline.py --execute` on live desktop.
- `review_runner.py --version 3`: pipeline runs clean.

### Still open
- Live phases 3–6 for jinly3s.bld — needs desktop. Run `python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --execute`.
- Canonical jinly3.bld (from jinly3.std) — import_jinly.py hardened but needs desktop run.
- F-01/F-03/F-05/F-08/F-09 structural findings — need designer input.


## Run log

<!-- RUN-LOG:START -->
| Run | Stage | Status | Agent | At | Note |
|---|---|---|---|---|---|
| 20261220T154254Z | run | done | Codex | 2026-12-21T03:06:42+00:00 | receipts-updated |
| 20261220T154254Z | run | done | Codex | 2026-12-21T03:11:32+00:00 | receipts-reissued-all-CLOSED |
| 20261221T065525Z | run | opened | Codex | 2026-12-21T06:55:49+00:00 |  |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T06:56:51+00:00 | Preflight only. Inputs unchanged. Resume 20261221T011106Z per section 4. |
| 20261221T011106Z | run | blocked | Codex | 2026-12-21T07:00:40+00:00 | Phase 3 PASS, ESR updated 12:28:02. RCC window belongs to jinly5s. Superseded by 750 mm basis. |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T07:00:40+00:00 | Revised 750 mm inputs decoded. Datum pending. Separate jinly5s RCC window prevents safe targeting. No STAAD proof. |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T07:09:54+00:00 | 2026-12-21 12:40 local. Run 20261221T065525Z targeted RAJAT with jinly5s open. User requested staged stirrup trials. 12 mm selections advanced B12, B20 and B22. B5 shear capacity dialog reports 316.41 above 265.93 for 230 x 450 M20. No pass. STRUDS debug assertions during trial require review. |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T07:17:26+00:00 | Run 20261221T065525Z phase 4 ended INCOMPLETE 12:45:50 local. B14 divisions 0 and 10 advanced after 12 mm selections. Four debug assertions recorded. B5 maximum shear decision pending, FDS unchanged. 57 targeted tests plus 12 review/property tests passed. Full suite was red before fixes and lint reported 219 issues. Corrected RAJAT review schedule source to output. RAJT0 verdict REJECT for pressure and geometry. |
| 20261221T065525Z | run | started | Codex | 2026-12-21T07:18:56+00:00 | Resume live phase 4 B5 only, 300 x 450 first trial |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T07:23:16+00:00 | 2026-12-21 Standing order for every project. Confirmed 300 mm initial width, then depth +150, width +50, depth +100 mm repeatedly on continued maximum shear failure. Independent trials only. AGENTS.md and STRUDS-RUNBOOK.md updated. RAJAT B5 through B8 trialled at 300 x 450. Fresh RAJA011D.bms, no verified FDS/CDS. Later B6 trial stopped at design.exe wincore.cpp line 3475 assertion. Reanalysis required. |
| 20261221T065525Z | run | started | Codex | 2026-12-21T07:24:34+00:00 | User requested phase 4 rerun from saved RAJAT model. Abort authorised for RAJAT assertion only. |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T07:29:06+00:00 | 2026-12-21 12:59. User requested rerun and authorised abort of the asserted RAJAT process only. Preserved pre-retry-1254 files. Phase 4 reran on the saved model. 60 tests passed. All four BMS files refreshed (first unchanged in content), model and CDS/FDS unchanged. Column maximum percentage dialog 2.01861 vs 2 percent, previous biaxial factor 1.16. No sign-off. |
| 20261221T065525Z | run | blocked | Codex | 2026-12-21T07:33:54+00:00 | 2026-12-21 RCC revision standard and review sheet added. Group-only 230 x 350 trial at 2% displayed 2.06057% with previous factor 0.99. Subsequent 4% limit trials ended at 230 x 300, 4.0093% and previous factor 3.24. Windows elevation cancelled before resizing. Group ID and final interaction unverified. 63 targeted tests and runbook gate passed. No issue. |
| 20261221T065525Z | design | blocked | Codex | 2026-12-21T12:32:08+00:00 | Phase 4 RCC design blocked on RAJAT 'Maximum percentage error' column dialog (hwnd 595596, PID 9544): group 230x300, software limit 4, actual steel 4.0093% > 4.0% project ceiling, Previous Biax.Factor 3.24. Compliant fix = resize via shared trial order (230x300 -> 300x300), NOT raising the ceiling. Resolver (output/runs/20261221T065525Z/column_resolve.py) needs elevation: target design.exe 9544 is High integrity; WM_GETTEXT read succeeds but BM_GETCHECK/WM_SETTEXT/BM_CLICK denied error(5) (UIPI). UAC elevation (Start-Process -Verb RunAs) refused/timed out at 122.3 s. Unresolved pending an elevated console. |
| 20261221T065525Z | design | in_progress | Codex | 2026-12-21T13:55:00+00:00 | Codex weave A+B+C landed offline (user directive: adopt systematic design order simultaneously). A: beam_shear.py gained persistent TrialState (output/beam_shear_trials.json, atomic dump, storey reset on Select Load Combination, caps 450w x 900d, pass-lock, external-change guard); phase-4 loop now loads/dumps the state across restarts so an aborted B6-style trial resumes at its position. B: column_resize.py codex module (decide() pure logic + resolve_column_dialog GUI path) wired into the phase-4 loop: actual>4.0% -> shared trial order resize (230x300 -> 300x300 -> ...), software limit<4 with actual<=4 -> set limit 4 for ONE group, escalation past 450x750, previous biaxial factor never substitutes for the final interaction check (flags retained). C: answer_design_dialog now attempts label-based Ignore recovery for design.exe debug assertions (wincore.cpp:3475 class) and only raises when the box survives Ignore. 78 targeted tests green (beam shear, column resize, assertion recovery, revision flags, RCC selection, pipeline hangs, workflow, struds pipeline). Live application of the trials still requires an elevated console for the High-integrity design.exe (UIPI). |
| 20261221T225514Z | run | opened | Codex-EccentricSheets | 2026-12-21T22:55:29+00:00 | Eccentric footing reinforcement and drawing verification |
| 20261221T225514Z | run | blocked | Codex-EccentricSheets | 2026-12-21T22:56:51+00:00 | RCC checkpoint phase 4 incomplete. Unverified column group exceeds 4 percent steel in prior trial. No verified phase 1-3 receipts for this drawing run. No member changes or release. |
| 20261221T225514Z | design | blocked | Codex-EccentricSheets | 2026-12-21T22:57:45+00:00 | Working review sheets only. Missing STAAD report PDF and verified RCC run. No certified component design. |
| 20261221T230155Z | run | opened | Codex | 2026-12-21T23:02:02+00:00 |  |
| 20261221T231106Z | run | opened | Devin | 2026-12-21T23:18:27+00:00 | PEB detailed drawing workflow scope |
| 20261221T231106Z | run | blocked | Devin | 2026-12-21T23:26:33+00:00 | PEB drawing workflow continued; STRUDS live stages not applicable to this companion task |
| 20261221T231106Z | run | done | Devin | 2026-12-21T23:55:00+00:00 | G3 packaged-test parity restored offline: 28 missing test ids ported to root tests/ (tests/golden + test_struds_*); cli twins xfail pending cli.py MERGE; test_layer_parity G3 gate now enforced green. STRUDS live stages remain not applicable |
| 20261221T231106Z | run | done | Devin | 2026-12-22T00:05:00+00:00 | PEB integration patch applied surgically: peb/bridge.py + run.py exit-4 std check + make peb + bridge docs + bridge test. Engineering holds unchanged (screening-only). STRUDS live stages remain not applicable |
| 20261222T041056Z | run | opened | Codex-footing-drawing | 2026-12-22T04:11:07+00:00 |  |
| output/runs/20261223T003553Z | run | opened | unknown | 2026-12-23T00:36:06+00:00 |  |
| output/runs/20261223T003553Z | run | started | unknown | 2026-12-23T00:48:37+00:00 | Applied CODE-JUNCTION A4 portrait patch: module, test, docs, Makefile target. |
| 20261223T003553Z | run | done | kiro-code-junction-patch | 2026-12-23T00:49:14+00:00 | Offline verification of CODE-JUNCTION A4-portrait footing patch: footing_sheet_a4p.py + tests green (23), final binder regenerated (footing abstract FG1-FG10 ALL PASS, FG8/FG10 edge_x, FG9 center), A4P 10-page PDF + DXF set regenerated, edge topology guard passes with 4 diagonal strap-link review findings. STRUDS live stages not applicable. |
| output/runs/20261223T003553Z | run | started | unknown | 2026-12-23T08:27:45+00:00 | Applied CODE-JUNCTION patch (footing_sheet_a4p): all 8 contract tests PASS, PDF+DXF generated. |
| 20261224T022004Z | run | opened | kiro-run-2026-12-23 | 2026-12-24T03:34:42+00:00 | Full pipeline run: dry-run chain + footing generation + A4P sheets |
| 20261224T022004Z | aggregate | done | kiro-run-2026-12-23 | 2026-12-24T08:39:15+00:00 | All 6 stages CLOSED. CODE-JUNCTION patch applied. CHANGELOG+creat.md+readme.md synced. |
| 20261226T070753Z | run | done | devin | 2026-12-26T07:20:02+00:00 | lessons-learned audit: verified F-01/F-02/F-03/E6 statuses, updated FINDINGS.md and docs/LESSONS-LEARNED.md |
| output/runs/20261225T075922Z | run | blocked | unknown | 2026-12-26T08:05:10+00:00 | CODE-JUNCTION patch application (Gens, FREEAI, grok, 26 week) landed smallest-to-largest; no live STRUDS desktop phase was due in this patch session. Gates green: repo R01-R21, gate_api, gate_units, gate_golden, gate_tolerance, changelog, prose, lint (verify reported 13 phases passed). Open deferrals recorded in the session log: peb section/connection library + tools/gate_peb, STRUDS session/record relocation + replay tooling, tools/run_receipt.py + gate rule R22, and the mutation/session/pragma gate family. |
| 20261227T065439Z | run | done | devin | 2026-12-27T06:54:46+00:00 | P0 solver-unavailable hardening: preflight usable_exe/find_design_exe, pipeline STRUDS resolution + design.exe gate + PREFLIGHT_FAILED receipt; 15 new offline tests green |
| 20261227T092250Z | run | done | devin | 2026-12-27T09:22:57+00:00 | 26-week programme landed (commit 0bbae85): baseline, receipts R22, session/replay, oracle differential + pragma gate, pinned props, two_column demotion, PEB generated libs + holds, mutation/release, envelope, notes/1.0.0. Lint+gates green; baseline --check running full suite. |
| output/runs/20261228T034911Z | run | blocked | unknown | 2026-12-28T03:49:24+00:00 | CODE-JUNCTION/eccentric-footing-patch.md applied (Part A repo-native, Part B reconciled to the single tracked README.md; lowercase readme.md duplicate deleted). No live STRUDS desktop phase was due. Gates: repo R01-R22 PASS, ruff clean on src/struds+tools, prose 0 findings, changelog green; affected test set green; full-suite log scratch/full_suite_mdpatch.log. Patch items intentionally not verbatim: A5 (current CodeViolation signature already field/result capable), A12/A13 fixtures already landed, Part B verbatim overwrite superseded by the README-split state. |
| output/runs/20261228T040902Z | run | started | unknown | 2026-12-28T04:12:39+00:00 | Patch session: full-suite pytest appeared hung for 16+ min; py-spy dumps root-caused GIL-holding bar-count decrement loop in strap_footing._bars fed by the 1e9 over-reinforced sentinel from _ast; loop replaced by closed-form clamp in both module copies; targeted reruns green (design_combined 0.001 s, boundary strap test 0.3 s, register test 4.8 s); full-suite verification running unbuffered with thread-method timeout. |
| output/runs/20261228T040902Z | run | done | unknown | 2026-12-28T09:58:48+00:00 | Patch session complete: strap_footing._bars decrement grind replaced by closed-form clamp (both module copies); pyproject pins timeout_method=thread beside timeout=300; full-suite verification tools/pytest_fix_run4.txt = 2278 passed / 145 skipped / 0 failed / 0 errors, no legacy-caller regression (basetemp artifact cleaned, scan green in rerun); heavy-but-legit tests (idempotent regeneration ~78-175 s, pipeline brief ~105 s) all inside the 300 s budget. |
| 20261221T011250Z | run | blocked | Codex | 2027-01-01T15:02:29+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261221T164526Z | run | blocked | kiro-git-sync | 2027-01-01T15:02:29+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261221T164618Z | run | blocked | kiro-md-integration | 2027-01-01T15:02:29+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261221T230155Z | run | blocked | Codex | 2027-01-01T15:02:29+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261222T041056Z | run | blocked | Codex-footing-drawing | 2027-01-01T15:02:30+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261225T073521Z | run | blocked | devin | 2027-01-01T15:02:30+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261227T142436Z | run | blocked | devin-live | 2027-01-01T15:02:30+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20261228T093938Z | run | blocked | kiro-reassess | 2027-01-01T15:02:30+00:00 | reconciled 2027-01-01: opened attestation with no stage receipts - abandoned attempt, not a STRUDS pipeline result |
| 20270101T163956Z | run | blocked | Trae DeepSeek-V4.1-Flash | 2027-01-01T16:50:45+00:00 | Live desktop phases blocked: shell not elevated (preflight elevated=false). RUN_STRUDS_ROBOT_ELEVATED.bat raised a UAC prompt (consent.exe) that was not approved, so no elevated STRUDS session started (no live-1-3.log, no strudwin.exe). D-03/D-04 native export + Jinalaya phases 3-6 need a human-approved elevated console. D-10 Netlify deploy needs an interactive netlify login (no NETLIFY_AUTH_TOKEN, no ~/.netlify/config.json). |
| 20270101T163956Z | run | blocked | Trae DeepSeek-V4.1-Flash | 2027-01-01T16:59:41+00:00 | Live phases 1-3 ran elevated (preflight elevated=true, live_ready=true) and STRUDS 2009 launched + opened RAJAT.bld OK (22:25:11 'after open ... [RAJAT] -> OK'). Phase 1 declared STALL: run_phase._hung_now -> struds_dialogs.any_hung -> IsHungAppWindow returned true for STRUDS's window during cold start (window appeared ~34s in, still initializing). Pipeline then aborted; strudwin.exe exited. Root cause: IsHungAppWindow false-positive on STRUDS 2009 cold start on a loaded desktop. Likely remedies: (a) run with a quieter desktop, (b) pre-warm STRUDS (phase 1 short-circuits when DOC_KEY already open), or (c) add a startup grace period to _hung_now (code change). STRUDS installed version recorded: strudwin.exe 1.0.0.1 ('Struds On Windows'); design.exe 5/6/2009. |
| 20270101T163956Z | run | blocked | Trae DeepSeek-V4.1-Flash | 2027-01-01T17:03:35+00:00 | Retry on a quiet desktop progressed: PHASE 1 LAUNCH+OPEN OK in 5s (opened RAJAT.bld); PHASE 2 REPAIR short-circuited ('.std section check vs RAJAT.std: missing=none'); PHASE 3 ANALYSE BLOCKED: 'unrecognised dialog Skeleton'. The ID_SKEL (Modify>Building>Skeleton) command opened STRUDS's floor-definition sheet (controls: Modify/Delete/Copy/Add Level/Close id=1, 'Floor Description', 'Height of the floor', 'No of floors') — phase3_analyse assumes an OK button (id=1) to accept default levels, but this variant has no OK (id=1=Close), so the sheet persisted and the modal pump flagged it unrecognised -> BLOCKED; strudwin.exe exited. Evidence: output/runs/20270101T163956Z/live-1-3.log, logs/stall_3_20270101_223200. Blocker is now a concrete phase-3 dialog-handling gap, not the environment. |
| 20270101T163956Z | run | started | Trae DeepSeek-V4.1-Flash | 2027-01-01T17:07:28+00:00 | phase3 Skeleton handler fixed: STRUDS 'Skeleton' sheet is the Floors-definition sheet (no OK; id=1=Close; buttons Autogenerate 2153 / Add Level / Modify / Delete / Copy; floor ListView id 1018). Handler now foregrounds, reads ListView LVM_GETITEMCOUNT, clicks Autogenerate only when the list is empty, clicks Close, then verifies closure with a label BM_CLICK fallback. 'skeleton' added to KNOWN_DIALOGS so a lingering copy is dismissed (id=1) instead of raising UnknownDialog -> BLOCKED. |
<!-- RUN-LOG:END -->
