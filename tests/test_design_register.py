"""Isolated register tests. No desktop, live project or real binder generation."""
import base64
import json
import os

import pytest

import app_server

w = app_server.workflow
RUN = "20261221T123456Z"
KEY = dict(project="design-projects/rajat-villa/input", rev="R2")


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("STRUDS_RUNS_ROOT", str(tmp_path))
    run = tmp_path / RUN
    (run / "receipts").mkdir(parents=True)
    (run / "AGENT.json").write_text(json.dumps(dict(agent="Test", opened="2026-12-21T12:34:56+00:00",
                                                     runbook_version="1")))
    for stage in w.checks.STAGES:
        name = "index.html" if stage == "aggregate" else f"{stage}.out"
        (run / name).write_text("test fixture")
        (run / "receipts" / f"{stage}.json").write_text(json.dumps(
            dict(stage=stage, confirmed=True, evidence=[name])))
    monkeypatch.setenv("STRUDS_WORKFLOW_DB", str(tmp_path / "jobs.db"))
    monkeypatch.setattr(app_server, "OUT", tmp_path)
    monkeypatch.setattr(app_server, "_hold", lambda: "")
    monkeypatch.setattr(app_server, "_workflow_basis", lambda: "basis")


def create(mode="fresh", baseline="R1"):
    return w.register(dict(**KEY, action="create", mode=mode, designer="Lead", baseline=baseline))


def advance(job, **changes):
    data = dict(**KEY, action="pass", version=len(job["history"]), actor="Checker",
                note="Checked against controlled record", confirmed=True, step=job["next"],
                marks="B1", solver="STAAD", case="LC1", sheet="S1",
                instructions="BEAM B1", file="source.txt", content=base64.b64encode(b"test").decode())
    data.update(run_id=RUN, scope={k: "B1" for k in w.COMPONENTS},
                drawing_review="Reviewed drawing register S1", eccentric_marks="NONE",
                findings="F-1", open_items=0, retests={"F-1": "Retest 1"})
    data.update(changes)
    return w.register(data, "basis")


def until(job, step):
    while job["next"] != step:
        job = advance(job)
    return job


@pytest.mark.parametrize(("mode", "after_b"), [
    ("fresh", "E"), ("revision", "D"), ("review_revision", "C"),
])
def test_sequence(mode, after_b):
    job = create(mode)
    with pytest.raises(ValueError):
        advance(job, step="X")
    with pytest.raises(ValueError):
        advance(job, action="exclude")
    with pytest.raises(ValueError):
        advance(job, content="")
    second = advance(job)
    with pytest.raises(ValueError):
        advance(job)
    third = advance(second)
    assert third["next"] == after_b
    if after_b == "C":
        with pytest.raises(ValueError):
            advance(third, actor="lead")
    assert w.register(dict(**KEY, action="download", index=0))["content"] == "dGVzdA=="


def test_prior_issue_and_project_identity():
    for prior in ("", "r2"):
        with pytest.raises(ValueError):
            create("revision", prior)
    create()
    with pytest.raises(ValueError):
        create("revision")


def test_apps_share_revision_and_evidence():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from struds.web.app import app

    flask = app_server.app.test_client()
    console = TestClient(app)
    created = flask.post("/api/workflow", json={
        **KEY, "action": "create", "designer": "Lead", "mode": "fresh",
    }).json
    opened = console.post("/api/workflow", json={**KEY, "action": "open"}).json()
    assert opened == created
    advanced = console.post("/api/workflow", json={
        **KEY, "action": "pass", "step": "A", "version": 0, "actor": "Lead",
        "note": "Accepted brief", "confirmed": True, "file": "brief.txt", "content": "dGVzdA==",
    }).json()
    assert advanced["next"] == "B"
    assert flask.post("/api/workflow", json={**KEY, "action": "open"}).json == advanced


def test_component_review_and_reopen():
    job = until(create("review_revision"), "J")
    with pytest.raises(ValueError, match="marks"):
        advance(job, marks="")
    with pytest.raises(ValueError, match="conflicts"):
        advance(job, action="exclude")
    job = advance(job, action="reopen", step="I")
    with pytest.raises(ValueError, match="At least one"):
        advance(job, scope={k: "N/A" for k in w.COMPONENTS})
    job = advance(job, scope={k: "N/A" if k != "T" else "B1" for k in w.COMPONENTS})
    for _ in w.COMPONENTS[:-1]:
        job = advance(job, action="exclude")
    job = until(job, "X")
    with pytest.raises(ValueError, match="independent"):
        advance(job, actor="LEAD")
    job = advance(job)
    assert w.require_binder(**KEY, instructions="BEAM B1")
    with pytest.raises(ValueError):
        w.require_binder(**KEY, instructions="BEAM B2")
    with pytest.raises(ValueError):
        w.require_binder(**KEY, basis="changed")
    with pytest.raises(ValueError):
        advance(job)
    old = len(job["history"])
    reopened = advance(job, action="reopen", step="G")
    assert reopened["next"] == "G" and len(reopened["history"]) == old + 1
    with pytest.raises(ValueError):
        w.require_binder(**KEY, basis="basis")


def test_flask_binders_and_signed_lock(monkeypatch, tmp_path):
    client = app_server.app.test_client()
    assert client.get("/workflow").status_code == 200
    assert len(client.get("/api/workflow").json["guide"]) == 26
    assert client.post("/generate/both", json=KEY).status_code == 409
    job = until(create(), "Y")
    monkeypatch.setattr(app_server, "_run", lambda _: {"ok": True, "log": ""})
    assert client.post("/generate/both", json=KEY).status_code == 500

    def build(script):
        code = "A_CALCULATIONS" if "_A." in script else "B_SCHEDULES_DRAWINGS"
        (tmp_path / f"BINDER_{code}_test.pdf").write_bytes(b"%PDF-1.7\n")
        return {"ok": True, "log": ""}

    monkeypatch.setattr(app_server, "_run", build)
    result = client.post("/generate/both", json=KEY)
    assert result.json["status"] == "draft"
    job = client.post("/api/workflow", json=dict(**KEY, action="open")).json
    assert set(job["binders"]) == {"A", "B"}
    saved = client.post("/api/workflow", json=dict(**KEY, action="binder", code="A")).json
    assert base64.b64decode(saved["content"]).startswith(b"%PDF-")
    locked = advance(advance(job))
    assert locked["next"] is None
    with pytest.raises(ValueError):
        advance(locked, action="reopen", step="A")
    assert client.post("/generate/both", json=KEY).status_code == 409



def test_finding_retest_and_component_coverage():
    job = until(create("review_revision"), "C")
    with pytest.raises(ValueError):
        advance(job, findings="F1,F1")
    job = until(advance(job, findings="F1,F2"), "I")
    with pytest.raises(ValueError):
        advance(job, scope={"J": "B1"})
    job = advance(job)
    with pytest.raises(ValueError, match="every mark"):
        advance(job, marks="B2")
    job = until(job, "W")
    with pytest.raises(ValueError, match="zero"):
        advance(job, open_items=1)
    with pytest.raises(ValueError, match="every finding"):
        advance(job, retests={"F1": "Retested"})
    assert advance(job, retests={"F1": "C1 / T1", "F2": "C2 / T2"})["next"] == "X"


@pytest.mark.parametrize("flags", [
    {"dry_run": True}, {"confirmed": False}, {"evidence": []},
    {"evidence": ["../other.txt"]}, {"status": "delegated to the phase machine"},
])
def test_incomplete_run_cannot_advance(tmp_path, flags):
    job = until(create(), "H")
    path = tmp_path / RUN / "receipts" / "run.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), **flags}))
    with pytest.raises(ValueError):
        advance(job)


def test_stale_or_replaced_files_and_shared_run(tmp_path):
    job = until(create(), "H")
    output = tmp_path / RUN / "run.out"
    stamp = output.stat().st_mtime_ns
    os.utime(output, ns=(stamp, stamp + 10000000000))
    with pytest.raises(ValueError, match="Stale"):
        advance(job)
    os.utime(output, ns=(stamp, stamp))
    job = until(advance(job), "U")
    output.write_text("different bytes")
    os.utime(output, ns=(stamp, stamp))
    with pytest.raises(ValueError, match="changed"):
        advance(job)
    job2 = w.register(dict(action="create", project="P2", rev="R2", designer="E", mode="fresh"))
    while job2["next"] != "G":
        job2 = advance(job2, project="P2")
    with pytest.raises(ValueError, match="different project"):
        advance(job2, project="P2")


@pytest.mark.parametrize("mode", ["fresh", "revision", "review_revision"])
def test_all_paths_require_current_evidence_and_freeze_issue(mode, tmp_path):
    job = create(mode)
    paused = advance(job, action="block", note="Survey input missing")
    assert paused["next"] == "A" and paused["blocked"] == "Survey input missing"
    job = until(advance(paused), "Y")
    assert "blocked" not in job
    paths = {}
    for code in "AB":
        paths[code] = tmp_path / (code + ".pdf")
        paths[code].write_bytes(b"%PDF-1.7\n" + code.encode())
    w.record_binders(**KEY, version=len(job["history"]), paths=paths, engine="flask")
    job = w.register(dict(**KEY, action="open"))
    signed = advance(advance(job))
    assert signed["next"] is None and not signed["binder_ready"]
    assert list(signed["done"]) == w.required(mode)
    with pytest.raises(ValueError, match="locked"):
        advance(signed, action="reopen", step="U")


def test_controlled_guide_matches_both_interfaces():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    guide = (root / "docs/DESIGN-WORKFLOW.md").read_text(encoding="utf8")
    for code, (name, detail) in w.GUIDE.items():
        assert f"### {code}. {name}\n\n{detail}" in guide
    for filename in ["README.md", "AGENTS.md", "STRUDS-RUNBOOK.md"]:
        assert "docs/DESIGN-WORKFLOW.md" in (root / filename).read_text(encoding="utf-8")
    assert w.COMPONENTS == "JKLMNOPQRST"
    assert len(w.GUIDE) == 26
