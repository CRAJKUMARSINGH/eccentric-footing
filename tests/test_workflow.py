from pathlib import Path

import pytest

import app_server
import run_struds_pipeline as desktop


def test_empty_staad_export_is_rejected(tmp_path):
    model = tmp_path / "model.std"
    model.write_text("JOINT COORDINATES\nMEMBER INCIDENCES\nSUPPORTS\nFINISH\n")
    assert not desktop.staad_export_has_geometry(model)
    model.write_text(
        "JOINT COORDINATES\n1 0 0 0; 2 0 1 0\n"
        "MEMBER INCIDENCES\n1 1 2\nSUPPORTS\n1 FIXED\nFINISH\n"
    )
    assert desktop.staad_export_has_geometry(model)


def test_active_hold_stops_desktop_phases_before_live_execution(monkeypatch):
    # While the hold is active, Design All / Footing New (phases 4-5) are blocked
    # before any live phase touches the desktop.
    monkeypatch.setattr(desktop, "ISSUE_HOLD", "surveyed plot-line offsets pending")

    def unexpected(*args):
        pytest.fail("Blocked phase reached the live desktop")

    monkeypatch.setitem(desktop.PHASES, 1, unexpected)
    with pytest.raises(SystemExit) as outcome:
        desktop.main(["--phase", "1-6", "--execute"])
    assert outcome.value.code == 2


def test_released_hold_does_not_block_desktop_phases():
    # Hold released (ISSUE_HOLD falsy): selecting phases 4-5 must clear the gate.
    assert not desktop.ISSUE_HOLD
    assert desktop.main(["--phase", "4-5"]) in (0, 1)


def test_desktop_stops_after_failed_phase(monkeypatch, tmp_path):
    monkeypatch.setattr(desktop, "BLD", str(tmp_path / "model.bld"))
    Path(desktop.BLD).write_bytes(b"0" * desktop.MIN_MODEL_SIZE)
    monkeypatch.setattr(desktop, "STRUDS", desktop.BLD)
    monkeypatch.setattr(desktop, "log", lambda message: None)
    monkeypatch.setitem(desktop.PHASES, 1, lambda: False)

    def unexpected():
        pytest.fail("A later phase ran after a failure")

    monkeypatch.setattr(desktop, "ensure_open", unexpected)
    if any(desktop.importlib.util.find_spec(name) is None for name in (
        "win32gui", "win32process", "pyautogui", "pywinauto"
    )):
        pytest.skip("Windows desktop dependencies are unavailable")
    assert desktop.main(["--phase", "1-3", "--execute"]) == 1


def test_report_console_releases_generation_and_serves_archived_binders(monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "OUT", tmp_path)
    monkeypatch.setattr(app_server, "FOOTING_HOLD", "")
    archive = tmp_path / "BINDER_A_CALCULATIONS_20261210_1218.pdf"
    archive.write_bytes(b"%PDF-1.7\n")
    client = app_server.app.test_client()

    assert client.get("/").status_code == 200
    assert client.post("/parse", json={"text": 42}).status_code == 400
    for route in ("binder_a", "binder_b", "both"):
        response = client.post(f"/generate/{route}", json={"title": "Test"})
        assert response.status_code == 200
        assert response.json["status"] == "released"
    assert client.get("/status").json["pdfs"] == {archive.name: archive.stat().st_size}
    assert client.get(f"/download/{archive.name}").data == archive.read_bytes()
    assert client.get("/pyproject.toml").status_code == 404
    assert list(tmp_path.iterdir()) == [archive]


def test_footing_report_separates_column_loads_from_footing_totals():
    from parse_footings import DEFAULT_REPORT, parse_report

    footings = parse_report(DEFAULT_REPORT)
    assert set(footings) == {f"FG{number}" for number in range(1, 11)}
    fg1 = footings["FG1"]
    assert (fg1["Pw"], fg1["P_factored"]) == ("462.82", "694.23")
    assert (fg1["P1_working_total"], fg1["Pu1_ultimate_total"]) == ("509.10", "763.65")
    assert (fg1["WMx"], fg1["WMy"]) == ("4.89", "3.88")


def test_revised_project_basis_and_reference_grid():
    client = app_server.app.test_client()
    result = client.get("/project")
    assert result.status_code == 200
    project = result.json
    assert (project["net_sbc_kpa"], project["founding_depth_mm"]) == (250, 750)
    assert project["plot_mm"] == [7620, 15000]
    assert project["grid_mm"] == [7620, 12180]
    assert project["plot_minus_grid_mm"] == [0, 2820]
    assert [node["footing"] for node in project["nodes"] if node["position"] == "Corner"] == [
        "FG1", "FG3", "FG8", "FG10",
    ]
    assert project["nodes"][1]["grid_sides"] == ["Front"]
    assert len(project["reference_pads_deeper_than_founding_level"]) == 8
    sample = client.get("/sample-instructions")
    assert sample.status_code == 200
    assert client.post("/parse", json={"text": sample.get_data(as_text=True)}).json["ok"]


def test_collection_download_is_limited_to_published_files(monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "COLLECTIONS", tmp_path)
    allowed = tmp_path / "STRUDS DXF Print Binder.pdf"
    allowed.write_bytes(b"%PDF-1.7\n")
    (tmp_path / "private.pdf").write_bytes(b"%PDF-1.7\n")
    client = app_server.app.test_client()
    assert client.get("/collections/STRUDS%20DXF%20Print%20Binder.pdf").data == allowed.read_bytes()
    assert client.get("/collections/private.pdf").status_code == 404


def test_drafting_handoff_records_model_coordinates_and_rejects_mixed_floors():
    from io import BytesIO

    pymupdf = pytest.importorskip("pymupdf")
    with pymupdf.open() as drawing:
        drawing.new_page(width=600, height=500)
        pdf = drawing.tobytes()
    statements = """
SCALE 0,500 400,500 4000
NODEORIGIN 100 200
NODE 1 101 3.2 201
NODE 2 104 3.2 201
NODE 3 104 3.2 204
NODE 4 101 3.2 204
RECTSLAB S1 1 2 3 4
"""
    client = app_server.app.test_client()

    def handoff(text):
        return client.post("/drafting", data={
            "drawing": (BytesIO(pdf), "plan.pdf"),
            "action": "handoff",
            "instructions": text,
        })

    response = handoff(statements)
    assert response.status_code == 200
    assert response.json["coordinate_order"] == ["X", "Z"]
    assert response.json["elevation_y"] == 3.2
    assert {tuple(p) for p in response.json["marked_geometry"]["S1"]["points_xz"]} == {
        (101, 201), (104, 201), (104, 204), (101, 204),
    }
    assert response.json["drafting_statements"] == statements
    other_floor = """
NODE 5 101 6.4 201
NODE 6 104 6.4 201
NODE 7 104 6.4 204
NODE 8 101 6.4 204
RECTSLAB S2 5 6 7 8
"""
    response = handoff(statements + other_floor)
    assert response.status_code == 422
    assert "one floor" in response.json["error"]


def test_project_workbook_repeats_ground_and_preserves_override():
    from io import BytesIO

    openpyxl = pytest.importorskip("openpyxl")

    def upload(ground_width, floors):
        workbook = openpyxl.Workbook()
        workbook.active.title = "Ground"
        override = workbook.create_sheet("Override")
        for sheet, width in ((workbook.active, ground_width), (override, 3500)):
            for row in (("Node", "X", "Y", "Z"), (1, 0, 0, 0), (2, width, 0, 0),
                        (3, width, 0, 3000), (4, 0, 0, 3000),
                        ("Slab", "Node1", "Node2", "Node3", "Node4"), ("S1", 3, 1, 4, 2)):
                sheet.append(row)
        upload = BytesIO()
        workbook.save(upload)
        upload.seek(0)
        return app_server.app.test_client().post("/new-project", data={
            "name": "Sandbox", "brief": "Residential frame", "sbc": "15", "sbc_unit": "tf/m2",
            "workbook_unit": "mm", "floors": floors, "workbook": (upload, "floors.xlsx"),
        })

    floors = "Ground,0,Ground\nFirst,3.2,REPEAT\nSecond,6.4,Override"
    before = upload(4000, floors)
    after = upload(4500, floors)
    assert before.status_code == after.status_code == 200
    assert after.json["soil"]["kn_per_m2"] == pytest.approx(147.09975)
    assert before.json["floors"]["First"]["nodes_xyz_m"]["2"] == [4, 3.2, 0]
    assert after.json["floors"]["First"]["nodes_xyz_m"]["2"] == [4.5, 3.2, 0]
    assert after.json["floors"]["First"]["rectangular_slabs"]["S1"] == ["1", "2", "3", "4"]
    assert after.json["floors"]["Second"] == before.json["floors"]["Second"]
    assert upload(4000, floors.replace("Override", "Missing")).status_code == 422
    assert upload(4000, floors.replace("6.4", "3.2")).status_code == 422
