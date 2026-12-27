# AUTOMATION_FAILURE_REGISTER.md

Persistent register of every observed **STRUDS 2009 (`strudwin.exe`) automation
failure** in this repository — hang, stall, silent crash, wrong-target click and
file corruption — with the triggering operation, GUI evidence, root cause, the
corrective change and the regression test that guards it.

Created by applying `CODE-JUNCTION/Ec chat.txt` (MASTER ENGINEERING DIRECTIVE,
Stage 1 defect register + section-3 recommendation). Keep this file current:
**every new automation failure gets a row here before its fix is merged.**

> Scope note. STRUDS can be *busy*, *waiting on a modal dialog*, or *crashed*
> independently of the Python controller. A responsive Python process is **not**
> evidence of successful analysis. Workflow completion is therefore judged on
> **output verification** (fresh file with a newer mtime than the input), never
> on "a button was clicked".
>
> Native-execution status: no live desktop STRUDS run was performed while
> producing this register. Live rows are marked `PARTIAL` / `UNVERIFIED`; the
> Windows-side procedure to confirm them is in `docs/HANG_REPORT.md` and
> `design-projects/rajat-villa/jinalaya/STALL_GUIDE.md`.

---

## Failure-mechanism taxonomy

`CODE-JUNCTION/Ec chat.txt` §B2 lists twelve candidate mechanisms. Each register
row cites the mechanism(s) it exercises.

| M# | Mechanism | Where it is handled now |
|----|-----------|--------------------------|
| M1 | GUI message posted but not processed | `struds_ui.ensure_foreground_and_enabled` (restore+foreground before every click) |
| M2 | Modal dialog blocks the main window | `struds_ui.ModalWatcher` + `struds_dialogs.handle_dialogs` |
| M3 | Modeless dialog left open | `struds_ui.close_stuck_dialog` (dialog only, never the app) |
| M4 | Window handle invalid after dialog close | `struds_ui.settle_reacquire` (re-acquire HWND after each dialog point) |
| M5 | App alive but document not ready | `stable()/alive()` gate on the model window title + `ensure_open()` |
| M6 | Wrong control id / changed dialog structure | `struds_dialogs.choose_button` — select by **label text**, never numeric id |
| M7 | Fixed sleep wrong | bounded polling + `struds_dialogs.PHASE_TIMEOUTS` deadlines |
| M8 | Success detected by window existence only | output-verification gate (fresh mtime) per phase |
| M9 | Compute still running when next command issued | phase deadline + `PipelineStage` heartbeat |
| M10 | Retry repeats a partially completed op | idempotent recovery / checkpoints (`scripts/repro_hang.py`, `design-projects/rajat-villa/jinalaya/jinly_runner.py`) |
| M11 | Concurrent writers corrupt a shared BLD/STD | `struds_session.SessionLock` + `atomic_write_bytes` |
| M12 | Swallowed exception looks like success | phase returns explicit bool/status; `Never silently ignore` (rule L.5) |

---

## Register

### AFR-01 — Phase 2 Attach Section: MFC Debug Assertion kills `strudwin.exe`

| Field | Value |
|---|---|
| **First observed** | Phase-2 Attach Section, floor loop |
| **Phase** | 2 REPAIR (attach B230x450 to beams / C230x450 to columns) |
| **Triggering operation** | Click Range/ALL on the *Attach Section* dialog |
| **GUI evidence** | `Microsoft Visual C++ Debug Library` — *Debug Assertion Failed* — `afxwin2.inl Line 39 — ASSERT(::IsWindow(m_hWnd))`; then every later `PostMessage` returns `error(5) Access is denied` |
| **Mechanisms** | M4, M6, M12 |
| **Root cause** | The dismissal code used numeric control **id 5** as "Ignore". In some STRUDS 2009 builds id 5 is `&Abort`. Clicking Abort terminates `strudwin.exe`; the process is gone, so every subsequent post fails with `Access is denied`. |
| **Corrective change** | `struds_dialogs.choose_button(..., forbidden=("abort",))` selects the button by **label text**; `struds_ui.handle_mfc_assertion` clicks Ignore→Retry **by label** and never Abort/Enter; `exclude={dlg}` keeps the working Attach Section dialog open. |
| **Regression test** | `tests/test_pipeline_hangs.py::TestMFCAssertionButtonByLabel`, `tests/test_struds_ui_hardening.py::test_handle_mfc_assertion_clicks_ignore_not_abort`, `...::test_handle_mfc_assertion_never_clicks_abort_only` |
| **Status** | **FIXED** (offline-verified) — live re-run pending |

### AFR-02 — Phase 4 RCC Design: `rcc_window()` 35 s timeout, design never starts

| Field | Value |
|---|---|
| **First observed** | Mode→RCC Design hand-off from `strudwin.exe` to `design.exe` |
| **Phase** | 4 DESIGN (Design Parameters → Design All) |
| **Triggering operation** | Post `Mode>RCC Design`; poll for the `Mode-RCC design` window |
| **GUI evidence** | `RCC Design window did not become available` / `Design Parameters did not open`; a legacy Excel ODBC driver warning dialog can appear *before* `design.exe`'s main window is registered |
| **Mechanisms** | M2, M5, M7, M8 |
| **Root cause** | `design.exe` raises the Excel ODBC error-126 warning before its main window exists; a poll keyed on the main-window title sees neither the warning (wrong title) nor the main window, and a fixed 35 s deadline expires. |
| **Corrective change** | `answer_design_dialog()` answers the design.exe modal chain (Excel ODBC warning via `SendMessageTimeout`/mouse fallback, overwrite confirm = Yes, load-combination = first + OK, Stirrup Detailing = Dia 10/leg 4 + OK, "not sufficient", MFC asserts = Ignore); `find_rcc_window()` no longer requires `IsWindowEnabled`; `struds_dialogs.PHASE_TIMEOUTS["design"] = 180 s`. |
| **Regression test** | `tests/test_pipeline_hangs.py::TestPhase4RccWindowTimeout` |
| **Status** | **PARTIAL** (offline-verified) — live re-run pending |

### AFR-03 — Import: `strudwin.exe` exits 1–2 s after "Loading Building File", 0-byte `.bld`

| Field | Value |
|---|---|
| **First observed** | `.std` submitted to the STRUDS STAAD importer |
| **Phase** | 1 LAUNCH / import |
| **Triggering operation** | Submit `jinlyNs.std` to the native STAAD importer |
| **GUI evidence** | Title briefly shows `Loading Building File`, then the window disappears; `.bld` absent or 0 bytes |
| **Mechanisms** | M8, M10, M12 |
| **Root cause** | Deck rejected before the model is built: missing mandatory `STAAD SPACE <name>` header (so `MEMBER INCIDENCES` is treated as an invalid command), wrong unit block (`UNIT METER KNS` instead of `UNIT METER KN`), or negative joint Y (`Support node should be at zero level`). |
| **Corrective change** | `jinalaya.struds_ready()` applies all four deck patches; `jinly_lint.py` pre-flights the deck; `struds_session.atomic_write_bytes` prevents a 0-byte `.bld`. |
| **Regression test** | `tests/test_pipeline_hangs.py::TestStaadImportPreprocess` |
| **Status** | **FIXED** (offline-verified) — live re-run pending |

### AFR-04 — `PostMessage error(5) 'Access is denied'`

| Field | Value |
|---|---|
| **First observed** | Immediately after AFR-01 (process already dead) and on UIPI-integrity mismatch |
| **Phase** | any |
| **Triggering operation** | Post any window message to a destroyed HWND or across an integrity level |
| **GUI evidence** | `error(5) Access is denied` in the phase log |
| **Mechanisms** | M4, M12 |
| **Root cause** | Two distinct causes need two distinct responses: (a) `strudwin.exe` was terminated (AFR-01) → nothing can be posted; (b) the controller runs at a lower integrity level than STRUDS → UIPI blocks the post. |
| **Corrective change** | `struds_ui.is_access_denied(result)` detects winerror 5; `recover_access_denied()` returns `'foreground'` when elevated and `'uia'` (rebuild the UIA wrapper) on a UIPI mismatch, using `struds_dialogs.elevation_status`. |
| **Regression test** | `tests/test_struds_ui_hardening.py::test_is_access_denied` |
| **Status** | **MITIGATED** (offline-verified) |

### AFR-05 — Indefinite hang: no bounded per-phase deadline

| Field | Value |
|---|---|
| **First observed** | Any phase whose expected dialog never appears |
| **Phase** | any |
| **Triggering operation** | Fixed long sleeps + unbounded polling loops |
| **GUI evidence** | Controller stalls with no state change; no diagnostic captured |
| **Mechanisms** | M7, M9 |
| **Root cause** | No per-operation deadline tied to the phase; a missing dialog meant the loop polled forever. |
| **Corrective change** | `struds_dialogs.PHASE_TIMEOUTS` (`attach` 90 s, `analysis`/`design`/`footing` 180 s, default 120 s) + `phase_timeout()`; `watch_stall()` raises `StallError` and dumps diagnostics; `scripts/repro_hang.PipelineStage` adds a heartbeat watchdog; regression tests use `pytest-timeout`. |
| **Regression test** | `tests/test_struds_ui_hardening.py::test_phase_deadline_values`, `tests/test_struds_dialogs.py::test_phase_timeout_defaults`, `tests/test_pipeline_hangs.py::TestPipelineStageStall` |
| **Status** | **FIXED** (offline-verified) |

### AFR-06 — Stale window handle after a dialog closes

| Field | Value |
|---|---|
| **First observed** | After any modal dialog closes |
| **Phase** | any |
| **Triggering operation** | Reuse a cached HWND after the dialog has been dismissed |
| **GUI evidence** | Silent no-op clicks, or `IsWindow` false on the cached handle |
| **Mechanisms** | M1, M4 |
| **Root cause** | STRUDS reuses/creates handles; a cached handle can be destroyed while the dialog re-appears under a new hwnd. |
| **Corrective change** | `struds_ui.settle_reacquire()` sleeps then re-acquires + re-foregrounds after every dialog point; `get_strudwin_main_hwnd()` retries 8× with exponential backoff before raising; `ensure_foreground_and_enabled()` restores and re-checks `IsWindow`/`IsWindowEnabled` before each click. |
| **Regression test** | `tests/test_struds_ui_hardening.py::test_settle_reacquire_calls_foreground`, `...::test_get_main_hwnd_retries_then_raises`, `...::test_get_main_hwnd_backoff_recovers` |
| **Status** | **FIXED** (offline-verified) |

### AFR-07 — Dismissal could close the main STRUDS window

| Field | Value |
|---|---|
| **First observed** | Recovery path when a dialog is stuck |
| **Phase** | any |
| **Triggering operation** | Force-close a modal to unblock the controller |
| **GUI evidence** | `strudwin.exe` gone after a "close stuck dialog" recovery |
| **Mechanisms** | M3, M12 |
| **Root cause** | A generic close applied to the top window could hit the main frame, not the modal dialog. |
| **Corrective change** | `struds_ui.close_stuck_dialog()` sends `WM_CLOSE` to **one dialog only** and never to the main window or the process. |
| **Regression test** | `tests/test_struds_ui_hardening.py::test_close_stuck_dialog_never_closes_main` |
| **Status** | **FIXED** (offline-verified) |

### AFR-08 — Partial / 0-byte `BLD` on a crashed write; concurrent writers

| Field | Value |
|---|---|
| **First observed** | `jinly0.bld` was left 0 bytes once |
| **Phase** | import / save |
| **Triggering operation** | Save while another writer holds the same file, or crash mid-write |
| **GUI evidence** | File present, wrong size; magic bytes absent |
| **Mechanisms** | M10, M11 |
| **Root cause** | Non-atomic write to the shared `.bld` with no single-writer guard. |
| **Corrective change** | `struds_session.atomic_write_bytes()` (temp file + `os.replace`) and `atomic_copy()`; `SessionLock(path, owner, stale_after=1800)` enforces one writer, with JSON pid/owner/host/ts and stale detection. |
| **Regression test** | `tests/test_struds_session.py` (`SessionLock` acquire/release/stale, atomic writes) |
| **Status** | **FIXED** (offline-verified) |

### AFR-09 — Convergence loop could iterate forever

| Field | Value |
|---|---|
| **First observed** | Jinalaya review resize-and-rerun loop on an always-failing member |
| **Phase** | review (offline) |
| **Triggering operation** | `converge.run()` with a member that never passes utilisation |
| **GUI evidence** | n/a (offline engine) |
| **Mechanisms** | M9, M10 |
| **Root cause** | No maximum cycle count and no volume guard; a design that cannot pass would loop without bound. |
| **Corrective change** | `converge.run(max_cycles=6)` + a `HALT_VOLUME` guard (>40 % concrete volume growth halts the loop). |
| **Regression test** | `tests/test_pipeline_hangs.py::TestConvergenceLoop` |
| **Status** | **FIXED** (offline-verified) |

---

## Open items (not yet fixed — do not silently drop)

| ID | Item | Why it matters | Status |
|----|------|----------------|--------|
| OPEN-01 | `.bld` binary format beyond magic `85 EB D1 3F` is opaque; only existence/size checked | A wrong-version `.bld` could pass validation | **NOT TESTED** (see `FINDINGS.md` F-03, `docs/STD_BLD_FORMAT.md`) |
| OPEN-02 | Single-controller lock for the **live `strudwin.exe` instance** (directive §3.3) | `run_struds_pipeline.py` and `jinly_pipeline.py` acquire `SessionLock(owner=...)` around the GUI session; `scripts/repro_hang.py` now pre-checks the lock non-destructively and fails fast (exit 11) instead of spawning children that block on it | **FIXED** (offline-verified by `tests/test_pipeline_hangs.py::TestReproHangSessionLock`) |
| OPEN-03 | Reduced punching-shear perimeter for edge/corner footings | Engineering completeness; current prototype uses the full perimeter | **NOT TESTED** (see `AGENTS.md`) |
| OPEN-04 | Excel-ODBC warning racing `design.exe` startup (§AFR-02 remaining gap) | Warning may appear before its window is enumerable | **PARTIAL** |
| OPEN-05 | Live native STRUDS integration (Test 3) | Offline mocks do **not** prove native compatibility | **BLOCKED** — `C:\STRUDWIN\strudwin.exe` exists off-PATH on this host, but an elevated (High-integrity) console is required to drive `design.exe` past UIPI (`error(5)`) |

---

## How to reproduce / confirm a row

```bat
rem Offline regression only (never touches the desktop)
python -m pytest tests/test_pipeline_hangs.py tests/test_struds_ui_hardening.py ^
                 tests/test_struds_dialogs.py tests/test_struds_session.py -q

rem Live single-phase confirmation (one phase at a time — see STALL_GUIDE)
python scripts/repro_hang.py --phase 2 --building jinly --version 3 --execute
python run_struds_pipeline.py --phase 4 --execute
Get-Content struds_pipeline_log.txt -Tail 100 -Wait
```

Add a new row immediately when a fresh failure is observed, and reference it in
`CHANGELOG.md`. Update `STATE.md` when a row's status changes.


### AFR-10 — Phase 4 RCC Design: `design.exe` MFC assertion mid shear trial (`wincore.cpp:3475`)

| Field | Value |
|---|---|
| **First observed** | RAJAT run 20261221T065525Z, B6 maximum-shear trial after the 300 x 450 step |
| **Phase** | 4 DESIGN (Design All → per-beam section trials) |
| **Triggering operation** | Applying a section trial inside the shear capacity error dialog |
| **GUI evidence** | `Debug Assertion Failed` — `wincore.cpp Line 3475` (MFC `ASSERT(IsWindow)` on a stale child HWND) |
| **Mechanisms** | M1, M4, M6 |
| **Root cause** | `design.exe` invalidates a child HWND inside the RCC trial loop; the prior `answer_design_dialog` path raised `RuntimeError` immediately, discarding the in-flight beam's trial position (state was in-memory only). |
| **Corrective change** | (1) `answer_design_dialog` now attempts label-based Ignore recovery (`handle_assertions`) and only raises when the assertion box survives Ignore; (2) `beam_shear.TrialState` persists per-beam trial position to `output/beam_shear_trials.json` (atomic dump in phase 4, also dumped in `finally`), so a rerun resumes the aborted beam at its recorded trial; (3) column trials likewise persist their decision inputs via `column_resize.resolve_column_dialog` receipts with `requires_reanalysis=True`. |
| **Regression test** | `tests/test_design_assertion_recovery.py`, `tests/test_beam_shear.py::test_trial_state_round_trips_through_disk` |
| **Status** | **MITIGATED** (offline-verified) — live re-run pending on an elevated console (UIPI, see AFR-04) |

## Machine-readable regression table

One row per `### AFR-NN` section. `Scenario` names a
`tests/fakes/fake_solver.py` scenario; `Expected` is the pipeline exit code.
Rows with `FIXED` must keep a scenario + expected code
(`tests/test_afr_regressions.py` enforces this).

| ID | Symptom | Status | Scenario | Expected | Test | P0 |
|---|---|---|---|---|---|---|
| AFR-01 | MFC Debug Assertion kills strudwin.exe (floor2) | FIXED | mfc_assert_floor2 | 15 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-02 | rcc_window() 35 s timeout, design never starts | PARTIAL | hang | 14 | tests/test_afr_regressions.py::test_open_afr_row | P0 |
| AFR-03 | strudwin.exe exits after Loading Building File, 0-byte .bld | FIXED | bld_zero_byte | 13 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-04 | PostMessage error(5) Access is denied | MITIGATED | access_denied | 16 | tests/test_afr_regressions.py::test_open_afr_row | P0 |
| AFR-05 | Indefinite hang: no bounded per-phase deadline | FIXED | hang | 14 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-06 | Stale window handle after a dialog closes | FIXED | window_lost | 0 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-07 | Dismissal could close the main STRUDS window | FIXED | benign_modal | 0 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-08 | Partial / 0-byte BLD on crashed write; concurrent writers | FIXED | bld_zero_byte | 13 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-09 | Convergence loop could iterate forever | FIXED | convergence_loop | 18 | tests/test_afr_regressions.py::test_open_afr_row |  |
| AFR-10 | design.exe MFC assertion mid shear trial (wincore.cpp:3475) | MITIGATED | mfc_assert_floor2 | 15 | tests/test_afr_regressions.py::test_open_afr_row |  |
