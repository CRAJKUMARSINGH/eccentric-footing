# Jinalaya — STRUDS automation stall-debugging guide

> Applies to both RAJAT VILLA (`run_struds_pipeline.py --phase N`) and
> Jinalaya jinlyNs (`design-projects/rajat-villa/jinalaya/jinly_pipeline.py --phase N --execute`).
> Source: `CODE-JUNCTION/Ec meta.txt` (applied 2026-12-19; file deleted after use).

---

## Rule 1 — one phase at a time

Never run a phase range when debugging a stall.  Run the single failing phase,
capture its log, then report.  Running a range after a stall mixes three
unrelated dialogs into one failure and looks like three bugs.

```bat
rem RAJAT VILLA
python run_struds_pipeline.py --phase 2 --execute

rem Jinalaya (replace 2s with the target stem)
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 2s --phase 3 --execute
```

If a phase passes on its own, increment by one and repeat.

---

## Rule 2 — what to send when it stalls again

Send **all four** together as one message:

| Item | How to get it |
|------|---------------|
| Screenshot of the STRUDS window + any visible dialog | Windows Snipping Tool |
| Last 100 lines of `struds_pipeline_log.txt` (repo root) | `Get-Content struds_pipeline_log.txt -Tail 100` |
| Phase number that stalled | From the log header `=== PHASE N ===` |
| Dialog title (exact text, including case) | From the screenshot title bar |

Do **not** type "continue" — send the four items above as a fresh message.

---

## Stall family 1 — Phase 2 (Attach Section): MFC Debug Assertion

```
MFC Debug Assertion Failed
afxwin2.inl Line 39
ASSERT(::IsWindow(m_hWnd))
```

**Root cause.**  `dismiss()` closed the working Attach Section dialog while
STRUDS was still inside the attach loop, touching a `CWnd` already destroyed.
The fix (`exclude={dlg}` parameter) is in place.  If this recurs, the dialog
re-appeared under a **new hwnd** after the first close — STRUDS reuses handles.

**How to confirm.**  The log will show:
```
floor N: attach exception … ASSERT(::IsWindow…
```

**What to send.**  Phase 2 log + screenshot of the Attach Section dialog
(title bar text matters — if it says "Attach Section " it is the working dialog
and must not be closed externally).

**Workaround in the meantime.**  Run phase 2 with `--dump` to log all dialog
control IDs:
```bat
python run_struds_pipeline.py --phase 2 --execute --dump
```

---

## Stall family 2 — Phase 3→4 transition (Design Parameters)

**Symptom.**  Phase 4 returns False immediately with:
```
Design Parameters did not open; stopping before Design All
```

**Root cause.**  `ID_DES_PARAM` (40191) is posted to the strudwin.exe prepro
window, but after `ID_MODE_RCC` strudwin hands the session to design.exe — the
correct target window is the one returned by `rcc_window()`.  The existing code
already posts to `design` (the rcc window handle).  If it stalls, the rcc
window was not found within the 35 s deadline.

**How to confirm.**  Log will show:
```
RCC Design window did not become available
```
or:
```
Design Parameters did not open
```

**What to send.**  Phase 4 log + screenshot showing whether design.exe is
visible in the taskbar.

---

## Stall family 3 — Phase 5 (Footing): dialog misidentified as result

**Symptom.**  Phase 5 returns True but `FDS` is not updated — the dialog
that was parsed was not a bond-check result.

**Root cause.**  `phase5_footing()` accepts any dialog whose title contains
`"bond check error"`.  A generic STRUDS message box with similar text would
pass the guard.

**How to confirm.**  Log shows `result-parsed` state but `FDS` mtime
unchanged.  The dump printed by `dump_dialog` during phase 5 will show
whether controls 5607, 5572, 5011 (message, required length, available length)
were actually present.

**What to send.**  Phase 5 log including the control dump + screenshot.

---

## Stall family 4 — Import (1–2 s crash after "Loading Building File")

**Symptom.**  `import_jinly.py` launches, the STRUDS title briefly shows
"Loading Building File", then STRUDS exits with no `.bld` written.

**Root cause options:**

| Cause | Test |
|-------|------|
| `.std` missing STAAD SPACE header | `python design-projects/rajat-villa/jinalaya/jinly_lint.py 3` — look for `staad-space-header ERROR` |
| `.std` has negative joint Y coords | `python - <<'PY'\nfrom pathlib import Path; txt=Path('design-projects/rajat-villa/jinalaya/jinly3s.std').read_text(); [print(l) for l in txt.splitlines() if 'JOINT' in l.upper() or (l.strip() and l.strip()[0].isdigit())]\nPY` |
| Wrong unit block (`UNIT METER KNS`) | `Select-String -Path Jinalaya\jinly3s.std -Pattern "UNIT METER"` |
| `.bld` magic mismatch (not a real STRUDS file) | `python design-projects/rajat-villa/jinalaya/jinly_runner.py status` |

Run `python design-projects/rajat-villa/jinalaya/jinly_lint.py 3` first — it covers all four in one pass.

---

## Quick-reference: phase commands

```bat
rem Pre-flight (safe — never touches the desktop)
python run_struds_pipeline.py --phase 0-6

rem Single-phase live (RAJAT VILLA)
python run_struds_pipeline.py --phase 2 --execute
python run_struds_pipeline.py --phase 3 --execute
python run_struds_pipeline.py --phase 4 --execute
python run_struds_pipeline.py --phase 5 --execute
python run_struds_pipeline.py --phase 6 --execute

rem Single-phase live (Jinalaya jinly3s)
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --phase 3 --execute
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --phase 4 --execute
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --phase 5 --execute
python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 3s --phase 6 --execute

rem Offline review (never touches desktop)
python design-projects/rajat-villa/jinalaya/review_runner.py --version 3
python design-projects/rajat-villa/jinalaya/jinly_runner.py track-a --version 3

rem Deck health check (no desktop needed)
python design-projects/rajat-villa/jinalaya/jinly_lint.py 3
```

---

## Log file locations

| Log | Purpose |
|-----|---------|
| `struds_pipeline_log.txt` | Timestamped per-phase desktop operations |
| `design-projects/rajat-villa/jinalaya/jinly_pipeline_*.json` | Phase-by-phase evidence per stem |
| `design-projects/rajat-villa/jinalaya/jinly_steps_*.json` | Step checkpoint for resume after kill |
| `design-projects/rajat-villa/jinalaya/jinly_track_a_*.json` | Track A review run results |
| `design-projects/rajat-villa/jinalaya/jinly_track_b_*.json` | Track B derivation run results |
| `design-projects/rajat-villa/jinalaya/jinly*.lint.json` | Deck structural self-checks |
| `design-projects/rajat-villa/jinalaya/jinly_review.json` | Consolidated one-command verdict |
