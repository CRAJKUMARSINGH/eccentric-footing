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
