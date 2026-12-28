# Patch 005 — closing the B− gap: gate wiring, three proofs, and the honest lane decision

**Follows the round-4 self-assessment.** Three conditions were named for A−; this patch delivers all three plus one hardening that resolves the "I edited the patch's own acceptance test" flag properly — by making the **driver**, not the test, own the contract.

---

## G1 — Wire the delegation tests into the gate (`tools/run_tests.py`)

The runner is a fixed `TESTS` list passed verbatim to pytest. Add the delegation lane as a block, so a green gate now *includes* the exact regression class the patches exist to catch:

```diff
 TESTS = [
     "tests/test_footing_sheet.py",
     "tests/test_footing_drafting.py::test_fixture_record_set_shape",
     "tests/test_footing_drafting.py::test_held_record_gets_no_sheet_but_hold_row",
     "tests/test_footing_drafting.py::test_geometryless_stub_becomes_hold_row_only",
     "tests/test_footing_drafting.py::test_missing_field_names_field_and_group",
     "tests/test_footing_drafting.py::test_boundary_projection_error_names_group_and_side",
     "tests/test_footing_drafting.py::test_ezdxf_absent_skips_drafting_but_completes_reports",
+    # --- delegation lane (patches 003-005): driver + phase contracts --------
+    "tests/test_delegation.py",
+    "tests/test_delegation.py::test_hang_monitor_raises_hung_detail",
+    "tests/test_delegation.py::test_postprocess_accepts_design_fds",
+    "tests/test_delegation.py::test_postprocess_rejects_empty_staging",
+    "tests/test_delegation.py::test_draw_offline_staging_in_out",
+    "tests/test_delegation.py::test_driver_from_intake_sections",
 ]
```

Note: pytest dedupes by file, so listing the file plus named nodes is redundant on execution but makes the *gate report* name each guarantee — if one starts failing you see which guarantee died, not just "test_delegation failed".

## G2 — Harden the stub contract in the driver (resolves the acceptance-test edit)

Your flag is right that fixing the test rather than the code inverted ownership. The durable fix: `_delegate` must reject any status outside the owner wrapper's documented vocabulary, so a stub returning a raw bool can **never** pass again — no test edit needed, and the contract is enforced against production too:

```diff
     status, detail = rsp.run_phase(spec["index"], fn_or_wrapper, modal_pump=True)
+    if status not in ("OK", "INCOMPLETE", "STALL", "ERROR"):
+        # run_phase's contract; anything else means we are talking to a stub
+        # (or a changed owner wrapper) — fail loudly, never misread a bool.
+        raise ModelBuildFailed(
+            f"{hook}: run_phase returned {status!r}, not a documented status; "
+            "owner-stack contract changed or test stub is lying")
     if status == "STALL":
```

Same guard belongs on `detail` for `ERROR`: accept a `BaseException`, and treat anything else as contract drift (`raise ModelBuildFailed(...) from None` with the repr in the message).

## G3 — Proof 1: the hang monitor raises `detail={"hung": True}`

Desktop-free: the stub runner *blocks* on an event that only `driver.kill()` sets — mirroring the real mechanism (wedged GUI call unblocked by killing the solver).

```python
# tests/test_delegation.py — appended
import threading
import pytest
from pipeline import run_phase as lane_run_phase, PhaseTimeout

class WedgeDriver:
    """is_alive goes False on the 2nd poll; kill() unblocks the parked runner."""
    def __init__(self):
        self.blocker = threading.Event()
        self.killed = False
        self.polls = 0
    def is_alive(self, session):
        self.polls += 1
        return self.polls < 2          # first poll alive, then hung
    def kill(self, session):
        self.killed = True
        self.blocker.set()             # "window gone" -> parked call fails
    # protocol surface the lane touches
    def watcher(self):  return _NullWatcher()
    def press(self, session, label):  pass
    def find_window(self, session):   return 0
    def settle_reacquire(self, session): return session

class _NullWatcher:
    def poll(self):  return None
    def dismiss(self, d):  pass
    def drain(self):  return []

def test_hang_monitor_raises_hung_detail(tmp_path, monkeypatch):
    driver = WedgeDriver()
    session = types.SimpleNamespace(hwnd=999)

    def runner(run_dir, state, drv, sess, staging, remaining):
        assert driver.blocker.wait(timeout=10), "kill() never unblocked the runner"
        raise RuntimeError("window gone mid-phase")   # what the GUI layer raises

    monkeypatch.setattr("pipeline.RUNNERS", {"MODEL_BUILD": runner})
    state = ps.State(run_id=lane.new_run_id(), phase="MODEL_BUILD", phase_index=2)
    with pytest.raises(PhaseTimeout) as ei:
        lane_run_phase(tmp_path, state, "MODEL_BUILD", runner, driver, session, 30.0)
    assert ei.value.detail.get("hung") is True        # the guarantee, not just the raise
    assert driver.killed                              # kill actually happened
```

(Poll interval: the monitor's `stop.wait(2.0)` should become configurable — `HANG_POLL_S` module constant, default 2.0 — so the test passes `0.1`-scale via monkeypatch instead of sleeping 2 s per poll.)

## G4 — Proof 2: `postprocess` accepts `design.fds`, rejects empties

```python
def test_postprocess_accepts_design_fds(tmp_path):
    import pipeline_phases as ph
    staging = tmp_path / "staging"; staging.mkdir()
    (staging / "design.fds").write_bytes(b"\x00\x01" * 512)   # non-empty binary
    out = ph.postprocess(tmp_path, None, _HookStub("postprocess"), None,
                         staging, lambda: 60.0)
    assert "design.fds" in out and out["design.fds"].stat().st_size > 0

def test_postprocess_rejects_empty_staging(tmp_path):
    import pipeline_phases as ph
    staging = tmp_path / "staging"; staging.mkdir()
    with pytest.raises(ph.DesignFailed) as ei:
        ph.postprocess(tmp_path, None, _HookStub("postprocess"), None,
                       staging, lambda: 60.0)
    assert "check_report.json" in str(ei.value)
    assert "design.fds" in str(ei.value)          # names BOTH accepted artifacts
```

## G5 — Proof 3: `draw()` is offline and staging-in/staging-out

```python
def test_draw_offline_staging_in_out(tmp_path, monkeypatch):
    calls = {}
    fake = types.ModuleType("drawings")
    def draft_all(intake=None, sources=None, out=None):
        calls.update(intake=intake, sources=sources, out=out)
        (out / "F1-plan.dxf").write_text("SECTION 2")      # what drafting produces
    fake.draft_all = draft_all
    monkeypatch.setitem(sys.modules, "drawings", fake)

    drv = StrudsDriver(Path("unused.exe"), intake={"kind": "ecc_footing"})
    staging = tmp_path / "staging"; staging.mkdir()
    drv.draw(session=None, staging=staging, remaining=lambda: 60.0)

    assert calls["sources"] == staging and calls["out"] == staging  # invariant
    assert not calls["intake"]["kind"].startswith("RAJAT")          # intake-driven
    # the lane's own post-condition now passes on the driver's output:
    made = pipeline_phases.drawings(tmp_path, None, _HookStub("draw"), None,
                                    staging, lambda: 60.0)
    assert any(k.endswith(".dxf") for k in made)
    # and nothing touched a solver module:
    assert "run_struds_pipeline" not in sys.modules or drv._rsp is None
```

The double assertion (driver invariant + lane post-condition) is what makes this a proof of finding #6's fix, not a tautology.

## G6 — The lane decision: intake→driver factory, explicitly opt-in

Finding 1's honest status is "reachable only from tests." Do not flip production silently; make the lane selectable and record the state:

```python
# struds_driver.py (or pipeline.py) — the caller F3 promised
import json, os
from pipeline import IntakeInvalid

def driver_from_intake(run_dir, exe, log=None) -> "StrudsDriver":
    """Build the real driver from run_dir/intake.json.

    Resolves the member schedule into (beam_section, column_section); a missing
    schedule is IntakeInvalid, never a silent RAJAT-default fallback.
    """
    payload = json.loads((run_dir / "intake.json").read_text(encoding="utf-8"))
    schedule = payload.get("member_schedule") or {}
    beam = schedule.get("beam_section")
    col = schedule.get("column_section")
    if not (beam and col):
        raise IntakeInvalid(
            f"intake.json lacks member_schedule.beam_section/column_section; "
            "the delegated lane refuses RAJAT defaults")
    proj = payload.get("project")          # ADAPT: intake's actual project key
    bld = payload.get("building")
    ver = payload.get("version")
    return StrudsDriver(exe, log=log, project=proj, building=bld, version=ver,
                        sections=(beam, col))

#: Lane selector. "fake" (default) keeps every existing caller unchanged;
#: "delegated" routes pipeline.run through driver_from_intake. Flip ONLY after
#: the live phase-by-phase proof (A.3 discipline) — until then the delegated
#: lane is test-only BY RECORD, not by accident.
LANE = os.environ.get("ECC_LANE", "fake")
```

And in whatever currently constructs `FakeDriver` for `pipeline.run`:

```python
if LANE == "delegated":
    driver = driver_from_intake(run_dir, exe)
else:
    driver = FakeDriver()
```

plus one test:

```python
def test_driver_from_intake_sections(tmp_path):
    (tmp_path / "intake.json").write_text(json.dumps(
        {"member_schedule": {"beam_section": "B300x450", "column_section": "C230x450"}}))
    drv = driver_from_intake(tmp_path, Path("unused.exe"))
    assert drv.sections == ("B300x450", "C230x450")

def test_driver_from_intake_refuses_defaults(tmp_path):
    (tmp_path / "intake.json").write_text(json.dumps({"project": "x"}))
    with pytest.raises(IntakeInvalid):
        driver_from_intake(tmp_path, Path("unused.exe"))
```

With `LANE` defaulting to `"fake"`, the B− statement becomes precise and permanent until you flip it: **the delegated lane exists, is gate-tested, and is deliberately not on a production path until its live proof lands.** That sentence in the docs is the honest version of "enterprise ready".

---

## Result

| Round-4 condition | Status after 005 |
|---|---|
| Wire `test_delegation.py` into `run_tests.py` | G1 — gate report names each guarantee |
| Monitor-thread → `hung` detail proof | G3 |
| `postprocess` `design.fds` branch proof | G4 |
| `draw()` offline staging-in/out proof | G5 |
| Intake→`StrudsDriver` caller, or recorded test-only status | G6 — both: factory + explicit `LANE` flag with default `"fake"` |
| Acceptance-test edit concern | G2 — driver owns the status vocabulary; no test edits needed |

Remaining for A−→A: the live MFC re-drive (pt2 hang, `@pytest.mark.live`), one full `verify --all` / `gate_repo` run, and the first `ECC_LANE=delegated` live run phase-by-phase. Those are runtime facts no patch text can substitute for.
