"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_design_register_api.py.

The console must enforce the same local revision register as Flask.
"""
from __future__ import annotations

from fastapi.testclient import TestClient

from struds.web.app import app


def test_console_register_and_build_hold(tmp_path, monkeypatch):
    monkeypatch.setenv("STRUDS_WORKFLOW_DB", str(tmp_path / "isolated.sqlite3"))
    client = TestClient(app)
    key = {"project": "P-101", "rev": "R2"}
    assert client.get("/workflow").status_code == 200
    assert len(client.get("/api/workflow").json()["guide"]) == 26
    response = client.post("/api/workflow", json={
        **key, "action": "create", "mode": "review_revision", "baseline": "R1", "designer": "A",
    })
    assert response.json()["next"] == "A"
    response = client.post("/api/build", json={
        **key, "text": "BEAM B1", "approver": "Checker", "title": "Test",
    })
    assert response.status_code == 409
    assert "/workflow" in response.json()["detail"]
