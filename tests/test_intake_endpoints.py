"""Landing-zone endpoint checks for statements, Excel sheets and STAAD export."""
from app_server import app


def test_statement_correction_endpoint_repairs_fixable_errors():
    client = app.test_client()
    response = client.post("/statements/correct", json={
        "text": "COLUMN C1 size=450x300 from=+0 to=+3.2\nFOOTING F1 size=1400x1300x775 under=C1 sbc=250",
    })
    assert response.status_code == 200, response.json
    data = response.json
    assert data["status"] == "FIXED"
    assert "size=300x450" in data["corrected"]
    assert not any(item["severity"] == "ERROR" for item in data["diagnostics"])

    held = client.post("/statements/correct", json={"text": "BANANA C1"})
    assert held.status_code == 200
    assert held.json["status"] == "HOLD"
    assert held.json["ok"] is False


def test_rect_slab_sheet_exports_staad_text():
    client = app.test_client()
    response = client.post("/staad/slab-sheet", json={
        "nodes": "node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n",
        "slabs": "id,n1,n2,n3,n4,thick,finish,live,fck\nS1,1,2,3,4,125,1.5,2.0,25\n",
    })
    assert response.status_code == 200, response.json
    data = response.json
    assert data["filename"] == "struds-rect-slabs.std"
    assert "JOINT COORDINATES" in data["text"]
    assert "ELEMENT INCIDENCES" in data["text"]
    assert "1 TH 0.125" in data["text"]
    assert "LOAD COMB 101" in data["text"]
    assert data["warnings"] == []


def test_rect_slab_sheet_rejects_mixed_fck():
    client = app.test_client()
    response = client.post("/staad/slab-sheet", json={
        "nodes": "node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n",
        "slabs": "id,n1,n2,n3,n4,thick,finish,live,fck\nS1,1,2,3,4,125,1.5,2.0,25\nS2,1,2,3,4,150,1.5,2.0,30\n",
    })
    assert response.status_code == 400
    assert "same fck" in response.json["error"]


def test_landing_page_exposes_intake_zones():
    page = app.test_client().get("/").data.decode("utf-8")
    for marker in ("zone-a-text", "zone-b-nodes", "zone-c-file", "/statements/correct", "/staad/slab-sheet"):
        assert marker in page
