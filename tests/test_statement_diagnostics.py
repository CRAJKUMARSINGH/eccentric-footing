"""Regression checks for the landing page correction loop."""
from app_server import app


def test_instruction_checker_surfaces_reference_errors():
    client = app.test_client()
    invalid = client.post("/parse", json={"text": "COLM C1"}).json
    syntax = invalid["diagnostics"][0]
    assert (syntax["code"], syntax["line"]) == ("E_SYNTAX", 1)
    missing = client.post("/parse", json={
        "text": "# proposal\nFOOTING F1 size=1500x1200x800 grade=M25 steel=Fe415 under=C9 sbc=250 depth=+0.750",
    }).json
    assert not missing["ok"]
    reference = next(item for item in missing["diagnostics"] if item["code"] == "R101")
    assert reference["severity"] == "ERROR" and reference["line"] == 2
    assert reference["suggestion"]
    assert client.post("/parse", json=[{"text": "COLUMN C1"}]).status_code == 400


def test_ground_floor_template_exports_ten_levels():
    from io import BytesIO

    import pytest
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    book.active.title = "Ground"
    for row in (
        ("Node", "X", "Y", "Z"), (1, 0, 0, 0), (2, 4, 0, 0),
        (3, 4, 0, 3), (4, 0, 0, 3),
        ("Slab", "Node1", "Node2", "Node3", "Node4"), ("S1", 1, 2, 3, 4),
    ):
        book.active.append(row)
    file = BytesIO()
    book.save(file)
    file.seek(0)
    client = app.test_client()
    page = client.get("/").data
    assert b'id="project-intake"' in page and b'/new-project#workbook' in page
    floors = "\n".join(["Ground,0,Ground"] + [
        f"Floor {n + 1},{n * 3},REPEAT" for n in range(1, 10)
    ])
    response = client.post("/new-project", data={
        "name": "Ten-level test", "brief": "Repeated slab geometry", "sbc": "250",
        "sbc_unit": "kPa", "workbook_unit": "m", "floors": floors,
        "workbook": (file, "ground.xlsx"),
    })
    assert response.status_code == 200, response.json
    data = response.json
    assert len(data["floors"]) == 10
    assert data["floors"]["Floor 10"]["nodes_xyz_m"]["2"] == [4, 27, 0]
    assert "JOINT COORDINATES" in data["staad_geometry_std"]
    assert "ELEMENT INCIDENCES" in data["staad_geometry_std"]
