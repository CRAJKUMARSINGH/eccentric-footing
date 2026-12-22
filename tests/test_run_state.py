"""Attestation and staleness enforcement."""
import json

import pytest

import tools.run_state as state


@pytest.fixture()
def run(tmp_path, monkeypatch):
    monkeypatch.setattr(state, "ROOT", tmp_path)
    path = state.open_run("test-agent")
    return path


def test_open_writes_the_attestation(run):
    data = json.loads((run / "AGENT.json").read_text())
    assert data["agent"] == "test-agent"
    assert data["runbook_version"] == state.runbook_version()


def test_require_open_rejects_a_bare_id(run):
    with pytest.raises(SystemExit):
        state.require_open("nope")
    with pytest.raises(SystemExit):
        state.require_open(None)


def test_status_flags_open_and_stale(run):
    assert state.status(run.name) == 1
    artefact = run / "list" / "due.json"
    artefact.parent.mkdir(parents=True, exist_ok=True)
    artefact.write_text("{}")
    state.advance(run.name, "list", evidence=["list/due.json"])
    artefact.write_text("{}")          # regenerated after the receipt
    assert state.status(run.name) == 1


def test_version_drift_blocks(run, monkeypatch):
    monkeypatch.setattr(state, "runbook_version", lambda: "99")
    with pytest.raises(SystemExit):
        state.require_open(run.name)


def test_receipt_gate_rejects_empty_and_draft_runs(run):
    for stage in state.STAGES:
        name = "index.html" if stage == "aggregate" else f"{stage}.out"
        (run / name).write_text("fixture")
        state.advance(run.name, stage, evidence=[name])
    assert state.status(run.name) == 0
    for details in ({"confirmed": False}, {"draft_only": True}, {"phase": "dry-run"}):
        state.advance(run.name, "run", evidence=["run.out"], payload=details)
        assert state.status(run.name) == 1
    state.advance(run.name, "run", evidence=[])
    assert state.status(run.name) == 1


def test_engineering_failure_may_be_logged_but_not_issued(run):
    from struds.web.workflow_checks import snapshot
    for stage in state.STAGES:
        name = "index.html" if stage == "aggregate" else f"{stage}.out"
        (run / name).write_text("fixture")
        state.advance(run.name, stage, evidence=[name],
                      payload={"design_ok": stage != "design"})
    assert state.status(run.name) == 0
    with pytest.raises(ValueError, match="Unverified design"):
        snapshot(run.name, 6, root=run.parent)
