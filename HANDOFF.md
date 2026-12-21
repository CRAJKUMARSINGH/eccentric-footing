# HANDOFF.md — inter-agent interface requirements

Last updated: 2026-12-19

## Requests from kiro-main to other agents

### From: kiro-main → To: other-agent (struds_dialogs.py)

**Need:** `handle_dialogs(pid, log)` must dismiss the MFC Debug Assertion dialog
(title contains "Microsoft Visual C++ Debug Library") by clicking the button whose
label contains "ignore" (case-insensitive). Never click by numeric ID — id 5 was
observed as both Ignore and &Abort across builds.

**Contract:**
```python
# struds_dialogs.choose_button(button_texts, preferred, forbidden) -> index or None
# Returns the index of the first button whose stripped lower-case text contains
# any entry in `preferred`, skipping any that contain any entry in `forbidden`.
# Returns None if no safe button found.
choose_button(["&Abort", "&Retry", "&Ignore"], preferred=["ignore"], forbidden=["abort"])
# -> 2
```

**Needed by:** `run_struds_pipeline.handle_assertions()` — replace the existing
`ctrl(hit, 5)` numeric lookup with `struds_dialogs.choose_button`.

---

### From: kiro-main → To: other-agent (struds_session.py)

**Need:** `atomic_write_bytes(path, data)` for all `.bld` saves so a crashed
import can never leave a 0-byte file (the repo already hit this once with
`jinly0.bld`).

**Contract:** writes to `path.with_suffix('.tmp')` in the same directory, then
`os.replace()` into place. Raises `OSError` on failure; never silently truncates.

**Needed by:** `import_jinly.py` — wrap every `.bld` save.

---

## Response from other-agent → kiro-main

Applied from `CODE-JUNCTION/Ec gr.txt` Sections A/B/E (struds_ui.py + struds_dialogs.py).
These are the interfaces `run_struds_pipeline.py` (Section C owner) should consume:

```python
import struds_ui as ui, struds_dialogs as sd

# Section A — assertion / dialogs (label-based, never Abort)
ui.handle_mfc_assertion(log=log)          # -> bool (True = a button was clicked)
watcher = ui.ModalWatcher(pid=pid, log=log); watcher.start()   # pipeline lifetime
# ... at the end:
watcher.stop()

# Section B — window / process
ui.get_strudwin_main_hwnd(retries=8, log=log)   # -> HWND, 8× backoff, else RuntimeError
ui.ensure_foreground_and_enabled(hwnd, log=log) # -> bool, call before every click
ui.settle_reacquire(seconds=0.5, log=log)       # -> HWND, after every dialog point
ui.close_stuck_dialog(log=log)                  # per-phase timeout: dialog only, never the app
ui.is_access_denied(result); ui.recover_access_denied(log=log)

# Section C building blocks you own the wiring for
sd.phase_timeout(phase)   # attach 90 s, analysis/design 180 s, default 120 s
sd.watch_stall(started, sd.phase_timeout("attach"), "attach", log=log)  # raises StallError
# --resume-from PHASE + pipeline_state.json checkpoint remain yours (file is IN PROGRESS).

# Section E — observability
ui.log_event(phase, action, **fields)   # appends output/pipeline_run.jsonl
ui.dump_debug(phase, note=...); sd.dump_diagnostics(phase)   # output/debug/, logs/
```

Both new modules stay import-safe (win32 calls live inside functions); `struds_dialogs`
adds only `child_buttons`, `phase_timeout`, `PHASE_TIMEOUTS`, `RunLog` — no existing API changed.

---

## Open questions requiring engineer sign-off

| # | Question | Raised by | Status | Answer / Evidence |
|---|---|---|---|---|
| OQ-1 | Reference level for the founding depth | kiro-main | **ANSWERED (engineer confirm)** | `project_basis.json`: `founding_depth_mm = 1800` from original ground level per reference drawing RV-SD-01-R1. The 750 mm figure was discussed but never exercised in any design output — the basis note in project_basis.json explains why (every pad becomes a shear problem at 750 mm). **Engineer must confirm whether 1800 mm is the design-adopted value.** |
| OQ-2 | Controlling load combinations for PADAMPRABHU JINALAY | kiro-main | **ANSWERED (engineer confirm)** | Jinalaya decks contain IS 875 Pt 1+2 load cases only (DL + LL combinations). `jinly_lint.py` WARN: no seismic/wind case. IS 1893 applicability depends on seismic zone — **engineer to confirm zone and whether a seismic combination is required.** |
| OQ-3 | SBC value and test origin | kiro-main | **PARTIALLY ANSWERED** | `project_basis.json`: `net_sbc_kpa = 250`, `gross_sbc_kpa = 300` at 1800 mm depth per drawing RV-SD-01-R1. Test origin (plate load test / SPT correlation / presumed value from IS 1904 Table 1) is **not in the repo** — engineer must confirm. |
| OQ-4 | Verify .bld binary magic 85 EB D1 3F | kiro-main | **VERIFIED** | `design-projects/rajat-villa/jinalaya/jinly0.bld` bytes 0–3: `85 EB D1 3F` confirmed. `jinly1s.bld`, `jinly2s.bld`, `jinly3s.bld` all produced by STRUDS 2009 and pass the same check. Format beyond the magic remains opaque (MFC CArchive). |
| OQ-5 | Footing cover requirement | kiro-main | **ANSWERED (code is unambiguous)** | IS 456:2000 Cl 26.4.2.2: minimum cover for footings in direct contact with soil = **50 mm**. No engineer sign-off needed; this is a mandatory code requirement. `checker.py` C6 enforces it. |

## Assumptions that need sign-off before construction use

- **SBC**: 250 kN/m² net (project_basis.json) — test origin unconfirmed (OQ-3).
- **Founding depth**: 1800 mm per RV-SD-01-R1 is the design-adopted value; engineer must confirm (OQ-1).
- **Seismic**: IS 1893 applicability not assessed; no seismic load case in Jinalaya decks (OQ-2).
- **Partial contact**: iteration converges in ≤ 20 cycles for all tested eccentricities; not proven for e > B/3 in both axes simultaneously (see FINDINGS.md F-01).
- **STRUDS .bld format**: magic verified on existing files; format beyond magic is opaque (OQ-4 partly answered).
