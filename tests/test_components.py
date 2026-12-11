"""Smoke + behaviour tests for the struds.components designers and their dispatch."""
import pytest

from struds.components import REGISTRY


def test_registry_exposes_named_designers():
    assert set(REGISTRY) == {"staircase", "lift_well", "shear_wall", "eccentric_footing"}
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
        col_x_mm=230, col_y_mm=300, length_mm=2500, width_mm=2500, depth_mm=650)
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
        position="corner")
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
