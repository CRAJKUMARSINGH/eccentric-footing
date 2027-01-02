"""Patch 011 — the honest solver state.

Every test here runs offline (no STRUDWIN, no desktop).  Each one pins a
defect that was read out of the code at ``70409dd`` and is named for the
workstream that fixes it:

E1  StrudsWatcher classified every recognised dialog as "unknown"
E2  a solver killed by the hang monitor was reported as a model-build failure
E3  abort evidence never listed the dialogs on screen
E4  the desktop session lock was neither exclusive nor kept fresh
E5  a refused run left a traceback or nothing, never a typed receipt
E6  ``--execute`` on the fake lane produced synthetic artifacts marked DONE
E7  the ``test-struds`` verify phase re-ran the whole suite
E8  running the tests appended fake failures to the operator's run log
R23 tracked paths must not collide by case
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "tools")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import pipeline  # noqa: E402
import pipeline_state as ps  # noqa: E402
import solver_status  # noqa: E402
import struds_driver  # noqa: E402
import struds_preflight as pf  # noqa: E402
import struds_session as ss  # noqa: E402
from tools import gate_repo, lane_entry, verify  # noqa: E402

pytestmark = pytest.mark.offline


# ------------------------------------------------------------------ helpers

def _dialogs(monkeypatch, wins, image="strudwin.exe"):
    monkeypatch.setattr(struds_driver.ui, "dialogs", lambda: list(wins))
    monkeypatch.setattr(struds_driver, "_owner_image", lambda hwnd: image)


def _solver(monkeypatch, tmp_path, binary=None):
    """A resolvable strudwin.exe and a private session lock."""
    monkeypatch.setenv("ECC_REPO_ROOT", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ss, "DEFAULT_LOCK", tmp_path / "session.lock")
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\x00" * 62)
    monkeypatch.setattr(pf, "resolve_exe", lambda override=None, **kw: (exe, [str(exe)]))
    monkeypatch.setattr(pf, "check_binary", lambda path, **kw: binary or pf.Result(
        pf.Code.OK, "PF-03", "pinned"))
    return exe


def _delegated(monkeypatch):
    monkeypatch.setenv("ECC_LANE", "delegated")
    monkeypatch.setattr(struds_driver, "LANE", "delegated")


def _intake(tmp_path, payload=None):
    path = tmp_path / "intake.json"
    path.write_text(json.dumps(payload or {"member_schedule": {
        "beam_section": "B300x450", "column_section": "C230x450"}}),
        encoding="utf-8")
    return path


def _only_run(tmp_path) -> Path:
    runs = [d for d in (tmp_path / "output" / "runs").iterdir() if d.is_dir()]
    assert len(runs) == 1, runs
    return runs[0]


def _receipt(run_dir: Path) -> dict:
    return json.loads((run_dir / "receipt.json").read_text(encoding="utf-8"))


def _no_desktop(*a, **k):
    raise AssertionError("the desktop must not be reached")


# ----------------------------------------------------------------------- E1

@pytest.mark.parametrize("title", [
    "Generation Complete", "STRUDS", "Save changes to model?", "Sharing Violation"])
def test_e1_recognised_dialog_is_modal_not_unknown(monkeypatch, title):
    _dialogs(monkeypatch, [(101, title, None)])
    dialog = struds_driver.StrudsWatcher(pid=1).poll()
    assert dialog is not None and dialog.kind == "modal"


def test_e1_assertion_stays_mfc_assert(monkeypatch):
    _dialogs(monkeypatch, [(102, "Microsoft Visual C++ Debug Library", None)])
    assert struds_driver.StrudsWatcher(pid=1).poll().kind == "mfc_assert"


def test_e1_unrecognised_solver_dialog_is_unknown(monkeypatch):
    _dialogs(monkeypatch, [(103, "Something nobody classified", None)], image="design.exe")
    assert struds_driver.StrudsWatcher(pid=1).poll().kind == "unknown"


def test_e1_foreign_dialog_is_evidence_not_an_abort(monkeypatch):
    _dialogs(monkeypatch, [(104, "Notepad", None)], image="notepad.exe")
    watcher = struds_driver.StrudsWatcher(pid=1)
    assert watcher.poll() is None
    assert watcher.drain() == [{"hwnd": 104, "title": "Notepad",
                                "kind": "foreign", "image": "notepad.exe"}]


def test_e1_unknown_owner_fails_closed(monkeypatch):
    _dialogs(monkeypatch, [(105, "Mystery", None)], image=None)
    assert struds_driver.StrudsWatcher(pid=1).poll().kind == "unknown"


def test_e1_benign_dialog_no_longer_aborts_the_phase(tmp_path, monkeypatch):
    """End to end through pipeline.run_phase with the real watcher class."""
    _dialogs(monkeypatch, [(106, "Generation Complete", None)])
    answered = []
    monkeypatch.setattr(struds_driver._dialogs, "handle_dialogs",
                        lambda pid=None, log=print: answered.append(pid) or 1)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    state = ps.State(run_id="e1", input_hash="h", solver={"sha256": "x"},
                     phase_index=ps.PHASES.index("MODEL_BUILD"))
    ps.save(run_dir, state)
    watcher = struds_driver.StrudsWatcher(pid=77)
    driver = types.SimpleNamespace(watcher=lambda: watcher,
                                   is_alive=lambda s: True, kill=lambda s: None)
    ran = []

    def runner(run_dir, state, driver, session, staging, remaining):
        ran.append(True)
        (staging / "model.bld").write_bytes(b"ok")

    pipeline.run_phase(run_dir, state, "MODEL_BUILD", runner, driver,
                       types.SimpleNamespace(hwnd=1), timeout_s=10.0)
    assert ran and answered == [77]


# ----------------------------------------------------------------------- E2

def test_e2_typed_error_after_hang_kill_is_reported_as_the_hang(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "HANG_POLL_S", 0.05)
    killed = threading.Event()
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    state = ps.State(run_id="e2", input_hash="h", solver={"sha256": "x"},
                     phase_index=ps.PHASES.index("MODEL_BUILD"))
    ps.save(run_dir, state)
    quiet = types.SimpleNamespace(poll=lambda: None, dismiss=lambda d: None,
                                  drain=lambda: [])
    driver = types.SimpleNamespace(watcher=lambda: quiet,
                                   is_alive=lambda s: False,
                                   kill=lambda s: killed.set())

    def runner(run_dir, state, driver, session, staging, remaining):
        killed.wait(10)
        # what struds_driver._delegate raises when the owner phase errors out
        raise pipeline.ModelBuildFailed("build_model: phase2_repair raised ProcessGone()")

    with pytest.raises(pipeline.PhaseTimeout) as caught:
        pipeline.run_phase(run_dir, state, "MODEL_BUILD", runner, driver,
                           types.SimpleNamespace(hwnd=1), timeout_s=10.0)
    assert caught.value.detail == {"hung": True}
    assert caught.value.code is pf.Code.DIALOG_HANG


# ----------------------------------------------------------------------- E3

def test_e3_abort_evidence_lists_the_dialog_on_screen(tmp_path):
    from tests.fakes.fake_solver import FakeDriver
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "intake.json").write_text('{"k": 1}', encoding="utf-8")
    state = ps.State(run_id="e3", input_hash="h", solver={"sha256": "x"})
    ps.save(run_dir, state)
    code = pipeline.run(run_dir, state, FakeDriver("mfc_assert_floor2"),
                        tmp_path / "strudwin.exe")
    assert code == int(pf.Code.MFC_ASSERT)
    dialogs = _receipt(run_dir)["evidence"]["dialogs"]
    assert dialogs and dialogs[0]["kind"] == "mfc_assert"


# ----------------------------------------------------------------------- E4

def test_e4_simultaneous_acquire_has_exactly_one_winner(tmp_path):
    for round_no in range(25):
        path = tmp_path / f"race{round_no}.lock"
        gate = threading.Barrier(4)
        wins = []

        def contend(path=path, gate=gate, wins=wins):
            lock = ss.SessionLock(path, owner="racer")
            gate.wait()
            wins.append(lock.acquire(block=False)["acquired"])

        threads = [threading.Thread(target=contend) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert wins.count(True) == 1, (round_no, wins)


def test_e4_half_written_lock_is_not_stolen_but_old_debris_is(tmp_path):
    path = tmp_path / "s.lock"
    path.write_bytes(b"")                       # a writer between create and write
    assert ss.SessionLock(path, owner="b").acquire(block=False)["acquired"] is False
    old = time.time() - ss.UNREADABLE_GRACE_S - 5
    os.utime(path, (old, old))
    assert ss.SessionLock(path, owner="b").acquire(block=False)["acquired"] is True


def test_e4_heartbeat_keeps_a_long_run_from_going_stale(tmp_path):
    path = tmp_path / "s.lock"
    holder = ss.SessionLock(path, owner="long-run", stale_after=0.6)
    assert holder.acquire()["acquired"]
    with holder.heartbeat(interval_s=0.1):
        time.sleep(1.2)                         # twice the stale age
        intruder = ss.SessionLock(path, owner="second", stale_after=0.6)
        assert intruder.acquire(block=False)["acquired"] is False
    time.sleep(0.9)                             # heartbeat stopped: now stale
    assert ss.SessionLock(path, owner="second",
                          stale_after=0.6).acquire(block=False)["acquired"] is True
    assert holder.refresh() is False            # and the old holder knows it lost


def test_e4_blocking_acquire_gives_up_at_its_timeout(tmp_path):
    path = tmp_path / "s.lock"
    assert ss.SessionLock(path, owner="a").acquire()["acquired"]
    started = time.monotonic()
    res = ss.SessionLock(path, owner="b").acquire(block=True, poll_s=0.05, timeout_s=0.3)
    assert res["acquired"] is False and res["holder"]["owner"] == "a"
    assert time.monotonic() - started < 5


def test_e4_lane_entry_refuses_a_busy_desktop_with_a_receipt(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    _delegated(monkeypatch)
    monkeypatch.setattr("pipeline.run", _no_desktop)
    assert ss.SessionLock(ss.DEFAULT_LOCK, owner="other-run").acquire()["acquired"]

    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])

    assert rc == int(pf.Code.INSTANCE_BUSY)
    run_dir = _only_run(tmp_path)
    receipt = _receipt(run_dir)
    assert receipt["code_name"] == "INSTANCE_BUSY" and "other-run" in receipt["message"]
    assert json.loads((run_dir / "pipeline_state.json").read_text())["terminal"] == "FAILED"
    assert ss.SessionLock(ss.DEFAULT_LOCK).read()["owner"] == "other-run"   # untouched


def test_e4_lane_entry_releases_the_lock_when_the_run_ends(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    _delegated(monkeypatch)
    held = {}
    monkeypatch.setattr("pipeline.run", lambda rd, st, drv, exe: held.update(
        owner=ss.SessionLock(ss.DEFAULT_LOCK).read()["owner"]) or 0)
    assert lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"]) == 0
    assert held["owner"].startswith("lane_entry:delegated:")
    assert not ss.DEFAULT_LOCK.exists()


# ----------------------------------------------------------------------- E5

def test_e5_unpinned_solver_is_a_receipt_not_a_traceback(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path, binary=pf.Result(
        pf.Code.SOLVER_UNPINNED, "PF-03", "no pin for strudwin.exe"))
    _delegated(monkeypatch)
    monkeypatch.setattr("pipeline.run", _no_desktop)
    monkeypatch.setattr(struds_driver, "select_driver", _no_desktop)

    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])

    assert rc == int(pf.Code.SOLVER_UNPINNED)
    receipt = _receipt(_only_run(tmp_path))
    assert receipt["code_name"] == "SOLVER_UNPINNED" and receipt["remediation"]
    assert not ss.DEFAULT_LOCK.exists()


def test_e5_execute_without_intake_is_a_receipt(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    _delegated(monkeypatch)
    monkeypatch.setattr("pipeline.run", _no_desktop)
    assert lane_entry.main(["--execute"]) == int(pf.Code.INTAKE_INVALID)
    assert _receipt(_only_run(tmp_path))["code_name"] == "INTAKE_INVALID"


def test_e5_intake_without_sections_is_a_receipt(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    _delegated(monkeypatch)
    monkeypatch.setattr("pipeline.run", _no_desktop)
    rc = lane_entry.main(["--intake", str(_intake(tmp_path, {"project": "p"})), "--execute"])
    assert rc == int(pf.Code.INTAKE_INVALID)
    run_dir = _only_run(tmp_path)
    assert _receipt(run_dir)["code_name"] == "INTAKE_INVALID"
    assert json.loads((run_dir / "pipeline_state.json").read_text())["terminal"] == "FAILED"
    assert not ss.DEFAULT_LOCK.exists()


def test_e5_wrong_executable_is_not_driven_as_struds(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    staad = tmp_path / "STAAD.Pro.exe"
    staad.write_bytes(b"MZ" + b"\x00" * 62)
    monkeypatch.setattr(pf, "resolve_exe", lambda override=None, **kw: (staad, [str(staad)]))
    _delegated(monkeypatch)
    monkeypatch.setattr("pipeline.run", _no_desktop)
    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])
    assert rc == int(pf.Code.NOT_INSTALLED)
    assert "not strudwin.exe" in _receipt(_only_run(tmp_path))["message"]


def test_e5_preflight_only_writes_an_ok_receipt_with_the_verdict(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    monkeypatch.setattr("pipeline.run", _no_desktop)
    assert lane_entry.main([]) == 0
    receipt = _receipt(_only_run(tmp_path))
    assert receipt["code"] == 0
    assert receipt["evidence"]["availability"]["state"] in solver_status.STATES


def test_e5_machine_without_the_desktop_stack_is_not_installed(tmp_path, monkeypatch):
    monkeypatch.setattr(struds_driver.ui, "WINDOWS_AUTOMATION", False)
    monkeypatch.setattr(struds_driver.subprocess, "Popen", _no_desktop)
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ")
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    state = ps.State(run_id="e5", input_hash="h", solver={"sha256": "x"})
    ps.save(run_dir, state)
    monkeypatch.setattr(pipeline, "capture_evidence", lambda *a, **k: {})

    code = pipeline.run(run_dir, state, struds_driver.StrudsDriver(exe), exe)

    assert code == int(pf.Code.NOT_INSTALLED)
    assert _receipt(run_dir)["code_name"] == "NOT_INSTALLED"
    assert ps.load(run_dir).terminal == "FAILED"


def _report(live=True, exe="C:/STRUDWIN/strudwin.exe"):
    return {"struds_exe": exe if live else None, "live_ready": live,
            "blocking_reasons": [] if live else ["strudwin.exe not found"],
            "warnings": []}


def test_e5_availability_states(tmp_path, monkeypatch):
    lock = tmp_path / "s.lock"
    monkeypatch.setattr("tools.preflight.report", lambda: _report(live=False))
    verdict = solver_status.availability(tmp_path, lock)
    assert (verdict["state"], verdict["code_name"]) == ("UNAVAILABLE", "NOT_INSTALLED")
    assert verdict["reasons"] and verdict["remediation"]

    monkeypatch.setattr("tools.preflight.report", lambda: _report(live=True))
    monkeypatch.setattr(solver_status, "_pin_result", lambda exe, root: pf.Result(
        pf.Code.SOLVER_UNPINNED, "PF-03", "no pin for strudwin.exe"))
    verdict = solver_status.availability(tmp_path, lock)
    assert (verdict["state"], verdict["code"]) == ("UNPINNED", 22)

    monkeypatch.setattr(solver_status, "_pin_result", lambda exe, root: pf.Result(
        pf.Code.OK, "PF-03", "binary present and pinned"))
    verdict = solver_status.availability(tmp_path, lock)
    assert verdict["state"] == "READY" and verdict["ready"] and not verdict["remediation"]

    assert ss.SessionLock(lock, owner="live-run").acquire()["acquired"]
    verdict = solver_status.availability(tmp_path, lock)
    assert (verdict["state"], verdict["code_name"]) == ("BUSY", "INSTANCE_BUSY")
    assert verdict["lock"]["owner"] == "live-run"


def test_e5_availability_never_raises(tmp_path, monkeypatch):
    def boom():
        raise RuntimeError("probe exploded")
    monkeypatch.setattr("tools.preflight.report", boom)
    verdict = solver_status.availability(tmp_path, tmp_path / "s.lock")
    assert verdict["state"] == "UNAVAILABLE" and "probe exploded" in verdict["reasons"][0]


def test_e5_last_receipt_is_the_newest_contract_receipt(tmp_path):
    for name, code, age in (("20261201T000000Z-aaaaaa", 14, 100), ("20261202T000000Z-bbbbbb", 22, 0)):
        d = tmp_path / "output" / "runs" / name
        d.mkdir(parents=True)
        (d / "receipt.json").write_text(json.dumps({
            "run_id": name, "phase": "preflight", "code": code,
            "code_name": pf.Code(code).name, "message": "m"}), encoding="utf-8")
        stamp = time.time() - age
        os.utime(d / "receipt.json", (stamp, stamp))
    latest = solver_status.last_receipt(tmp_path)
    assert latest["code_name"] == "SOLVER_UNPINNED" and latest["remediation"]


def test_e5_snapshot_carries_the_solver_verdict(tmp_path, monkeypatch):
    import automation_state
    snap = automation_state.snapshot(tmp_path)
    assert snap["solver"]["state"] in solver_status.STATES

    def boom(root=None, lock_path=None):
        raise RuntimeError("probe exploded")
    monkeypatch.setattr(solver_status, "availability", boom)
    snap = automation_state.snapshot(tmp_path)
    assert snap["solver"]["state"] == "UNAVAILABLE" and snap["available"] is True


class _Proc:
    pid = 4242

    def __init__(self, *a, **k):
        _Proc.spawned.append(a[0])

    def poll(self):
        return None


@pytest.fixture
def trigger(monkeypatch):
    import subprocess

    import app_server
    _Proc.spawned = []
    monkeypatch.setattr(subprocess, "Popen", _Proc)
    monkeypatch.setitem(app_server._TRIGGER, "proc", None)
    return app_server.app.test_client()


def test_e5_api_solver_reports_the_state(trigger, monkeypatch):
    monkeypatch.setattr("tools.preflight.find_struds_exe", lambda: None)
    body = trigger.get("/api/solver").get_json()
    assert body["status"] == "unavailable" and body["state"] == "UNAVAILABLE"
    assert body["code_name"] == "NOT_INSTALLED" and body["remediation"]


def test_e5_delegated_trigger_is_refused_with_the_reason(trigger, monkeypatch):
    monkeypatch.setattr(solver_status, "availability", lambda *a, **k: {
        "ready": False, "state": "UNPINNED", "reasons": ["no pin"]})
    resp = trigger.post("/api/pipeline/run", json={"chain": "delegated"})
    assert resp.status_code == 409
    assert resp.get_json()["solver"]["state"] == "UNPINNED" and not _Proc.spawned


def test_e5_delegated_trigger_needs_an_intake_inside_the_repo(trigger, monkeypatch):
    monkeypatch.setattr(solver_status, "availability", lambda *a, **k: {
        "ready": True, "state": "READY"})
    assert trigger.post("/api/pipeline/run", json={"chain": "delegated"}).status_code == 400
    escape = trigger.post("/api/pipeline/run",
                          json={"chain": "delegated", "intake": "../outside.json"})
    assert escape.status_code == 400 and not _Proc.spawned
    ok = trigger.post("/api/pipeline/run",
                      json={"chain": "delegated", "intake": "peb/example_input.json"})
    assert ok.status_code == 200
    assert _Proc.spawned[0][-2] == "--intake" and "--execute" in _Proc.spawned[0]


def test_e4_second_trigger_while_one_runs_is_refused(trigger):
    assert trigger.post("/api/pipeline/run", json={"chain": "shadow"}).status_code == 200
    again = trigger.post("/api/pipeline/run", json={"chain": "shadow"})
    assert again.status_code == 409 and again.get_json()["busy"] is True
    assert len(_Proc.spawned) == 1


# ----------------------------------------------------------------------- E6

def test_e6_execute_on_the_fake_lane_is_refused_without_simulate(tmp_path, monkeypatch, capsys):
    _solver(monkeypatch, tmp_path)
    monkeypatch.setenv("ECC_LANE", "fake")
    monkeypatch.setattr("pipeline.run", _no_desktop)
    with pytest.raises(SystemExit) as caught:
        lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute"])
    assert caught.value.code == 2 and "--simulate" in capsys.readouterr().err
    assert not (tmp_path / "output").exists()       # nothing recorded as a run


def test_e6_simulated_run_is_stamped(tmp_path, monkeypatch):
    _solver(monkeypatch, tmp_path)
    monkeypatch.setenv("ECC_LANE", "fake")
    monkeypatch.setattr(struds_driver, "LANE", "fake")
    rc = lane_entry.main(["--intake", str(_intake(tmp_path)), "--execute", "--simulate"])
    assert rc == 0
    marker = json.loads((_only_run(tmp_path) / "SIMULATED.json").read_text())
    assert marker["simulated"] is True and marker["lane"] == "fake"


# ----------------------------------------------------------------------- E7

def test_e7_desktop_phase_selects_only_desktop_tests():
    cmd = next(cmd for name, cmd, _ in verify.PHASES if name == "test-struds")
    assert cmd[cmd.index("-m") + 1:cmd.index("-m") + 3] == ["pytest", "tests/"]
    marker = cmd[len(cmd) - 1 - cmd[::-1].index("-m") + 1]
    assert marker == "struds" and "--live-struds" in cmd


# ----------------------------------------------------------------------- E8

def test_e8_tests_do_not_write_the_operators_run_log(tmp_path, monkeypatch):
    import struds_dialogs
    tracked = ROOT / "output" / "pipeline_run.jsonl"
    assert struds_dialogs.RunLog().path != tracked          # conftest redirected it
    monkeypatch.setenv("STRUDS_RUNLOG", str(tmp_path / "run.jsonl"))
    assert struds_dialogs.RunLog().path == tmp_path / "run.jsonl"
    monkeypatch.delenv("STRUDS_RUNLOG")
    assert struds_dialogs.RunLog().path == tracked          # production default kept
    assert struds_dialogs.RunLog(tmp_path / "x.jsonl").path == tmp_path / "x.jsonl"


# ---------------------------------------------------------------------- R23

def test_r23_flags_paths_that_differ_only_by_case(monkeypatch):
    import subprocess
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: types.SimpleNamespace(
        stdout="README.md\0docs/a.md\0readme.md\0"))
    status, detail = gate_repo.r23()
    assert status == "fail" and "README.md ~ readme.md" in detail


def test_r23_passes_on_this_repository():
    assert gate_repo.r23()[0] in ("pass", "skip")
