"""End-to-end draft register tests in a disposable project directory."""
import pytest

import app_server


def test_draft_components_persist_and_export(monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "OUT", tmp_path / "FOOTING DESIGN")
    client = app_server.app.test_client()
    pad = {"kind": "eccentric_footing", "mark": "F1", "inputs": {
        "P_kN": 900, "My_kNm": 600, "iterate": False, "position": "edge_x",
        "net_sbc_kpa": 250.0,
    }}
    response = client.post("/project/components", json=pad)
    assert response.status_code == 201, response.json
    first = response.json["component"]
    assert first["strap_required"] and first["feasible"] is False
    assert client.post("/project/components", json=pad).status_code == 409

    response = client.post("/project/components", json={
        "kind": "shear_wall", "mark": "SW1", "inputs": {},
    })
    assert response.status_code == 201, response.json
    assert len(client.get("/project/components").json["components"]) == 2
    binder = client.post(f"/project/components/{first['id']}/binder", json={"binders": ["A", "B"]})
    assert binder.status_code == 200, binder.json
    fitz = pytest.importorskip("pymupdf")
    for item in binder.json["files"].values():
        downloaded = client.get("/download/" + item["file"])
        with fitz.open(stream=downloaded.data, filetype="pdf") as document:
            assert document[0].rect.width == pytest.approx(841.89, abs=.02)
            assert document[0].rect.height == pytest.approx(595.28, abs=.02)
            content = "".join(page.get_text() for page in document)
            assert "F1" in content and "SW1" in content and "Review required" in content
    assert client.delete(f"/project/components/{first['id']}").status_code == 204
    assert len(client.get("/project/components").json["components"]) == 1
