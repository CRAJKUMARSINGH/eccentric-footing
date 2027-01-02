"""Smoke + behaviour tests for the struds.components designers and their dispatch."""
import pytest

from struds.components import REGISTRY


def test_registry_exposes_named_designers():
    assert set(REGISTRY) == {
        "staircase", "lift_well", "shear_wall", "eccentric_footing",
        "combined_footing", "strap_footing",
        "lintel", "sunshade", "plinth_beam",
    }
    for name, (fn, desc) in REGISTRY.items():
        assert callable(fn), name
        assert desc


@pytest.mark.parametrize("name", ["staircase", "lift_well", "shear_wall"])
def test_default_designs_are_feasible(name):
    result = REGISTRY[name][0]()
    assert result["feasible"], f"{name} default design reported infeasible"
    assert result["checks"]


def test_interior_pad_footing_is_feasible_with_full_contact():
    result = REGISTRY["eccentric_footing"][0](
        P_kN=700, Mx_kNm=7.33, My_kNm=5.81,
        col_x_mm=230, col_y_mm=300, length_mm=2500, width_mm=2500, depth_mm=650,
        net_sbc_kpa=250.0)
    assert result["loads"]["mode"] == "full_contact"
    assert result["checks"]["contact_ok"]
    assert result["feasible"]


def test_corner_pad_with_cover_only_overhang_fails_bearing():
    # A cover-only overhang on both constrained sides makes the resultant leave
    # the kern -> partial contact -> the pad cannot carry the load as an isolated
    # footing (the reason boundary footings need a strap). Punching must also use
    # the reduced 3/2-sided perimeter.
    result = REGISTRY["eccentric_footing"][0](
        P_kN=700, Mx_kNm=7.33, My_kNm=5.81,
        col_x_mm=230, col_y_mm=300, length_mm=2200, width_mm=2200, depth_mm=600,
        position="corner", iterate=False, net_sbc_kpa=250.0,
        outer_overhang_mm=50.0)
    assert result["geometry"]["position"] == "corner"
    assert not result["feasible"]
    assert not result["checks"]["contact_ok"]
    assert result["checks"]["qmax_kpa"] > result["checks"]["sbc_gross_kpa"]


def test_cli_component_lists_names(capsys):
    from struds import cli
    with pytest.raises(SystemExit) as exit_info:
        cli.CMDS["component"]([])
    assert exit_info.value.code == 0
    listing = capsys.readouterr().out
    for name in REGISTRY:
        assert name in listing


def test_cli_component_runs_a_design(capsys):
    from struds import cli
    cli.CMDS["component"](["shear_wall", "thickness_mm=200"])
    assert '"feasible": true' in capsys.readouterr().out


def test_cli_component_rejects_unknown_name(capsys):
    from struds import cli
    with pytest.raises(SystemExit) as exit_info:
        cli.CMDS["component"](["no_such_component"])
    assert exit_info.value.code == 1


def test_component_routes_dispatch(monkeypatch, tmp_path):
    import app_server
    client = app_server.app.test_client()

    listing = client.get("/components")
    assert listing.status_code == 200
    assert "staircase" in listing.json

    ok = client.post("/component/shear_wall", json={"thickness_mm": 200})
    assert ok.status_code == 200 and ok.json["feasible"]

    assert client.post("/component/unknown", json={}).status_code == 404
    assert client.post("/component/shear_wall", json={"nope": 1}).status_code == 400
    assert client.post("/component/lift_well",
                       json={"wall_mm": 50}).status_code == 422


def test_staad_preflight_route_is_offline():
    import app_server
    response = app_server.app.test_client().get("/staad")
    assert response.status_code == 200
    report = response.json
    assert report["prog_id"] == "StaadPro.OpenSTAAD"
    assert "model_exists" in report and "joints" in report


def test_struds_preflight_route_reports_struds_state_not_staad(monkeypatch):
    import app_server
    import solver_status
    from tools import preflight

    machine = {
        "platform": "Windows",
        "struds_exe": r"C:\STRUDWIN\strudwin.exe",
        "live_ready": True,
        "missing_modules": [],
        "blocking_reasons": [],
        "warnings": [],
    }
    verdict = {
        "state": "READY",
        "ready": True,
        "reasons": [],
        "warnings": [],
        "staad": {"state": "UNAVAILABLE", "ready": False},
    }
    monkeypatch.setattr(preflight, "report", lambda: machine)
    monkeypatch.setattr(solver_status, "availability", lambda: verdict)
    monkeypatch.setattr(app_server, "staad", lambda: pytest.fail(
        "the STRUDS preflight must not call the STAAD endpoint"))

    response = app_server.app.test_client().post("/api/struds/preflight")
    assert response.status_code == 200
    assert response.json["status"] == "READY"
    assert response.json["solver"]["staad"]["state"] == "UNAVAILABLE"
    assert "STRUDS solver state: READY" in response.json["log"]
    assert "STAAD.Pro installation was not detected" not in response.json["log"]


def test_designer_page_and_landing_link():
    import app_server
    client = app_server.app.test_client()
    page = client.get("/design/")
    assert page.status_code == 200
    assert b"Component designer" in page.data
    assert b"/component/" in page.data
    assert b"/design/" in client.get("/").data


def test_lift_route_serves_generated_sketch(monkeypatch, tmp_path):
    import app_server
    monkeypatch.setattr(app_server, "OUT", tmp_path / "FOOTING DESIGN")
    client = app_server.app.test_client()

    assert client.get("/lift").status_code == 404

    sketch = tmp_path / "LIFT DESIGN" / "RAJAT_VILLA_LIFT_SKETCH.html"
    sketch.parent.mkdir(parents=True)
    sketch.write_text("<html>LIFT-1</html>", encoding="utf-8")
    response = client.get("/lift")
    assert response.status_code == 200
    assert b"LIFT-1" in response.data


def test_lift_drawing_pdf_is_a4_landscape_and_greyscale(tmp_path):
    fitz = pytest.importorskip("pymupdf")
    import lift_design

    path = lift_design.write_pdf(lift_design.build(), tmp_path / "lift.pdf")
    assert path.stat().st_size > 2000
    doc = fitz.open(path)
    try:
        assert doc.page_count == 4
        for page in doc:
            width, height = page.rect.width, page.rect.height
            assert width > height                                     # landscape
            assert abs(width - 841.89) < 1.5 and abs(height - 595.28) < 1.5   # A4
        samples = doc[0].get_pixmap(colorspace=fitz.csRGB, dpi=50).samples
        assert all(samples[i] == samples[i + 1] == samples[i + 2]
                   for i in range(0, len(samples), 3))            # black & white only
    finally:
        doc.close()


def test_stair_drawing_pdf_is_a4_landscape_and_greyscale(tmp_path):
    fitz = pytest.importorskip("pymupdf")
    import staircase_design

    record = staircase_design.build({"mark": "STAIR-1", "floor_to_floor_m": 3.30})
    assert record["feasible"]
    path = staircase_design.write_pdf(record, tmp_path / "stair.pdf")
    assert path.stat().st_size > 2000
    doc = fitz.open(path)
    try:
        assert doc.page_count == 3
        for page in doc:
            width, height = page.rect.width, page.rect.height
            assert width > height                                     # landscape
            assert abs(width - 841.89) < 1.5 and abs(height - 595.28) < 1.5   # A4
        samples = doc[0].get_pixmap(colorspace=fitz.csRGB, dpi=50).samples
        assert all(samples[i] == samples[i + 1] == samples[i + 2]
                   for i in range(0, len(samples), 3))            # black & white only
    finally:
        doc.close()


def test_stair_variant_catalogue_is_feasible(tmp_path):
    import staircase_design

    records = staircase_design.run_all(out=tmp_path)
    assert set(records) == {"STAIR-1", "STAIR-2", "STAIR-3"}
    assert all(r["feasible"] for r in records.values())
    assert (tmp_path / "STAIR-1_DRAWINGS.pdf").is_file()


def test_make_pack_builds_zip_and_extracts(tmp_path):
    import make_pack

    summary = make_pack.pack(zip_path=tmp_path / "pack.zip",
                             extract=True, extract_dir=tmp_path / "out",
                             do_refresh=False)
    assert summary["zip"].is_file()
    assert summary["files"] > 0
    import zipfile
    names = zipfile.ZipFile(summary["zip"]).namelist()
    assert "auto-struct-deploy-pack/code/make_pack.py" in names
    assert any(n.startswith("auto-struct-deploy-pack/lift/") for n in names)
    assert (tmp_path / "out" / "code" / "make_pack.py").is_file()


def test_two_column_oracle_service_screens():
    import math

    from tests.oracles import two_column as oracle

    uniform = oracle.combined(5, 2, 1, 4, 600, 600, 200, 100)
    assert uniform["pressure_profile"] == [[0., 130.], [5, 130.]]
    assert uniform["checks"]["RCC design"] == "WITHHELD"
    assert abs(uniform["section_samples"][-1]["moment_kNm"]) < 1e-8
    partial = oracle.combined(5, 2, .5, 1, 600, 600, 200)
    assert partial["pressure_profile"] == [[0., 1200 / 2.25], [2.25, 0.]]
    assert partial["checks"]["Gross pressure"] == "FAIL"
    assert abs(partial["section_samples"][-1]["shear_kN"]) < 1e-8
    assert abs(partial["section_samples"][-1]["moment_kNm"]) < 1e-8
    reactions = oracle.strap(4, .4, 600, 600, 4, 4, 200, 50, 50)["loads"]
    assert reactions["Exterior reaction kN"] == 710
    assert reactions["Interior reaction kN"] == 590
    assert math.isclose(reactions["Exterior reaction kN"] + reactions["Interior reaction kN"], 1300)
    assert oracle.strap(4, 2, 600, 200, 4, 4, 200)["checks"]["Gross pressure"] == "WITHHELD"
