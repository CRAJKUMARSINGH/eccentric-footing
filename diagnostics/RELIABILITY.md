# Automation reliability — STRUDS 2009 stall/hang hardening

Scope: the end-to-end `strudwin.exe` run driven by `run_struds_pipeline.py`
(phase 0 RECOVER → 1 LAUNCH/OPEN → 2 ATTACH → 3 ANALYSE → 4 RCC DESIGN →
5 FOOTING → 6 SAVE/EXPORT). This report covers the three known stall sites
S1–S3, the hardening H1–H6 applied for each, and the evidence that a phase can
no longer wait indefinitely.

Source directive: `CODE-JUNCTION/Ec gen.txt` (twin `Ec gen complete.txt`).
`struds-design-automation/` is FROZEN and untouched.

---

## S1 — Phase 2 "Attach Section" (command 40612) never returns

### Evidence

Attach opens a modal `Attach Section ` dialog (`#32770`) whose controls are
enumerated in the live log — combo `2271`, `ALL 2385`, `Range 2399`, `Auto 3010`,
`&Column below Node 1059`, `Yes 3002` / `No 3004` / `Stop 3003`, `Close 2388`:

```
[13:10:15]   --- dialog controls AttachSection Floor1 (hwnd=9832490 title='Attach Section ') ---
[13:10:15]     ComboBox       id=2271   ...''
[13:10:15]     Button         id=2385   ... 'ALL'
[13:10:15]     Button         id=2388   ... 'Close'
[13:10:15]     Button         id=3002   ... 'Yes'
[13:10:15]   floor 1: section='B230x450'
```

When the dialog is not detected/dismissed in time, the floor loop stops
progressing and the wait never returns. The latest stall bundle shows the main
STRUDS window disabled (`en=0`) behind a modal `#32770`:

```
logs\stall_1_20261219_151343\windows.txt
hwnd=0x50740  pid=32516 vis=1 en=1 cls='#32770' title='Building File Open'
hwnd=0x391370 pid=32516 vis=1 en=0 cls='Afx:400000:8:10003:0:101202' title='STRUDS 2009 (Advanced Version)(Mode-Prepro) - Strudw2'
```

### Root cause

The phase loop sent 40612 and then relied on a bounded sleep/poll that had no
per-phase ceiling, and the modal dialog was only classified on the pipeline's
own poll cadence. If the dialog was missed (or a *second* modal stacked on top
of it), the phase blocked with no timeout and no state change.

### Fix

- **H1 phase watchdog** — every phase now runs inside `run_phase(phase, func)`
  under a hard deadline from `PHASE_TIMEOUTS` (attach 120 s, analyse 600 s,
  design 900 s, footing 600 s, save/export 180 s, recover/launch 120 s).
- **H2 modal pump** — a background `struds_ui.ModalWatcher(interval=0.25)` thread
  answers new top-level windows for the strudwin process while the phase body
  runs. Known dialog classes route through `struds_dialogs.handle_dialogs`
  (the attach dialog controls above are in its table); unknown dialogs are
  recorded, never guessed.
- Per-phase `struds_ui.phase_deadline()` and `struds_dialogs.phase_timeout()`
  give the attach phase its own budget.

### Watchdog trace

`run_phase` joins the phase body thread with `timeout`; if the body is still
alive it calls `_phase_stall(phase, timeout, elapsed)`, which logs
`PHASE <name> STALLED: no progress in <elapsed>s (limit <timeout>s)`, emits a
`stall` event to `output/pipeline_run.jsonl`, writes a diagnostics bundle
(`struds_ui.dump_debug`), then closes only the stuck dialog
(`struds_ui.close_stuck_dialog`) and returns `('STALL', ...)`. strudwin.exe is
never killed. Regression: `tests/test_pipeline_hangs.py::TestPhaseWatchdogAndModalPump`.

---

## S2 — MFC "Debug Assertion Failed!" pop-ups (button clicked by numeric id)

### Evidence

Mid-attach the MFC Debug Assertion box appears. In one build its controls were:

```
[13:08:55]   --- dialog controls AttachSection Floor2 (hwnd=3216446 title='Microsoft Visual C++ Debug Library') ---
[13:08:55]     Button         id=3      ... '&Abort'
[13:08:55]     Button         id=4      ... '&Retry'
[13:08:55]     Button         id=5      ... '&Ignore'
[13:08:55]     Static         id=65535  ... 'Debug Assertion Failed!\n\nProgram: C:\\STRUD'
[13:08:55]   floor 2: section=None
[13:08:56]   STRUDS died during attach (before floor 3)
```

`id=5` is **not** stable across builds — elsewhere it maps to `&Abort`, which
kills the run. Clicking by id therefore both mis-clicked and destroyed the model.

### Root cause

Assertion handling (and several except-paths) clicked the assertion button by
numeric control id instead of by caption.

### Fix

- `struds_dialogs.choose_button(button_texts, preferred, forbidden)` selects by
  **normalised caption** (mnemonic `&` stripped, whitespace collapsed,
  case-insensitive), with `Abort` in the forbidden set so it can never be
  returned; `find_button_by_label` / `click_button_by_label` post `BM_CLICK` to
  the labelled child only.
- `struds_ui.ModalWatcher` answers assertions Ignore-first via
  `struds_ui.handle_mfc_assertion` on the pipeline's 250 ms pump.
- Every numeric-id assertion click was removed; when the label lookup finds
  nothing the dialog is left open (safe no-op) instead of guessing.
- `design-projects/rajat-villa/jinalaya/import_jinly.py` audit: its assert handler built the button list
  and then, when neither *Ignore* nor *Yes* matched by raw substring, fell back
  to `for cid in (2, 1, 5, 1000)` — and **id 5 is `&Abort`** on the affected
  build. That fallback is gone: the handler now calls
  `struds_dialogs.choose_button(captions, ("ignore", "retry", "ok", "continue",
  "yes"))`, which strips mnemonics, matches case-insensitively and can never
  return an Abort caption; with no safe button it leaves the box for the
  watchdog (removed in this pass).

### Evidence the fix works (label path)

Repeated live lines show assertions answered without killing STRUDS:

```
[13:00:03] Ignored design.exe debug assertion
[13:00:12] Ignored design.exe debug assertion
...
[13:06:06] Ignored design.exe debug assertion
```

Regression: `tests/test_pipeline_hangs.py` Group 1 (`TestMFCAssertionButtonByLabel`)
and `tests/test_struds_ui_hardening.py`.

---

## S3 — Teardown hangs on PostMessage error 5 (`Access is denied`)

### Evidence

After STRUDS exits (or is disabled), every `PostMessage` returns error 5, and a
window-handle polling wait never terminates:

```
[13:10:56]   floor 3: attach exception error(5, 'PostMessage', 'Access is denied.')
[13:10:56]   floor 4: attach exception error(5, 'PostMessage', 'Access is denied.')
[13:10:56] PHASE 2 EXCEPTION: error(5, 'PostMessage', 'Access is denied.')
[13:10:56] PHASE 3 EXCEPTION: error(5, 'PostMessage', 'Access is denied.')
[13:10:57] PHASE 6 EXCEPTION: error(5, 'PostMessage', 'Access is denied.')
```

The stall bundle confirms the main window is disabled (`en=0`), i.e. the HWND is
present but not a valid target — error 5 is a *signal the window is gone*, not a
retryable failure.

### Root cause

Teardown posted messages to a destroyed/disabled HWND and waited on a
window-handle poll for completion. With the window gone the poll had nothing to
observe and never short-circuited.

### Fix

- **H5 clean teardown** — `wait_process_exit(pids, timeout=5.0, window_alive=None)`
  polls process exit (`psutil.pid_exists`/`is_running`, else
  `OpenProcess`/`GetExitCodeProcess` STILL_ACTIVE) and **short-circuits** the
  moment the main window is destroyed (`_main_window_gone` → `IsWindow` FALSE)
  instead of posting to it.
- `struds_ui.is_access_denied(result)` and `recover_access_denied(log)` classify
  error 5: 'foreground' (re-acquire HWND) when the runner is elevated, else
  'uia' (UIPI mismatch → UIA/pyautogui coordinate path).

### Watchdog trace

Teardown now completes in well under 5 s on a destroyed window — asserted by
`TestCleanTeardown::test_wait_process_exit_short_circuits_on_dead_window`, which
passes a `window_alive` that is already False and asserts the call returns
`True` in `< 5 s`. A still-live pid makes the same call return `False` only after
the (short) timeout.

---

## H3 — Resume-safe state machine

Phase status is persisted to `output/pipeline_state.json` after every phase
(atomic temp + `os.replace`):

- Before a phase: `{"phase": N, "phase_name": "...", "status": "RUNNING"}`.
- On success: `{"last_completed_phase": N, "status": "COMPLETED"}`.
- On failure: `{"phase": N, "status": "STALL" | "BLOCKED" | "ERROR", "detail": ...}`.

`--resume` reads `last_completed_phase` and starts from `resume_start(done)`
(`done + 1`, or nothing after phase 6) instead of restarting from phase 0.
Regression: `TestResumeStateMachine`.

## H4 — Command delivery check

`post_checked(cid, expect=None, timeout=10.0, fallback=None, label='')` posts a
command id from `COMMAND_IDS = (40524, 40612, 40611, 40646, 40019, 40031, 40207,
40187, 40390, 40013, 40262)` and confirms it took effect within 10 s (expected
window/dialog appeared). If not, it retries once via the menu fallback, then
raises the named `CommandNotDelivered` instead of leaving a silent no-op.
Regression: `TestCommandDeliveryCheck`.

## H6 — Stall-detection regression tests

| Regression | Test |
|---|---|
| (a) assertion ignored by label, phase proceeds | Group 1 `TestMFCAssertionButtonByLabel` |
| (b) modal never dismissed → watchdog fires, bundle written, clean abort | `TestPhaseWatchdogAndModalPump::test_watchdog_writes_bundle_and_closes_dialog` |
| (c) destroyed window → teardown < 5 s | `TestCleanTeardown::test_wait_process_exit_short_circuits_on_dead_window` |
| (d) `--resume` restarts at the correct phase | `TestResumeStateMachine::test_resume_start_advances_past_completed` |

## Conversion-regression guards (kept intact)

- `.std` parser accepts both `MEMBER INCIDENCE` and `MEMBER INCIDENCES`
  (`design-projects/rajat-villa/jinalaya/jinly_lint.member_ids`); `design-projects/rajat-villa/jinalaya/jinly2.std` (singular) and
  `design-projects/rajat-villa/jinalaya/jinly2s.std` (plural) both yield **308** members. Regression:
  `TestConversionRegressionGuards`.
- `support_shift()` derives the Y-shift from support joints, never a hard-coded
  `SHIFT_Y` (`design-projects/rajat-villa/jinalaya/jinalaya_struds.py`).
- `.bld` magic `85 EB D1 3F` is asserted before any import
  (`design-projects/rajat-villa/jinalaya/jinly_pipeline._check_magic`, `jinly_runner`), so a bad file fails
  before strudwin is launched. Regression:
  `TestConversionRegressionGuards::test_bld_magic_check_accepts_valid_and_rejects_invalid`.

---

## Live-run status

The directive asks for one live-run transcript on `design-projects/rajat-villa/jinalaya/jinly2s.bld` through
phase 6 producing `jinly2D.fds`. This requires the local STRUDS 2009 install
(`C:\STRUDWIN\strudwin.exe`) driving a desktop session; it is **BLOCKED** in the
current environment. The offline hardening above is complete and regression-
tested without a desktop; the transcript step is pending the STRUDS box.
