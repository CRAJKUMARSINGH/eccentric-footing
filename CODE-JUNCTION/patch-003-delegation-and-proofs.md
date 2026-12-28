# Patch 003 — P3 delegation done right + proving P1/P2/P7/P8

**Follows the B− self-assessment of Patch 002.** This patch closes the one real defect (P3 scaffold) and turns each "structurally right but unproven" item into a runnable proof.

---

## Part A — P3: the scaffold is wrong in four ways, not one

Calling `fn()` with no arguments is only half of it. The `phase0_recover`…`phase6_save` functions in `run_struds_pipeline.py` genuinely take no `session` — they drive **module globals** (`PROJ`, `BLD`, `DOC_KEY`, `_STRUDS_PID`). So a bare `fn()` "works", but the delegation is still broken because:

1. **No `configure()` per intake** — every delegated phase acts on the RAJAT defaults, whatever project the run asked for.
2. **No artifact harvest** — the phase functions write to fixed paths in `PROJ` (`BLD`, `STD`, `ESR`, `FDS`); `pipeline_phases` validates `staging/model.bld`, `staging/solver_output.json`, etc. Nothing ever copies across, so **every phase would fail its post-condition** even when the GUI work succeeded.
3. **`remaining()` ignored** — the owner stack keeps its own `PHASE_TIMEOUTS`; the outer budget is decorative.
4. **Artifact contract mismatch** — `pipeline_phases.solve` demands a JSON `solver_output.json`; analyse produces binary `.ESR`/`.FDS`. The two stacks don't even agree on what "output" means.

### A.1 Corrected `struds_driver.py` delegation

```python
# struds_driver.py — replaces the stub _delegate from Patch 002
import shutil, time
from pathlib import Path
from pipeline import PhaseTimeout, ModelBuildFailed

# hook -> owner-stack phase fn, its index (for budget), and the artifacts the
# phase is EXPECTED to leave in PROJ. dest = staging filename the new lane's
# post-condition checks; src = rsp module global.
DELEGATIONS = {
    "build_model": {"fn": "phase2_repair", "index": 2,
                    "artifacts": {"model.bld": "BLD"}},
    "solve":       {"fn": "phase3_analyse", "index": 3,
                    "artifacts": {"analysis.esr": "ESR", "analysis.fds": "FDS"}},
    "postprocess": {"fn": "phase4_design", "index": 4,
                    "artifacts": {"design_report.txt": "ESR"}},   # ADAPT source
    "draw":        {"fn": "phase5_footing", "index": 5,
                    "artifacts": {}},   # ADAPT after first live run
}

class StrudsDriver:
    def __init__(self, exe, log=None, project=None, building=None, version=None):
        ...
        self._rsp = None

    def _rsp_mod(self):
        """Import + configure the owner stack for THIS run's project. Once."""
        if self._rsp is None:
            import run_struds_pipeline as rsp
            rsp.configure(project=self.project, building=self.building,
                          version=self.version)
            self._rsp = rsp
        return self._rsp

    def _delegate(self, hook, session, staging: Path, remaining):
        rsp = self._rsp_mod()
        spec = DELEGATIONS[hook]
        fn = getattr(rsp, spec["fn"], None)
        if fn is None:
            raise ModelBuildFailed(f"delegation target {spec['fn']!r} missing")

        # 3. make the owner stack's own watchdog inherit the outer budget —
        #    min(own, remaining) so the tighter of the two governs.
        budget = min(rsp.PHASE_TIMEOUTS.get(spec["index"], rsp.PHASE_TIMEOUT_DEFAULT),
                     remaining())
        if budget <= 0:
            raise PhaseTimeout(f"{hook}: no budget remaining")
        rsp.PHASE_TIMEOUTS[spec["index"]] = budget

        sources = {dest: Path(getattr(rsp, var))
                   for dest, var in spec["artifacts"].items()}
        started = time.monotonic()
        fn()                       # correct: owner fns are no-arg by design
        for dest, src in sources.items():
            if not src.is_file() or src.stat().st_size == 0:
                raise ModelBuildFailed(
                    f"{hook}: {spec['fn']} ran but artifact {src.name} missing/empty")
            shutil.copy2(src, staging / dest)
        self.log(f"delegate {hook} -> {spec['fn']} ok in {time.monotonic()-started:.1f}s")
```

Notes:
- `build_model`'s harvest copies `BLD` → `staging/model.bld`, which is **exactly** what `pipeline_phases.model_build` already validates — that phase needs no contract change.
- `launch()` must not fight `phase1_launch`: on the delegation path, let the owner stack own process launch and window title matching (`DOC_KEY`), and reduce `StrudsDriver.launch/find_window` to verification-only (assert `rsp.alive()` is true). Two launchers racing one GUI is the same class of bug as the two locks were.

### A.2 Contract relaxation in `pipeline_phases.solve`

```diff
 def solve(run_dir, state, driver, session, staging, remaining):
     _require_hook(driver, "solve")(session, staging, remaining)
-    out = staging / "solver_output.json"
-    if not out.is_file() or out.stat().st_size == 0:
-        raise DesignFailed("solver produced no solver_output.json")
-    try:
-        data = json.loads(out.read_text(encoding="utf-8"))
-    except json.JSONDecodeError as exc:
-        raise DesignFailed(f"solver_output.json unparseable: {exc}") from None
-    if not isinstance(data, dict) or not data:
-        raise DesignFailed("solver_output.json is empty")
+    out = staging / "solver_output.json"
+    alt = staging / "analysis.esr"          # STRUDS delegation produces raw artifacts
+    if out.is_file() and out.stat().st_size:
+        try:
+            data = json.loads(out.read_text(encoding="utf-8"))
+        except json.JSONDecodeError as exc:
+            raise DesignFailed(f"solver_output.json unparseable: {exc}") from None
+        if not isinstance(data, dict) or not data:
+            raise DesignFailed("solver_output.json is empty")
+    elif not (alt.is_file() and alt.stat().st_size):
+        raise DesignFailed("solver produced neither solver_output.json nor analysis.esr")
     return {"solver_output.json": out} if out.is_file() else {"analysis.esr": alt}
```

Same pattern for `postprocess` when the design phase lands. Rule: **the generic lane validates existence/size/universally, parses JSON only when the artifact is declared JSON.**

### A.3 Landing discipline (unchanged, because it is right)

One phase per commit, live-proven, `tools/pt2/` golden runs as baseline, and each delegation commit must include its harvest map marked with what was verified live vs. assumed.

---

## Part B — proof recipes for the four unproven items

These are deliberately desktop-real but solver-free, so they run without consuming a license seat or touching a live model.

### B.1 P1 hung probe — a real wedged window, no STRUDS needed

A tkinter window whose thread stops pumping is *exactly* the `IsHungAppWindow` condition:

```python
# tools/test_hung_probe.py  (pytest, win32-only: skipif not sys.platform == "win32")
import subprocess, sys, textwrap, time
import pytest

WEDGED = textwrap.dedent('''
    import tkinter as tk, time
    r = tk.Tk(); r.title("wedged-probe"); r.geometry("220x100")
    r.update()          # map the window, then stop pumping messages
    time.sleep(600)
''')
ALIVE = WEDGED.replace("time.sleep(600)", "r.mainloop()")   # pumps forever

def _hwnd_by_title(title):
    import win32gui
    out = []
    win32gui.EnumWindows(lambda h, _: out.append(h)
                         if title in win32gui.GetWindowText(h) else True, None)
    return out[0] if out else None

@pytest.mark.parametrize("script,expected", [(WEDGED, True), (ALIVE, False)],
                         ids=["wedged", "alive"])
def test_is_hung_discriminates(script, expected):
    from struds_dialogs import is_hung
    proc = subprocess.Popen([sys.executable, "-c", script])
    try:
        hwnd = None
        for _ in range(40):                     # up to ~4 s to map
            hwnd = _hwnd_by_title("wedged-probe")
            if hwnd:
                break
            time.sleep(0.1)
        assert hwnd, "harness window never appeared"
        time.sleep(2.0)                         # Windows marks hung after ~5 s idle;
        deadline = time.monotonic() + 10        # poll rather than sleep a fixed 5 s
        seen = False
        while time.monotonic() < deadline:
            if is_hung(hwnd) is expected:
                seen = True
                break
            time.sleep(0.5)
        assert seen, f"is_hung should be {expected} for the {script[:12]...} harness"
    finally:
        proc.kill()
```

What this proves: the probe **discriminates** (True for a wedged thread, False for a pumping one) — which is the property P1 depends on. What it does **not** prove: that an MFC `strudwin.exe` wedge trips it. That still needs the one E2E you already have a fixture for: re-drive the pt2 scenario once and assert the receipt shows an abort at ≪ the phase budget with `"hung": true` in the detail. Mark it `@pytest.mark.live` so the gate suite can exclude it on machines without STRUDS.

### B.2 P2 evidence bridge — drive `abort()` with a FakeDriver

```python
# tools/test_evidence_bridge.py
def test_abort_captures_screenshot(tmp_path, monkeypatch):
    from tests.fakes.fake_solver import FakeDriver      # already exists for the lane
    import pipeline as pl, pipeline_state as ps
    state = ps.State(run_id=pl.new_run_id(), phase="MODEL_BUILD", phase_index=2)
    code = pl.abort(tmp_path, state, "MODEL_BUILD", pl.Code.DIALOG_HANG,
                    "test abort", driver=fake_driver, session=fake_session)
    receipt = json.loads((tmp_path / "receipt.json").read_text())
    ev = receipt["evidence"]
    assert ev.get("diagnostics_bundle"), "bundle path missing from evidence"
    shots = ev.get("screenshots") or []
    if shots:
        assert Path(shots[0]).is_file() and Path(shots[0]).stat().st_size > 0
    else:
        pytest.skip("headless session — pyautogui cannot capture; run on the STRUDS desktop")
```

The skip branch is important: on a headless service session the screenshot *correctly* fails, and the test must not lie about it. The `diagnostics_bundle` assertion (window tree text file) holds even headless, so you always assert *something* landed.

### B.3 P7 — feed a real `FailSafeException` through the translation

```python
def test_failsafe_is_typed(tmp_path, monkeypatch):
    import pipeline as pl
    import pyautogui
    def explode(*a, **k):        # stub runner that trips the failsafe
        raise pyautogui.FailSafeException()
    monkeypatch.setattr(pl, "RUNNERS", {"MODEL_BUILD": explode})
    state = ps.State(run_id=pl.new_run_id(), phase="MODEL_BUILD", phase_index=2)
    code = pl.run(tmp_path, state, fake_driver, fake_exe)
    receipt = json.loads((tmp_path / "receipt.json").read_text())
    assert receipt["code"] == int(pl.Code.INTERNAL)
    assert "failsafe" in receipt["message"].lower()
```

(If the translation lives in `run_struds_pipeline`'s path instead, point the stub at that runner — same assertion shape.)

### B.4 P8 — missing STAAD report is a typed exit, not a traceback

```python
def test_assess_missing_report_is_typed(tmp_path):
    import subprocess, sys
    r = subprocess.run([sys.executable, "staad_assess.py", str(tmp_path / "nowhere")],
                       capture_output=True, text=True)
    assert r.returncode == 10-family-code, r.stderr      # exact code per your patch
    payload = json.loads(r.stdout or (path/of/receipt))
    assert payload["code_name"] == "SOLVER_UNAVAILABLE"
```

---

## Part C — what stays honestly open after 003

1. **P1 against real MFC:** the tkinter harness proves the Win32 property; the live pt2 re-drive proves the app. Both are needed; only the second is slow.
2. **`draw`/`postprocess` harvest maps** are declared empty/`ADAPT` — they can only be finalized after the first live delegation of phases 4–5.
3. **`launch` ownership** (A.1 note): until you decide owner-stack-launch vs driver-launch, keep exactly one of the two enabled per run — the flag for that belongs in config, not in an `if` buried in the driver.

## Grade target

P3 fixed + B.1–B.4 green moves this from B− to A− for everything except the live MFC re-drive, which is a five-minute manual run, not a code item.
