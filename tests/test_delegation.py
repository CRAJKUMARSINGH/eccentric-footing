"""Patch 004 F7: exercise StrudsDriver._delegate itself — no desktop, no solver.

Guards the round-3 finding that FakeDriver short-circuited the whole delegation
path, so 2 of 4 hooks were broken while the suite stayed green.
"""
from __future__ import annotations

import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for _p in (str(ROOT), str(JIN), str(ROOT / "scripts")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pipeline import (  # noqa: E402
    DesignFailed,
    IntakeInvalid,
    ModelBuildFailed,
    PhaseTimeout,
    SolverGone,
)
from struds_driver import (  # noqa: E402
    StrudsDriver,
    driver_from_intake,
    select_driver,
)


def _make_stub(tmp_path: Path) -> types.SimpleNamespace:
    bld = tmp_path / "RAJAT.bld"
    esr = tmp_path / "RAJAT.ESR"
    fds = tmp_path / "RAJATD.fds"
    bld.write_bytes(b"x" * 6000)
    esr.write_bytes(b"y" * 4000)
    fds.write_bytes(b"z" * 4000)
    seen = {}

    def phase2_repair(dump=False, sections=("B230x450", "C230x450")):
        seen["sections"] = sections
        return True

    def phase3_analyse():
        return True

    def phase4_design():
        return True

    def run_phase(idx, fn, modal_pump=True):
        # Model the real run_struds_pipeline contract: a status *string*
        # from {'OK', 'INCOMPLETE', 'STALL', 'ERROR'} — never the raw bool
        # the phase body returns.
        ok = fn()
        return ("OK" if ok else "INCOMPLETE"), None

    return types.SimpleNamespace(
        PROJ=str(tmp_path),
        BLD=str(bld), ESR=str(esr), FDS=str(fds),
        PHASE_TIMEOUTS={2: 120.0, 3: 600.0, 4: 900.0},
        PHASE_TIMEOUT_DEFAULT=120.0,
        phase2_repair=phase2_repair,
        phase3_analyse=phase3_analyse,
        phase4_design=phase4_design,
        run_phase=run_phase,
        _seen=seen,
    )


def test_delegate_harvest_budget_and_sections(tmp_path, monkeypatch):
    stub = _make_stub(tmp_path)
    captured: dict = {}

    def fake_run_phase(idx, fn, modal_pump=True):
        captured["idx"] = idx
        captured["budget"] = stub.PHASE_TIMEOUTS[idx]
        ok = fn()
        return ("OK" if ok else "INCOMPLETE"), None

    stub.run_phase = fake_run_phase
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)

    drv = StrudsDriver(Path("unused.exe"), sections=("B300x450", "C230x450"))
    staging = tmp_path / "staging"
    staging.mkdir()

    drv._delegate("build_model", None, staging, remaining=lambda: 45.0)

    # budget actually applied: min(owner 120, outer 45) == 45
    assert captured["budget"] == 45.0
    # harvest happened: BLD copied into staging/model.bld
    assert (staging / "model.bld").stat().st_size == 6000
    # sections reached the phase fn
    assert stub._seen["sections"] == ("B300x450", "C230x450")
    assert drv.sections == ("B300x450", "C230x450")


def test_delegate_fails_on_missing_artifact(tmp_path, monkeypatch):
    stub = _make_stub(tmp_path)
    # remove the artifact the hook expects
    Path(stub.BLD).unlink()
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)

    drv = StrudsDriver(Path("unused.exe"))
    staging = tmp_path / "staging"
    staging.mkdir()

    with pytest.raises(ModelBuildFailed):
        drv._delegate("build_model", None, staging, remaining=lambda: 120.0)


def test_delegate_no_budget_raises_phase_timeout(tmp_path, monkeypatch):
    stub = _make_stub(tmp_path)
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)

    drv = StrudsDriver(Path("unused.exe"))
    staging = tmp_path / "staging"
    staging.mkdir()

    with pytest.raises(PhaseTimeout):
        drv._delegate("build_model", None, staging, remaining=lambda: 0.0)


def test_delegate_stall_maps_to_phase_timeout(tmp_path, monkeypatch):
    stub = _make_stub(tmp_path)
    stub.run_phase = lambda idx, fn, modal_pump=True: ("STALL", "solver hung")
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)

    drv = StrudsDriver(Path("unused.exe"))
    staging = tmp_path / "staging"
    staging.mkdir()

    with pytest.raises(PhaseTimeout):
        drv._delegate("build_model", None, staging, remaining=lambda: 120.0)


def test_delegate_postprocess_harvests_fds(tmp_path, monkeypatch):
    stub = _make_stub(tmp_path)
    monkeypatch.setitem(sys.modules, "run_struds_pipeline", stub)

    drv = StrudsDriver(Path("unused.exe"))
    staging = tmp_path / "staging"
    staging.mkdir()

    drv._delegate("postprocess", None, staging, remaining=lambda: 900.0)

    assert (staging / "design.fds").stat().st_size == 4000


# --------------------------------------------------------------------------- #
# Patch 004 F5: pipeline_phases.postprocess accepts EITHER contract           #
# --------------------------------------------------------------------------- #
def _postprocess_staging(tmp_path: Path) -> Path:
    staging = tmp_path / "staging"
    staging.mkdir()
    return staging


def test_postprocess_accepts_design_fds_source(tmp_path):
    """The STRUDS delegation leaves design.fds (not check_report.json)."""
    import pipeline_phases as ph

    staging = _postprocess_staging(tmp_path)

    class _D:
        def postprocess(self, session, staging, remaining):
            (staging / "design.fds").write_bytes(b"FDS" * 100)

    out = ph.postprocess(tmp_path, None, _D(), None, staging, lambda: 30.0)
    assert set(out) == {"design.fds"}


def test_postprocess_failing_report_is_typed(tmp_path):
    import pipeline_phases as ph

    staging = _postprocess_staging(tmp_path)

    class _D:
        def postprocess(self, session, staging, remaining):
            (staging / "check_report.json").write_text(
                json.dumps({"status": "fail", "failures": ["one-way shear"]}))

    with pytest.raises(DesignFailed):
        ph.postprocess(tmp_path, None, _D(), None, staging, lambda: 30.0)


def test_postprocess_passing_report_is_committed(tmp_path):
    import pipeline_phases as ph

    staging = _postprocess_staging(tmp_path)

    class _D:
        def postprocess(self, session, staging, remaining):
            (staging / "check_report.json").write_text(
                json.dumps({"status": "pass", "failures": []}))

    out = ph.postprocess(tmp_path, None, _D(), None, staging, lambda: 30.0)
    assert set(out) == {"check_report.json"}


def test_postprocess_no_artifact_is_typed(tmp_path):
    import pipeline_phases as ph

    staging = _postprocess_staging(tmp_path)

    class _D:
        def postprocess(self, session, staging, remaining):
            pass

    with pytest.raises(DesignFailed):
        ph.postprocess(tmp_path, None, _D(), None, staging, lambda: 30.0)


# --------------------------------------------------------------------------- #
# Patch 004 F6: StrudsDriver.draw drafts OFFLINE — no solver seat            #
# --------------------------------------------------------------------------- #
def test_driver_draw_drafts_offline_without_solver(tmp_path):
    """draw() must emit DXF into staging straight from the harvested artifacts,
    with no launched process and no session — the DRAWINGS post-condition then
    passes without the desktop."""
    pytest.importorskip("ezdxf")
    import building

    staging = _postprocess_staging(tmp_path)
    (staging / "design_brief.json").write_text(
        json.dumps(building.default_brief()), encoding="utf-8")

    drv = StrudsDriver(Path("strudwin.exe"))   # constructed, never launched
    drv.draw(None, staging, lambda: 300.0)

    ga = staging / "ga_frame_plan.dxf"
    fp = staging / "foundation_plan.dxf"
    assert ga.is_file() and ga.stat().st_size > 0
    assert fp.is_file() and fp.stat().st_size > 0
    assert drv.proc is None                     # no solver was ever spawned

    # The drawings phase's own contract must now be satisfied.
    import pipeline_phases as ph
    out = ph.drawings(tmp_path, None, drv, None, staging, lambda: 300.0)
    assert any(name.endswith(".dxf") for name in out)


# --------------------------------------------------------------------------- #
# Patch 007 A1: the delegated lane gets a production entry point + lane seam  #
# --------------------------------------------------------------------------- #
def _ok_solver(monkeypatch, tmp_path):
    import struds_preflight as pf
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\x00" * 62)
    monkeypatch.setattr(pf, "resolve_exe", lambda override=None: (exe, [str(exe)]))
    monkeypatch.setattr(pf, "check_binary",
                        lambda path, **kw: pf.Result(pf.Code.OK, "PF-03", "pinned"))
    return exe


def test_driver_from_intake_sections(tmp_path, monkeypatch):
    _ok_solver(monkeypatch, tmp_path)
    (tmp_path / "intake.json").write_text(json.dumps(
        {"member_schedule": {"beam_section": "B300x450",
                             "column_section": "C230x450"}}), encoding="utf-8")
    drv = driver_from_intake(tmp_path, Path("unused.exe"))
    assert drv.sections == ("B300x450", "C230x450")
    assert drv.intake["member_schedule"]["beam_section"] == "B300x450"


def test_driver_from_intake_refuses_defaults(tmp_path, monkeypatch):
    _ok_solver(monkeypatch, tmp_path)
    (tmp_path / "intake.json").write_text(json.dumps({"project": "x"}),
                                          encoding="utf-8")
    with pytest.raises(IntakeInvalid):
        driver_from_intake(tmp_path, Path("unused.exe"))


def test_driver_from_intake_missing_solver_is_solver_gone(tmp_path, monkeypatch):
    import struds_preflight as pf
    monkeypatch.setattr(pf, "resolve_exe", lambda override=None: (None, ["a", "b"]))
    with pytest.raises(SolverGone):
        driver_from_intake(tmp_path, Path("unused.exe"))


def test_driver_from_intake_unpinned_is_solver_gone(tmp_path, monkeypatch):
    import struds_preflight as pf
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\x00" * 62)
    monkeypatch.setattr(pf, "resolve_exe", lambda override=None: (exe, [str(exe)]))
    monkeypatch.setattr(
        pf, "check_binary",
        lambda path, **kw: pf.Result(pf.Code.SOLVER_UNPINNED, "PF-03", "no pin"))
    (tmp_path / "intake.json").write_text(json.dumps(
        {"member_schedule": {"beam_section": "B300x450",
                             "column_section": "C230x450"}}), encoding="utf-8")
    with pytest.raises(SolverGone):
        driver_from_intake(tmp_path, Path("unused.exe"))


def test_select_driver_fake_lane_returns_fake(tmp_path, monkeypatch):
    monkeypatch.setattr("struds_driver.LANE", "fake")
    drv = select_driver(tmp_path, Path("unused.exe"))
    assert type(drv).__name__ == "FakeDriver"


def test_select_driver_shadow_returns_fake_and_logs(tmp_path, monkeypatch):
    _ok_solver(monkeypatch, tmp_path)
    monkeypatch.setattr("struds_driver.LANE", "shadow")
    (tmp_path / "intake.json").write_text(json.dumps(
        {"member_schedule": {"beam_section": "B300x450",
                             "column_section": "C230x450"}}), encoding="utf-8")
    lines: list[str] = []
    drv = select_driver(tmp_path, Path("unused.exe"), log=lines.append)
    assert type(drv).__name__ == "FakeDriver"
    assert any("LANE=shadow" in ln for ln in lines)


def test_select_driver_delegated_returns_real(tmp_path, monkeypatch):
    _ok_solver(monkeypatch, tmp_path)
    monkeypatch.setattr("struds_driver.LANE", "delegated")
    (tmp_path / "intake.json").write_text(json.dumps(
        {"member_schedule": {"beam_section": "B300x450",
                             "column_section": "C230x450"}}), encoding="utf-8")
    drv = select_driver(tmp_path, Path("unused.exe"))
    assert type(drv).__name__ == "StrudsDriver"
    assert drv.sections == ("B300x450", "C230x450")


# --------------------------------------------------------------------------- #
# Patch 007 A2.2: ezdxf absence is a TYPED hold, never silence / skip-green   #
# --------------------------------------------------------------------------- #
def test_draw_without_ezdxf_is_typed_hold(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "ezdxf", None)
    import building
    drv = StrudsDriver(Path("unused.exe"), intake={"kind": "ecc_footing"})
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "design_brief.json").write_text(
        json.dumps(building.default_brief()), encoding="utf-8")
    drv.draw(session=None, staging=staging, remaining=lambda: 60.0)
    hold = staging / "draft_hold.json"
    assert hold.is_file(), "ezdxf absent: no DXF and no hold record = silent skip"
    payload = json.loads(hold.read_text())
    assert payload.get("reason"), "hold record must say WHY"
    assert payload.get("hold") is True


def test_drawings_phase_accepts_hold_when_drafting_optional(tmp_path):
    import pipeline_phases as ph
    (tmp_path / "intake.json").write_text(
        json.dumps({"drafting": {"required": False}}), encoding="utf-8")
    staging = _postprocess_staging(tmp_path)

    class _D:
        def draw(self, session, staging, remaining):
            (staging / "draft_hold.json").write_text(
                json.dumps({"hold": True, "reason": "ezdxf unavailable"}))

    out = ph.drawings(tmp_path, None, _D(), None, staging, lambda: 30.0)
    assert set(out) == {"draft_hold.json"}


def test_drawings_phase_rejects_hold_when_drafting_required(tmp_path):
    import pipeline_phases as ph
    (tmp_path / "intake.json").write_text(
        json.dumps({"drafting": {"required": True}}), encoding="utf-8")
    staging = _postprocess_staging(tmp_path)

    class _D:
        def draw(self, session, staging, remaining):
            (staging / "draft_hold.json").write_text(
                json.dumps({"hold": True, "reason": "ezdxf unavailable"}))

    with pytest.raises(DesignFailed):
        ph.drawings(tmp_path, None, _D(), None, staging, lambda: 30.0)


def test_drawings_phase_rejects_hold_by_default(tmp_path):
    """No intake drafting flag -> default is fail-closed, even with a hold."""
    import pipeline_phases as ph
    (tmp_path / "intake.json").write_text(json.dumps({"project": "x"}),
                                          encoding="utf-8")
    staging = _postprocess_staging(tmp_path)

    class _D:
        def draw(self, session, staging, remaining):
            (staging / "draft_hold.json").write_text(
                json.dumps({"hold": True, "reason": "ezdxf unavailable"}))

    with pytest.raises(DesignFailed):
        ph.drawings(tmp_path, None, _D(), None, staging, lambda: 30.0)
