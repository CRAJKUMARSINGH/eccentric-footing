# HANG_REPORT.md — STRUDS automation stall locations

Generated: 2026-12-19  
Source: code audit of `run_struds_pipeline.py`, session logs in `creat.md`/`readme.md`,
and `CODE-JUNCTION/TRAE_PROMPT_fix_struds_hangs.md`.

> **No live desktop run was performed for this report.** Stack traces are
> reconstructed from code paths and log evidence. Confirm with `scripts/repro_hang.py`
> on the target Windows machine.

---

## Hang 1 — Phase 2 (Attach Section): MFC Debug Assertion dialog

**Location:** `run_struds_pipeline.attach_section()`, floor loop inner body.

**Trigger:** After clicking the Range or ALL button on the Attach Section dialog,
STRUDS raises `Microsoft Visual C++ Debug Library — Debug Assertion Failed —
afxwin2.inl Line 39 — ASSERT(::IsWindow(m_hWnd))`.

**Root cause (confirmed from log evidence):**  
The `dismiss()` function used numeric control ID 5 as the "Ignore" button. In
at least one build of STRUDS 2009, ID 5 maps to `&Abort`. Clicking Abort kills
`strudwin.exe`. Every subsequent `PostMessage` then returns `error(5) Access is denied`
because the process is gone.

**Code path:**
```
phase2_repair()
  → attach_section() floor 2
    → click_ctrl(dlg, ATTACH_SEC_ALL)
    → dismiss(6, stop_unknown=False, exclude={dlg})
      → handle_assertions()
        → ctrl(hit, 5)         ← ID 5 may be Abort, not Ignore
        → win32gui.SendMessage(ignore_btn, BM_CLICK, 0, 0)
        → STRUDS dies
```

**Current fix status:** `handle_assertions()` now uses `BM_CLICK` to `ctrl(hit, 5)`.
`exclude={dlg}` prevents the working Attach Section dialog from being closed.
**Remaining gap:** button ID 5 is still used. Must be replaced with label-based
selection via `struds_dialogs.choose_button(["ignore"])` (see HANDOFF.md).

**Regression test:** `tests/test_pipeline_hangs.py::test_mfc_assertion_ignore_not_abort`

---

## Hang 2 — Phase 3 / Phase 4 transition: `rcc_window()` timeout

**Location:** `run_struds_pipeline.phase4_design()` → `rcc_window(timeout=35)`.

**Trigger:** Mode→RCC is posted to `strudwin.exe`. STRUDS spawns `design.exe`
and exits. `rcc_window()` polls for a window with `"mode-rcc design"` in the
title for up to 35 s. If `design.exe` raises the legacy Excel ODBC driver warning
dialog before its main window is fully created, the poll finds neither the dialog
(wrong title) nor the main window (not yet visible), and returns `None`.
Phase 4 then returns `False` immediately with `"RCC Design window did not become available"`.

**Code path:**
```
phase4_design()
  → rcc_window(timeout=35)
    → find_rcc_window(timeout=3)  ← misses design.exe Excel ODBC warning
    → wait_for_rcc_window(parent_pid, timeout=35)
      ← polls every 0.5 s; Excel ODBC dialog disables main window
      ← IsWindowEnabled check excluded (comment says this is intentional)
      ← but answer_design_dialog() may not see the dialog in time
    → returns None after 35 s
```

**Current fix status:** `answer_design_dialog()` handles the Excel ODBC warning.
`find_rcc_window()` does not require `IsWindowEnabled`. The 35 s timeout has been
sufficient in practice. **Remaining gap:** if the Excel warning appears *before*
`design.exe`'s main window is registered (i.e. in the first 0–2 s of its startup),
`design_exe_pids()` may return an empty set and the warning goes unacknowledged.

**Regression test:** `tests/test_pipeline_hangs.py::test_phase4_rcc_window_not_found`

---

## Hang 3 — Phase 1 / Import: STRUDS exits 1–2 s after "Loading Building File"

**Location:** `import_jinly.py` / `phase1_launch()` → `_open_file_dialog()`.

**Trigger:** `.std` file is submitted to the STRUDS STAAD importer. STRUDS reads
the first line, fails to find the mandatory `STAAD SPACE <name>` analysis-type
header, rejects `MEMBER INCIDENCES` as an invalid command, and exits cleanly
with an error. The session log shows `"Loading Building File"` for 1–2 s, then
the window disappears. No `.bld` is written; a 0-byte file may be left behind.

**Observed variants:**
- `UNIT METER KNS` → importer rejects it (should be `UNIT METER KN`)
- Negative joint Y coordinates → `"Support node should be at zero level"` assert
- `MEMBER INCIDENCES` (plural) in some tools → importer treats as unknown command

**Code path:**
```
import_jinly.py → submit jinlyNs.std
  strudwin.exe STAAD importer reads line 1
    no "STAAD SPACE" → rejects MEMBER INCIDENCES
    exits with error; .bld = 0 bytes or absent
```

**Current fix status:** `jinalaya.struds_ready()` applies all four patches.
`jinly_lint.py` pre-flight checks the deck before import. `struds_session.atomic_write_bytes`
(HANDOFF.md) will prevent the 0-byte file.

**Regression test:** `tests/test_pipeline_hangs.py::test_import_exit_on_missing_header`

---

## Summary table

| # | Phase | Symptom | Root cause | Fix status | Regression test |
|---|---|---|---|---|---|
| 1 | 2 (Attach) | `ASSERT(::IsWindow(m_hWnd))` kills STRUDS | Button ID 5 = Abort in some builds | Partial — still uses ID 5 | `test_mfc_assertion_ignore_not_abort` |
| 2 | 4 (Design) | `RCC Design window did not become available` | Excel ODBC warning before main window registered | Partial — 35 s timeout | `test_phase4_rcc_window_not_found` |
| 3 | 1/Import | STRUDS exits silently, 0-byte .bld | Missing STAAD SPACE header / bad units / negative Y | Done — `struds_ready()` + pre-flight | `test_import_exit_on_missing_header` |

---

## How to confirm with live desktop

```bat
rem Install faulthandler instrumentation first (repro_hang.py)
python scripts/repro_hang.py --phase 2 --building jinly --version 3s --execute

rem Tail the stall log
Get-Content struds_pipeline_log.txt -Tail 100 -Wait
```

See `design-projects/rajat-villa/jinalaya/STALL_GUIDE.md` for the four-item stall report format.
