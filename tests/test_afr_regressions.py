"""AFR register as executable regressions.

Every OPEN/PARTIAL row in AUTOMATION_FAILURE_REGISTER.md's machine table is
parametrized into a pipeline run against a scenario-driven FakeDriver. A row
is only "fixed" when its scenario reproduces the historical failure and the
pipeline now aborts with the expected typed exit code.
"""
from __future__ import annotations

import json
import os
import re
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from fakes import fake_runners  # noqa: E402
from fakes.fake_solver import FakeDriver  # noqa: E402

import pipeline  # noqa: E402
import pipeline_state as ps  # noqa: E402

pytestmark = pytest.mark.offline

REGISTER = ROOT / "AUTOMATION_FAILURE_REGISTER.md"
ROW = re.compile(r"^\|\s*(AFR-\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|([^|]*)\|")
SCENARIOS = {"mfc_assert_floor2", "unknown_dialog", "benign_modal",
             "window_lost", "exe_missing", "bld_zero_byte",
             "access_denied", "hang", "convergence_loop"}


def rows():
    out = []
    for line in REGISTER.read_text(encoding="utf-8").splitlines():
        m = ROW.match(line.strip())
        if not m:
            continue
        afr_id, symptom, status, scenario, expected, test, p0 = [c.strip() for c in m.groups()]
        out.append({"id": afr_id, "symptom": symptom, "status": status,
                    "scenario": scenario, "expected": expected,
                    "test": test, "p0": p0})
    return out


def _state(run_dir: Path, input_hash: str = "sha256:test") -> ps.State:
    return ps.State(run_id="afr-test", input_hash=input_hash,
                    solver={"sha256": "x" * 64}, phase_index=0)


def _receipt_code(run_dir: Path) -> int | None:
    p = run_dir / "receipt.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())["code"]


@pytest.fixture
def intake_file(tmp_path):
    return tmp_path


def _write_intake(run_dir: Path) -> None:
    (run_dir / "intake.json").write_text(json.dumps({"project": "afr"}))


ALL_ROWS = rows()
OPEN_ROWS = [r for r in ALL_ROWS if r["status"].upper() in {"OPEN", "PARTIAL"}]


def test_register_has_machine_table():
    assert ALL_ROWS, "no AFR table rows parsed"
    for r in ALL_ROWS:
        assert r["id"].startswith("AFR-")


def test_no_row_claims_fixed_without_scenario():
    for r in ALL_ROWS:
        if r["status"].upper() == "FIXED":
            assert r["scenario"], f"{r['id']} FIXED without scenario"
            assert r["expected"], f"{r['id']} FIXED without expected code"


def test_every_scenario_in_register_exists():
    for r in ALL_ROWS:
        if r["scenario"]:
            assert r["scenario"] in SCENARIOS, f"{r['id']} unknown scenario {r['scenario']}"


@pytest.mark.parametrize("row", OPEN_ROWS, ids=[r["id"] for r in OPEN_ROWS])
def test_open_afr_row(row, tmp_path, intake_file):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _write_intake(run_dir)
    state = _state(run_dir)
    ps.save(run_dir, state)
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\0" * 16)

    driver = FakeDriver(scenario=row["scenario"])
    if row["expected"] == "0":
        saved = dict(pipeline.RUNNERS)
        pipeline.RUNNERS.update(fake_runners.SUCCESS)
        try:
            code = pipeline.run(run_dir, state, driver, exe)
        finally:
            pipeline.RUNNERS.clear()
            pipeline.RUNNERS.update(saved)
    else:
        code = pipeline.run(run_dir, state, driver, exe)

    assert code == int(row["expected"]), (
        f"{row['id']} expected {row['expected']} got {code}; "
        f"receipt={_receipt_code(run_dir)}")

    state = ps.load(run_dir)
    if row["expected"] == "0":
        assert state.terminal == "DONE"
    else:
        assert state.terminal == "FAILED"
        assert _receipt_code(run_dir) == int(row["expected"])


def test_success_path_end_to_end(tmp_path, intake_file):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _write_intake(run_dir)
    state = _state(run_dir)
    ps.save(run_dir, state)
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\0" * 16)

    saved = dict(pipeline.RUNNERS)
    pipeline.RUNNERS.update(fake_runners.SUCCESS)
    try:
        code = pipeline.run(run_dir, state, FakeDriver(), exe)
    finally:
        pipeline.RUNNERS.clear()
        pipeline.RUNNERS.update(saved)

    assert code == 0
    state = ps.load(run_dir)
    assert state.terminal == "DONE"
    assert state.phase_state == "done"
    for phase in ps.PHASES[1:]:
        assert f"artifacts/{phase}/" in " ".join(state.artifacts) or any(
            k.startswith(f"artifacts/{phase}/") for k in state.artifacts)


def test_new_run_id_unique():
    ids = {pipeline.new_run_id() for _ in range(50)}
    assert len(ids) == 50


# A superuser ignores file permission bits, so "chmod 0444 blocks the write"
# cannot be observed when the suite runs as root (containers).
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0,
                    reason="root bypasses file permissions")
def test_terminal_state_is_read_only(tmp_path, intake_file):
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    _write_intake(run_dir)
    state = _state(run_dir)
    ps.save(run_dir, state)
    exe = tmp_path / "strudwin.exe"
    exe.write_bytes(b"MZ" + b"\0" * 16)

    driver = FakeDriver(scenario="mfc_assert_floor2")
    code = pipeline.run(run_dir, state, driver, exe)
    assert code == 15
    state = ps.load(run_dir)
    assert state.terminal == "FAILED"
    # state file is chmod 0444 — writing must fail
    target = run_dir / "pipeline_state.json"
    with pytest.raises((OSError, PermissionError)):
        target.write_text("{}")
    # but load still works
    assert ps.load(run_dir).terminal == "FAILED"
