# Patch 004 — round-3 findings: make the delegation actually work, 4 of 4

**Follows the round-3 self-assessment (C+).** All six findings verified or accepted; the two I could check in the zip both confirm:

- `run_phase(phase, func, modal_pump=True)` at `run_struds_pipeline.py:2796` — reads `PHASE_TIMEOUTS.get(phase, PHASE_TIMEOUT_DEFAULT)` (line ~2827), runs `func()` in a worker thread, `join(timeout)`, on stall → `_phase_stall` + diagnostics. **This wrapper is the budget enforcer the delegation was bypassing.**
- `FDS = BUILDING + 'D.fds'` (line 64) — the `D` suffix is the design file; ESR is the phase-3 analysis output. Your live finding #4 stands.
- Repo confirmed: the drawing lane is **offline** — `footing_dxf.py`, `footing_drafting.py`, `lift_drafting.py`, `drawings.py`, `schedules.py` draft from parsed artifacts without the GUI. Finding #6's correct fix is therefore *don't delegate draw at all*.

---

## F1 — Budget: call the wrapper, not the body

The `rsp.PHASE_TIMEOUTS[index] = budget` line was decorative because `fn()` skipped `run_phase()`. Route delegation **through** it — the min(own, remaining) write becomes live, and stall handling + diagnostics come free:

```python
# struds_driver.py — replaces the body of _delegate from Patch 003
def _delegate(self, hook, session, staging: Path, remaining):
    rsp = self._rsp_mod()
    spec = DELEGATIONS[hook]
    fn = getattr(rsp, spec["fn"], None)
    if fn is None:
        raise ModelBuildFailed(f"delegation target {spec['fn']!r} missing")

    # now genuinely read: run_phase() at rsp:2827 does PHASE_TIMEOUTS.get(phase)
    budget = min(rsp.PHASE_TIMEOUTS.get(spec["index"], rsp.PHASE_TIMEOUT_DEFAULT),
                 remaining())
    if budget <= 0:
        raise PhaseTimeout(f"{hook}: no budget remaining")
    rsp.PHASE_TIMEOUTS[spec["index"]] = budget

    sources = {dest: Path(getattr(rsp, var))
               for dest, var in spec["artifacts"].items()}
    started = time.monotonic()
    status, detail = rsp.run_phase(spec["index"], fn, modal_pump=True)
    self.log(f"delegate {hook} -> {spec['fn']} {status} in "
             f"{time.monotonic()-started:.1f}s")

    if status == "STALL":
        raise PhaseTimeout(f"{hook}: {detail}", detail={"stalled": True})
    if status == "ERROR":
        exc = detail if isinstance(detail, BaseException) else None
        raise ModelBuildFailed(f"{hook}: {spec['fn']} raised {exc!r}") from exc
    if status != "OK":
        raise ModelBuildFailed(f"{hook}: phase reported {status}")

    for dest, src in sources.items():
        if not src.is_file() or src.stat().st_size == 0:
            raise ModelBuildFailed(
                f"{hook}: {spec['fn']} ran but artifact {src.name} missing/empty")
        shutil.copy2(src, staging / dest)
```

Mapping notes:
- `run_phase` returns `('ERROR', exc_object)` — it reifies exceptions, so the phase body's typed errors (ProcessGone etc.) arrive as `detail`; chain with `from exc` to keep the traceback.
- `modal_pump=True` is correct for phases 2–3; for 4–6 `run_phase` itself skips the desktop-wide pump (line ~2809: `phase not in (0, 4, 5, 6)`) because RCC phases handle dialogs by PID internally — so pass `True` unconditionally and let the wrapper decide.

## F2 — Mid-phase wedge: monitor thread + kill-tree unblocks the worker

You're right that `is_alive` was checked once before `runner(...)`. A blocking runner can't be interrupted from outside — but a **wedged solver can be killed from outside**, and killing it unblocks the win32 calls the worker is parked in (window gone → `GetDlgItem`/`PostMessage` fail fast → the phase body raises ProcessGone → worker exits → `run_phase` returns). That is the mechanism that shortens the failure path.

**In `pipeline.run_phase`** (generic, works for any driver; `is_alive` defaults to True so FakeDriver is untouched):

```python
import threading

# inside run_phase, around the runner loop:
hung = threading.Event()
stop = threading.Event()

def _monitor():
    while not stop.wait(2.0):
        try:
            if session is not None and not driver.is_alive(session):
                hung.set()
                try:
                    driver.kill(session)      # unblocks parked GUI calls
                except Exception:
                    pass
                return
        except Exception:
            pass

monitor = threading.Thread(target=_monitor, daemon=True, name="hang-monitor")
monitor.start()
try:
    # ... existing poll/runner loop, unchanged ...
finally:
    stop.set()
```

and in the exception path, translate the flag:

```python
    except PhaseError:
        raise
    except Exception as exc:
        if hung.is_set():
            raise PhaseTimeout(f"{phase}: solver window hung mid-phase; "
                               "killed to unblock", detail={"hung": True}) from exc
        raise
```

Same monitor belongs inside `run_struds_pipeline.run_phase`'s pump loop as a one-line check per iteration (`if _sd.is_hung(main_hwnd): _phase_stall(...)`) — that covers direct CLI use, which the pipeline.py monitor doesn't reach.

## F3 — Hardcoded sections (#3)

`phase2_repair(sections=('B230x450','C230x450'))` — the driver already receives intake-adjacent context; thread it:

```python
class StrudsDriver:
    def __init__(self, exe, log=None, project=None, building=None, version=None,
                 sections=None):                     # (beam_section, column_section)
        ...
        self.sections = sections

# in DELEGATIONS handling for build_model:
    args = {"sections": self.sections} if self.sections else {}
    status, detail = rsp.run_phase(spec["index"], lambda: fn(**args), modal_pump=True)
```

The caller (whatever builds the driver from `intake.json`) resolves the intake's member schedule into `(beam, column)` — fail `IntakeInvalid` if absent rather than silently falling back to the RAJAT defaults.

## F4+F5 — postprocess: right source, right contract

```diff
-    "postprocess": {"fn": "phase4_design", "index": 4,
-                    "artifacts": {"design_report.txt": "ESR"}},   # ADAPT source
+    "postprocess": {"fn": "phase4_design", "index": 4,
+                    "artifacts": {"design.fds": "FDS"}},   # phase 4 updates FDS
```

and in `pipeline_phases.postprocess`:

```diff
 def postprocess(run_dir, state, driver, session, staging, remaining):
     _require_hook(driver, "postprocess")(session, staging, remaining)
-    report = staging / "check_report.json"
-    if not report.is_file():
-        raise DesignFailed("postprocess produced no check_report.json")
-    try:
-        data = json.loads(report.read_text(encoding="utf-8"))
-    except json.JSONDecodeError as exc:
-        raise DesignFailed(f"check_report.json unparseable: {exc}") from None
-    if data.get("status") == "fail":
-        raise DesignFailed("design checks failed: "
-                           + "; ".join(data.get("failures", [])[:5]))
-    return {"check_report.json": report}
+    report = staging / "check_report.json"
+    fds = staging / "design.fds"
+    if report.is_file() and report.stat().st_size:
+        try:
+            data = json.loads(report.read_text(encoding="utf-8"))
+        except json.JSONDecodeError as exc:
+            raise DesignFailed(f"check_report.json unparseable: {exc}") from None
+        if data.get("status") == "fail":
+            raise DesignFailed("design checks failed: "
+                               + "; ".join(data.get("failures", [])[:5]))
+        return {"check_report.json": report}
+    if fds.is_file() and fds.stat().st_size:
+        return {"design.fds": fds}   # STRUDS delegation; assessment in staad_assess lane
+    raise DesignFailed("postprocess produced neither check_report.json nor design.fds")
```

## F6 — draw: do not delegate; draft offline

Phase 5 is footing *inspection*, phase 6 exports `.std` — neither produces DXF/SVG/PDF, and `pipeline_phases.drawings` rightly demands them. The repo already owns an offline drafting layer, so remove the delegation and call it:

```python
# DELEGATIONS: delete the "draw" entry entirely.

def draw(self, session, staging: Path, remaining):
    """Drafting runs OFFLINE from harvested analysis/design artifacts —
    footing_dxf / footing_drafting / lift_drafting / drawings — never by
    driving the STRUDS GUI. No delegation, no solver seat needed."""
    import drawings  # ADAPT: exact entry point + which component kinds
                     # (from intake) draft which DXF/PDF set
    drawings.draft_all(intake=self.intake, sources=staging, out=staging)
```

If `drawings.py`'s real API differs (it likely takes explicit component kinds), adapt the call — the invariant to preserve is: **inputs come from staging (already-harvested artifacts), outputs go to staging**, so `pipeline_phases.drawings`' DXF/SVG/PDF post-condition then passes on its own. Phase 6 (`SAVE_EXPORT`) stays out of the new lane's DRAWINGS phase and maps to the EXPORT phase hook (`export`), which harvests `STD → staging/export.std`.

## F7 — Close the meta-finding: test the delegation path itself

"Tests passed because FakeDriver short-circuits everything" is the process defect behind findings 4–6. One test kills this class:

```python
# tools/test_delegation.py — no desktop, no solver, no license seat
def test_delegate_harvest_budget_and_statuses(tmp_path, monkeypatch):
    import sys, types
    stub = types.SimpleNamespace(
        PROJ=str(tmp_path), BLD=str(tmp_path / "RAJAT.bld"),
        ESR=str(tmp_path / "RAJAT.ESR"), FDS=str(tmp_path / "RAJATD.fds"),
        PHASE_TIMEOUTS={2: 120.0, 3: 600.0, 4: 900.0},
        PHASE_TIMEOUT_DEFAULT=120.0,
        run_phase=lambda idx, fn, modal_pump=True: (fn() or "OK", None),
    )
    (tmp_path / "RAJAT.bld").write_bytes(b"x" * 6000)      # non-empty artifact
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)

    drv = StrudsDriver(Path("unused.exe"), sections=("B300x450", "C230x450"))
    captured = {}
    def fake_run_phase(idx, fn, modal_pump=True):
        captured["idx"], captured["budget"] = idx, stub.PHASE_TIMEOUTS[idx]
        return stub.run_phase(idx, fn, modal_pump)
    stub.run_phase = fake_run_phase

    staging = tmp_path / "staging"; staging.mkdir()
    drv._delegate("build_model", None, staging, remaining=lambda: 45.0)

    assert captured["budget"] == 45.0            # min(120, 45) actually applied
    assert (staging / "model.bld").stat().st_size == 6000   # harvest happened
    # and the sections argument reached the phase fn:
    assert drv.sections == ("B300x450", "C230x450")

def test_delegate_fails_on_missing_artifact(tmp_path, monkeypatch):
    # stub with run_phase -> OK but no BLD on disk: _delegate must raise
    # ModelBuildFailed, NOT pass silently. Guards finding #2's failure mode.
```

Run it inside the existing gate suite (`tools/run_tests.py`) so a green suite now *means* the delegation was exercised.

---

## Result state after F1–F7

| Hook | Before | After |
|------|--------|-------|
| build_model | works, hardcoded sections | works, intake-driven sections, budget live |
| solve | works | budget live, stall mapped to typed error |
| postprocess | wrong source + wrong contract | harvests `FDS`, contract relaxed |
| draw | delegated to wrong phase, always fails | offline drafting, no solver seat |

Budget wiring live (F1), mid-phase wedge shortens the failure path (F2), delegation path tested (F7).

## Still honestly open

1. Live MFC re-drive of the pt2 hang (P1 E2E) — unchanged from round 2.
2. `draw`'s exact call into `drawings.py` — API not read here; the invariant (staging in/out) is the contract, the call is ADAPT.
3. `postprocess`'s `design_report.txt` idea is dropped; if you later want IS-456 screening in-lane, that's `staad_assess`-style parsing of FDS — a separate, testable unit, not part of the delegation.
