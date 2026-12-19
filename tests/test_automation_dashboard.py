"""Automation dashboard (Ec chat.txt §J): read-only snapshot + Flask routes.

The dashboard is a *view* over the artefacts the pipeline already writes. These
tests pin the classification rules, the phase→stage mapping, the never-raises
contract and the two Flask endpoints.
"""
import io
import json
import zipfile

import automation_state
from automation_state import classify_action, phase_stage


# ── classification ────────────────────────────────────────────────────────────

def test_classify_failure_precedence():
    # ``access denied`` must win over the generic ``error`` token.
    assert classify_action("error", {"detail": "PostMessage Access is denied"}) == "RECOVERY REQUIRED"
    assert classify_action("assert") == "RECOVERY REQUIRED"
    assert classify_action("stall detected") == "RECOVERY REQUIRED"
    assert classify_action("abort") == "FAILED"
    assert classify_action("fail", {"reason": "rcc_window_not_found"}) == "FAILED"
    assert classify_action("timeout") == "BLOCKED"


def test_classify_success_and_running():
    assert classify_action("complete") == "COMPLETED"
    assert classify_action("export book") == "COMPLETED"
    assert classify_action("start", {"fds_bytes": 26364}) == "RUNNING"
    assert classify_action("posted click") == "RUNNING"
    assert classify_action("") == "WAITING"


# ── phase → §B3 stage ─────────────────────────────────────────────────────────

def test_phase_stage_maps_pipeline_labels():
    assert phase_stage("PHASE_1__LAUNCH_+_OPEN") == "APPLICATION_LAUNCH"
    assert phase_stage("PHASE_4__RCC_DESIGN") == "RCC_DESIGN_RUNNING"
    assert phase_stage("PHASE_4_RCC_DESIGN") == "RCC_DESIGN_RUNNING"
    assert phase_stage("HOLD_ACTIVE") == "PREFLIGHT"


def test_phase_stage_passthrough_and_unknown():
    assert phase_stage("SAVE") == "SAVE"
    assert phase_stage("totally-unknown") is None


# ── snapshot ──────────────────────────────────────────────────────────────────

def test_snapshot_empty_root_never_raises(tmp_path):
    snap = automation_state.snapshot(tmp_path)
    assert snap["available"] is True
    assert snap["status"] == "WAITING"
    assert snap["events"] == []
    assert snap["deliverables"] == []
    assert set(automation_state.STATUSES) == set(snap["statuses"])


def test_snapshot_reads_runlog(tmp_path):
    d = tmp_path / "output"
    d.mkdir()
    rows = [
        {"ts": 1.0, "iso": "2026-12-19T14:00:00", "phase": "PHASE_1__LAUNCH_+_OPEN", "action": "start"},
        {"ts": 2.0, "iso": "2026-12-19T14:00:05", "phase": "PHASE_4_RCC_DESIGN", "action": "start"},
        {"ts": 3.0, "iso": "2026-12-19T14:00:06", "phase": "PHASE_4_RCC_DESIGN",
         "action": "fail", "reason": "rcc_window_not_found"},
    ]
    (d / "pipeline_run.jsonl").write_text(
        "\n".join(json.dumps(r) for r in rows), encoding="utf-8")

    snap = automation_state.snapshot(tmp_path)
    assert snap["status"] == "FAILED"
    assert snap["stage"] == "RCC_DESIGN_RUNNING"
    assert snap["stage_index"] == automation_state.STAGES.index("RCC_DESIGN_RUNNING")
    assert len(snap["events"]) == 3
    assert len(snap["failures"]) == 1
    assert snap["elapsed_s"] == 2.0


def test_snapshot_tolerates_corrupt_jsonl(tmp_path):
    d = tmp_path / "output"
    d.mkdir()
    (d / "pipeline_run.jsonl").write_text("not json\n{broken\n", encoding="utf-8")
    snap = automation_state.snapshot(tmp_path)
    assert snap["status"] == "WAITING"


# ── diagnostics zip ───────────────────────────────────────────────────────────

def test_diagnostics_zip_contains_artefacts(tmp_path):
    d = tmp_path / "output"
    d.mkdir()
    (d / "pipeline_run.jsonl").write_text('{"ts":1,"action":"start"}\n', encoding="utf-8")
    (tmp_path / "struds_pipeline_log.txt").write_text("hello\n", encoding="utf-8")

    payload = automation_state.diagnostics_zip(tmp_path)
    with zipfile.ZipFile(io.BytesIO(payload)) as zf:
        names = set(zf.namelist())
    assert "output/pipeline_run.jsonl" in names
    assert "struds_pipeline_log.txt" in names


# ── Flask routes ──────────────────────────────────────────────────────────────

def test_automation_page_served(client):
    resp = client.get("/automation")
    assert resp.status_code == 200
    assert b"Execution status" in resp.data


def test_api_automation_state(client):
    resp = client.get("/api/automation/state")
    assert resp.status_code == 200
    data = resp.get_json()
    for key in ("status", "phase", "stages", "events", "deliverables", "statuses"):
        assert key in data
    assert data["status"] in automation_state.STATUSES


def test_api_automation_diagnostics_is_zip(client):
    resp = client.get("/api/automation/diagnostics")
    assert resp.status_code == 200
    assert resp.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(resp.data)) as zf:
        assert zf.namelist()  # a valid, non-empty zip
