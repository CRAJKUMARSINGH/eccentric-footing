"""Offline residual-gap rules: shared readiness, durable status and safe resume."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import pytest

import automation_state
import pipeline
import pipeline_state as ps
import solver_status
import struds_driver
import struds_fake_driver
import struds_preflight as pf
import struds_session
from tools import lane_entry, preflight

pytestmark = pytest.mark.offline


def test_shared_resolver_filters_requested_names(monkeypatch, tmp_path):
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ")
    design = tmp_path / "design.exe"
    design.write_bytes(b"MZ")
    monkeypatch.setenv("STRUDS_EXE", str(exe))
    monkeypatch.setattr(pf, "KNOWN_ROOTS", (str(tmp_path),))
    monkeypatch.setattr(pf.shutil, "which", lambda _: None)
    assert pf.resolve_exe(names=("design.exe",))[0] == design


def test_dashboard_delegates_to_shared_resolver(monkeypatch, tmp_path):
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ")
    monkeypatch.delenv("STRUDS_EXE", raising=False)
    calls = []
    monkeypatch.setattr(pf, "resolve_exe", lambda override, **kw:
                        (calls.append(kw["names"]) or exe, [str(exe)]))
    assert preflight.find_struds_exe() == str(exe)
    assert calls == [("strudwin.exe",)]


def test_bad_explicit_override_does_not_fall_through(monkeypatch, tmp_path):
    monkeypatch.setenv("STRUDS_EXE", str(tmp_path / "absent.exe"))
    monkeypatch.setattr(pf, "resolve_exe", lambda *a, **kw: pytest.fail("fallback"))
    assert preflight.find_struds_exe() is None


def test_pin_file_is_anchored_to_repo(monkeypatch, tmp_path):
    monkeypatch.setenv("ECC_REPO_ROOT", str(tmp_path))
    monkeypatch.delenv("STRUDS_PIN_FILE", raising=False)
    (tmp_path / "solver_pins.json").write_text(json.dumps({"strudwin.exe": {"sha256": "abc"}}))
    assert pf._load_pin(None, "strudwin.exe") == {"sha256": "abc"}


def test_fake_driver_is_available_without_tests():
    from tests.fakes.fake_solver import FakeDriver
    assert FakeDriver is struds_fake_driver.FakeDriver
    assert "from tests.fakes" not in Path(struds_driver.__file__).read_text()


def test_staad_probe_failure_is_a_verdict(monkeypatch, tmp_path):
    import struds.staad_openstaad as staad
    monkeypatch.setattr(staad, "detect", lambda: (_ for _ in ()).throw(RuntimeError("probe failed")))
    monkeypatch.delenv("STAAD_CMD", raising=False)
    verdict = solver_status.staad_availability(tmp_path)
    assert verdict["state"] == "UNAVAILABLE"
    assert any("probe failed" in text for text in verdict["reasons"])


@pytest.mark.parametrize("terminal,status", [("DONE", "COMPLETED"), ("FAILED", "FAILED"), ("ABORTED", "FAILED")])
def test_contract_state_wins_over_log(tmp_path, monkeypatch, terminal, status):
    monkeypatch.setattr(automation_state, "_solver", lambda root: {})
    run = tmp_path / "output/runs/example"
    run.mkdir(parents=True)
    state = ps.State("example", "hash", {}, phase_index=3, terminal=terminal)
    ps.save(run, state)
    (tmp_path / "output/pipeline_run.jsonl").write_text('{"phase":"export","action":"completed"}\n')
    result = automation_state.snapshot(tmp_path)
    assert result["state_source"] == "run_state"
    assert result["status"] == status
    assert result["stage"] == "ANALYSIS_RUNNING"


def test_stalled_contract_requires_recovery():
    state = {"phase_state": "entered", "updated_at": "2020-01-01T00:00:00Z"}
    assert automation_state._contract_status(state, "MODEL_BUILD", time.time()) == "RECOVERY REQUIRED"


def _resume_fixture(monkeypatch, tmp_path):
    monkeypatch.setenv("ECC_REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("ECC_LANE", "fake")
    monkeypatch.setattr(struds_driver, "LANE", "fake")
    monkeypatch.setattr(struds_session, "DEFAULT_LOCK", tmp_path / "session.lock")
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ")
    monkeypatch.setattr(pf, "resolve_exe", lambda *a, **kw: (exe, []))
    monkeypatch.setattr(pf, "check_binary", lambda *a, **kw: pf.Result(pf.Code.OK))
    run = tmp_path / "output/runs/resume-example"
    run.mkdir(parents=True)
    (run / "intake.json").write_bytes(b"{}")
    state = ps.State(run.name, hashlib.sha256(b"{}").hexdigest(),
                     {"sha256": hashlib.sha256(b"MZ").hexdigest()}, phase_index=2)
    ps.save(run, state)
    return run


def test_lane_entry_resume_continues_recorded_phase(monkeypatch, tmp_path):
    run = _resume_fixture(monkeypatch, tmp_path)
    seen = []
    monkeypatch.setattr(pipeline, "run", lambda rd, st, drv, exe: seen.append(st.phase_index) or 0)
    assert lane_entry.main(["--resume", str(run), "--execute", "--simulate"]) == 0
    assert seen == [2]
    assert not (run / "receipt.json").exists()


def test_lane_entry_resume_refuses_on_input_change(monkeypatch, tmp_path):
    run = _resume_fixture(monkeypatch, tmp_path)
    before = (run / "pipeline_state.json").read_bytes()
    (run / "intake.json").write_bytes(b'{"changed":true}')
    monkeypatch.setattr(pipeline, "run", lambda *a: pytest.fail("must not run"))
    assert lane_entry.main(["--resume", str(run), "--execute", "--simulate"]) == 17
    receipt = json.loads((run / "resume_refusal.json").read_text())
    assert receipt["check"] == "RS-02"
    assert "R2 input_hash" in receipt["evidence"]["rules"]
    assert (run / "pipeline_state.json").read_bytes() == before
    assert not (run / "receipt.json").exists()


def test_resume_requires_execute():
    with pytest.raises(SystemExit) as exc:
        lane_entry.main(["--resume", "anything"])
    assert exc.value.code == 2


def test_resume_done_phase_advances_and_attaches(monkeypatch, tmp_path):
    state = ps.State("resume", "hash", {}, phase_index=2, phase_state="done")
    launched, phases = [], []
    class Driver:
        def launch(self, exe):
            launched.append(exe)
            return "session"
    monkeypatch.setattr(pipeline, "run_phase", lambda rd, st, phase, runner, drv, session, timeout:
                        phases.append((phase, session)) or session)
    monkeypatch.setattr(ps, "terminate", lambda *a: None)
    assert pipeline.run(tmp_path, state, Driver(), Path("solver.exe")) == 0
    assert launched == [Path("solver.exe")]
    assert phases[0] == ("SOLVE", "session")
    assert "MODEL_BUILD" not in [phase for phase, _ in phases]


@pytest.mark.parametrize("rule", ["R3", "R4", "R5", "R6"])
def test_resume_refusal_preserves_state_for_every_validation_rule(monkeypatch, tmp_path, rule):
    run = _resume_fixture(monkeypatch, tmp_path)
    state = ps.load(run)
    if rule == "R3":
        state.solver["sha256"] = "different-solver"
    elif rule == "R4":
        state.artifacts = {"artifacts/MODEL_BUILD/missing.std": "digest"}
    elif rule == "R5":
        state.terminal = "DONE"
    elif rule == "R6":
        state.attempts["MODEL_BUILD"] = ps.MAX_ATTEMPTS
    ps.save(run, state)
    before = (run / "pipeline_state.json").read_bytes()
    monkeypatch.setattr(pipeline, "run", lambda *a: pytest.fail("resume must be refused"))
    assert lane_entry.main(["--resume", str(run), "--execute", "--simulate"]) == 17
    receipt = json.loads((run / "resume_refusal.json").read_text())
    assert any(item.startswith(rule) for item in receipt["evidence"]["rules"])
    assert (run / "pipeline_state.json").read_bytes() == before
    assert not (run / "receipt.json").exists()
