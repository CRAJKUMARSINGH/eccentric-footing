# Patch 002 — ACCURATE (grounded in the `code_only` zip)

**Supersedes Patch 001** (which was written blind; its README decision stands, its solver layer is already half-built in your repo).
Every finding below cites the file it came from. Diffs use exact anchors from the zip — apply with `git apply` or by hand.

**What you already have (credit where due):** typed preflight codes with receipts (`struds_preflight.py`), per-phase wall-clock deadlines (`run_struds_pipeline.PHASE_TIMEOUTS`, `pipeline.phase_timeout`), label-based dialog answering with forbidden-button guard (`struds_dialogs.RULE_TABLE`, `FORBIDDEN=("abort",)`), atomic writes and resume state (`struds_session`, `pipeline_state`), evidence JSON on abort. The gaps are narrower than the original flag suggested — but they are real.

---

## P1 — No hung-window detection anywhere (the real hang gap)

**Evidence:** `IsHungAppWindow` appears **zero** times in the tree. Both watchdog layers — `struds_dialogs.watch_stall` and the per-phase deadlines — are wall-clock only. A not-responding `strudwin.exe` therefore burns its **full phase budget** (up to **900 s** for `RCC_DESIGN`, `PHASE_TIMEOUTS[4]`) before `StallError`. Your own recorded hang proves it: `tools/pt2/test_open_afr_row_AFR_02_0/run/receipt.json` — `code 14 DIALOG_HANG, "model build hung"`, with `dialogs: []` (no modal dialog was up; only the deadline caught it) and `screenshots: []`.

**Patch — `struds_dialogs.py`** (add after the `WM_CLOSE` constant block):

```python
import ctypes

def is_hung(hwnd: int) -> bool:
    """True when the window's thread stopped pumping messages ('Not Responding').

    Catches the pt2 failure class — a live process whose UI thread is wedged —
    in ~2 s instead of at the phase deadline. Best-effort; never raises.
    """
    if not hwnd:
        return False
    try:
        u32 = ctypes.WinDLL("user32", use_last_error=True)
        return bool(u32.IsHungAppWindow(hwnd))
    except Exception:
        return False

def any_hung(pids: list[int]) -> int | None:
    """First hung top-level HWND owned by any of ``pids``, else None."""
    import win32gui, win32process
    try:
        pids = set(pids)
        out: list[int] = []
        def _cb(h, _):
            try:
                _, wp = win32process.GetWindowThreadProcessId(h)
                if wp in pids and win32gui.IsWindowVisible(h) and is_hung(h):
                    out.append(h)
                    return False
            except Exception:
                pass
            return True
        win32gui.EnumWindows(_cb, None)
        return out[0] if out else None
    except Exception:
        return None
```

**Patch — `struds_dialogs.watch_stall`** (replace the existing function; same signature plus `hwnd_getter`):

```python
def watch_stall(started: float, deadline_s: float, phase, out_dir=None, log=print,
                hwnd_getter=None, hang_poll_s: float = 2.0):
    """Raise StallError early on a hung window, else at the wall-clock deadline."""
    loop_start = time.monotonic()
    while time.monotonic() - loop_start < deadline_s:
        if hwnd_getter is not None:
            try:
                h = hwnd_getter()
            except Exception:
                h = None
            if h and is_hung(h):
                dump_diagnostics(phase, out_dir=out_dir,
                                 note="window not responding (IsHungAppWindow)", log=log)
                raise StallError(f"phase {phase}: main window not responding")
        if time.monotonic() - started > deadline_s:
            break
        time.sleep(min(hang_poll_s, max(0.2, deadline_s - (time.monotonic() - loop_start))))
    dump_diagnostics(phase, out_dir=out_dir, note=f"deadline {deadline_s:.0f}s", log=log)
    raise StallError(f"phase {phase} exceeded {deadline_s:.0f}s with no progress")
```

Note: this turns `watch_stall` from a one-shot check into the poll loop — call it from a thread or from the modal pump (`run_struds_pipeline.run_phase(modal_pump=True)` at line 2796 is the natural host: check `any_hung([pid])` inside its existing pump iteration and route to the same close-stuck-dialog + abort path the wall-clock watchdog uses).

**Patch — `pipeline.py` `Driver` protocol** (add one optional hook; keeps `pipeline.py` solver-agnostic):

```diff
 @dataclass
 class Driver:
     launch: callable
     find_window: callable
     press: callable
     watcher: callable
     kill: callable
+    is_alive: callable = lambda session: True   # hung-window probe; default always-alive
```

In `run_phase`'s poll loop, after `dialog is None`, add:

```python
if not driver.is_alive(session):
    raise PhaseTimeout(f"{phase}: solver window not responding",
                       detail={"hung": True})
```

And implement in `struds_driver.StrudsDriver`:

```python
def is_alive(self, session) -> bool:
    from struds_dialogs import is_hung
    return not is_hung(getattr(session, "hwnd", None))
```

---

## P2 — Evidence bundle never reaches the receipt

**Evidence:** `pipeline.capture_evidence` initializes `payload["screenshots"] = []` and **nothing ever appends to it** — confirmed by the pt2 receipt (`screenshots: []`). Meanwhile `struds_dialogs.dump_diagnostics` *does* capture `screenshot.png`, but into its own `logs/` bundle, and `pipeline.abort` never calls it. Two evidence systems that don't meet.

**Patch — `pipeline.py`:**

```diff
-def capture_evidence(run_dir: Path, driver: Driver, session, reason: str) -> dict:
+def capture_evidence(run_dir: Path, driver: Driver, session, reason: str,
+                     phase: str = "unknown") -> dict:
     ev = run_dir / "evidence"
     ev.mkdir(parents=True, exist_ok=True)
     ...
     (ev / f"{stamp}-evidence.json").write_text(json.dumps(payload, indent=2))
+    try:  # bridge to dump_diagnostics: real screenshot + window tree, in-run
+        import struds_dialogs as _sd
+        bundle = _sd.dump_diagnostics(phase, out_dir=ev, note=reason,
+                                      log=lambda *_: None)
+        payload["diagnostics_bundle"] = str(bundle)
+        shot = bundle / "screenshot.png"
+        if shot.is_file():
+            payload["screenshots"].append(str(shot))
+        (ev / f"{stamp}-evidence.json").write_text(json.dumps(payload, indent=2))
+    except Exception as exc:
+        payload["capture_error"] = repr(exc)
     return payload
```

```diff
 def abort(run_dir, state, phase, code, message, driver=None, session=None,
           evidence=None):
-    ev = capture_evidence(run_dir, driver, session, message) if driver else {}
+    ev = capture_evidence(run_dir, driver, session, message, phase=phase) if driver else {}
```

Keep the invariant I7 ordering (evidence before receipt) — the bridge writes the receipt-referenced bundle path back into the evidence JSON before `write_receipt` runs.

---

## P3 — Two orchestration stacks; the new one cannot run

**Evidence:** `struds_driver.build_model/solve/postprocess/draw` all call `_not_wired()` → typed abort, every run. The proven GUI sequences live in `run_struds_pipeline.py` as `phase0_recover` … `phase6_save` (lines 605–2504). Meanwhile the two stacks also disagree on budgets: `pipeline.TIMEOUTS` says `SOLVE: 900` while `run_struds_pipeline.PHASE_TIMEOUTS` says analyse 600 / design 900. Two state machines too: `PHASE_NAMES` (0–6) vs `pipeline_state.PHASES` (INTAKE…EXPORT) vs `automation_state.STAGES` (§B3, aliased heuristically).

**Patch — wire `struds_driver` by delegation, not reimplementation:**

```python
# struds_driver.py — replace the four _not_wired hooks with a delegation map.
# Phase budget comes from the owner stack; never re-declared here.
PHASE_DELEGATION = {          # driver hook -> run_struds_pipeline phase function
    "build_model": "phase2_repair",       # ADAPT: set sections per intake, not default
    "solve":       "phase3_analyse",
    "postprocess": "phase4_design",
    "draw":        "phase5_footing",
    # phase0_recover / phase1_launch / phase6_save are covered by
    # launch()/find_window() and a new export() hook — add it to the protocol.
}

def _delegate(self, phase_fn_name, session, staging, remaining):
    import run_struds_pipeline as rsp
    fn = getattr(rsp, phase_fn_name, None)
    if fn is None:                                   # fail fast on a bad map
        raise ModelBuildFailed(f"delegation target {phase_fn_name!r} missing")
    fn()                                             # owner stack keeps its own watchdogs
```

Rules for the wiring commit:
1. **One budget table.** Move `PHASE_TIMEOUTS` into a single module (e.g. `pipeline_state.py`) and have both stacks import it. Delete `pipeline.TIMEOUTS`'s divergent numbers.
2. `run_struds_pipeline` stays the owner of GUI truth; `pipeline.py` owns resume/staging/receipts. Do not port GUI logic across — delegate.
3. Each delegation lands **one phase at a time, live-proven** (the existing ADAPT discipline is right; keep it), with the golden runs in `tools/pt2/` as the regression baseline.

---

## P4 — Two lock systems guard the same strudwin.exe

**Evidence:** `struds_session.SessionLock` (stale = dead PID **or** 30-min age) and `struds_preflight.check_instance/claim_instance` (`run_dir/.solver.lock`, stale = dead PID **or** image-name mismatch). Each has one refinement the other lacks: `SessionLock` would treat a **PID-reused-by-another-exe** lock as live (false busy); `check_instance` has no age-based stale path.

**Patch:** make `check_instance` the sole machine gate (its criteria are strictly better) and reduce `SessionLock` to a thin wrapper, or port the image check into `SessionLock.acquire`:

```diff
     def is_stale(self, info: dict | None = None) -> bool:
         info = info if info is not None else self.read()
         if not info:
             return True
         if time.time() - float(info.get("ts", 0)) > self.stale_after:
             return True
-        return not _pid_alive(int(info.get("pid", 0)))
+        pid = int(info.get("pid", 0))
+        if not _pid_alive(pid):
+            return True
+        # PID may have been reused by an unrelated process since the lock
+        # was taken — same refinement struds_preflight.check_instance uses.
+        try:
+            import psutil
+            exe = psutil.Process(pid).exe()
+            held = (info.get("exe") or "").lower()
+            if held and exe and Path(exe).name.lower() != Path(held).name.lower():
+                return True
+        except Exception:
+            pass
+        return False
```

(And have `claim_instance` record `exe` — it already does. Good.) Then document in both docstrings which is authoritative; today each claims to be.

---

## P5 — `solver_pins.json` is `{}`: the pin check is dead code

**Evidence:** `solver_pins.json` contains `{}`. `check_binary` therefore always returns plain `OK` with a hash warning only if `STRUDS_EXE_SHA256` is set. `Code.SOLVER_UNPINNED` (22) can never fire in practice — solver drift after a Windows update or silent reinstall is invisible.

**Patch:**
1. Run `tools/pin_solver.py` once on the validated install; commit the populated `solver_pins.json`.
2. Run production executions with `--require-pin` (the flag already exists); leave dev runs unpinned.
3. Have `install.ps1` compute and record the sha256 at install time so pin and machine can't drift.

---

## P6 — README / rulebook: now with the real mechanism

**Evidence (better than the original flag):** it's not just a mirror — `tools/runbook_gate.py:47` **fails the repo gate** unless `README.md` *starts with a copy of the RCC rulebook* ("README.md must start with one current copy of the RCC rulebook"). And `scripts/_finalize_gen_gg.py` references lowercase `"readme.md"`. So the collision is enforced by tooling, not habit.

**Patch (three moves, one commit):**

1. Move the rulebook: `git mv` the rulebook text into `docs/RULEBOOK.md`.
2. `tools/runbook_gate.py`:

```diff
-    readme = _read(ROOT / "README.md").lstrip("\ufeff")
+    rulebook = _read(ROOT / "docs" / "RULEBOOK.md").lstrip("\ufeff")
     ...
-        problems.append("README.md must start with one current copy of the RCC rulebook")
+        problems.append("docs/RULEBOOK.md must carry the current RCC rulebook copy")
```

3. `README.md` becomes the product README (what it designs — eccentric footing, stair, lift, sunshade, lintel, PEB; install; the preflight/exit-code contract; solver prerequisites pointing at `docs/PRODUCT.md#solver-requirements`). `scripts/_finalize_gen_gg.py`: update its `"readme.md"` entry to `"docs/RULEBOOK.md"` so the finalize step can't resurrect the lowercase file.

**Also verify (zip strips `.md` so I can't):** `struds_preflight.py` remediation strings point at `docs/PRODUCT.md#failure-codes`, `#solver-requirements`, and `AUTOMATION_FAILURE_REGISTER.md`. If `docs/PRODUCT.md` lacks those anchors, the remediation advice dead-ends at the exact moment a user needs it. Add the two anchors — they cost ten lines and they are your public failure contract.

---

## P7 — `pyautogui.FAILSAFE = True` aborts untyped

**Evidence:** `struds_ui.py` sets `pyautogui.FAILSAFE = True` (mouse-to-corner kill switch). Good for humans, but a stray cursor sweep mid-run raises `FailSafeException` — which neither `pipeline.run`'s handler set nor the phase watchdogs anticipate; it lands in the generic `except Exception → Code.INTERNAL` with a message about mouse corners instead of solver state.

**Patch — `pipeline.py`:**

```diff
     except KeyboardInterrupt:
         return abort(..., Code.INTERNAL, "interrupted", driver, session)
+    except Exception as exc:
+        name = type(exc).__name__
+        if "FailSafe" in name:
+            return abort(run_dir, state, state.phase, Code.INTERNAL,
+                         "automation failsafe tripped (mouse in screen corner) — "
+                         "keep the desktop undisturbed during runs",
+                         driver, session)
```

Same one-line guard belongs in `run_struds_pipeline.run_phase`'s exception path.

---

## P8 — STAAD's "solver unavailable" is a file-absence case — make it typed

**Evidence:** the STAAD side is correctly offline (parse `.out`/`.std`: `staad_actions.py`, `staad_assess.py`, `tools/staad_report.py`) — no GUI automation to harden. So its unavailability mode is simpler: upstream export failure. `run_struds_pipeline` phase 6 (`SAVE_EXPORT`) produces the `.std`; `staad_assess` depends on `find_staad_report`.

**Patch:**
1. Phase 6 completion must verify the `.std` artifact exists and is non-empty (same atomic/size rule `pipeline_phases.model_build` applies to `.bld`) — missing export = `SOLVER_UNAVAILABLE`-class receipt naming phase 6, not a downstream parser crash.
2. `staad_assess.py`: exit `10`-range code with a receipt-style JSON when `find_staad_report` returns nothing, instead of a traceback — it's the assessment lane's "solver unavailable".

---

## Apply order

1. **P6** (README/rulebook) — docs-only, unblocks the collision permanently.
2. **P2** (evidence bridge) — 15 lines, immediately better post-mortems.
3. **P1** (hung probe) — biggest mean-time-to-detection win; land with the pt2 hang as your before/after test case.
4. **P5, P7** — one-liners.
5. **P4, P3** — consolidation; P3's delegation is the only multi-day item and should land phase-by-phase.

## Honest limits

- I read the orchestration, driver, preflight, dialogs, locks, assess/pins layers end-to-end; I did **not** read all 3,192 lines of `run_struds_pipeline.py`'s phase bodies or the `peb/` module — P3's delegation map names the real phase functions but the sections/intake parameterization inside each hook needs your judgment (flagged ADAPT).
- `.md` files were stripped from the zip, so P6's anchor check is a verification step, not a confirmed defect.
- Testing is on your side: the pt2 evidence folder is exactly the golden fixture to assert P1 (hung probe fires ≪ deadline) and P2 (screenshot non-empty in receipt).
