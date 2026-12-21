"""Phase G — New building intake: the spec form page and the pipeline runner."""
import pytest

import app_server


@pytest.fixture()
def client():
    app_server.app.config.update(TESTING=True)
    return app_server.app.test_client()


@pytest.fixture()
def isolated_out(tmp_path, monkeypatch):
    """Redirect the runner's output base into a throwaway directory."""
    monkeypatch.setattr(app_server, "NEW_BUILDING_OUT_DIR", tmp_path)
    return tmp_path


VALID = {
    "name": "task01",
    "grid_x": "0, 4.089",
    "grid_z": "0, 3.05, 5.49, 8.08, 12.19",
    "storeys": "5",
    "storey_height": "3.0",
    "plinth_height": "0",
    "column_yd": "0.30",
    "column_zd": "0.60",
    "beam_yd": "0.45",
    "beam_zd": "0.30",
    "floor_ll": "2.0",
    "floor_finish": "1.5",
    "partition": "1.0",
    "sbc_net": "250",
    "founding_depth": "1.5",
    "seismic_zone": "III",
    "seismic_r": "5.0",
    "seismic_i": "1.2",
}


def test_get_returns_the_form(client):
    response = client.get("/new-building")
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert '<form method="post" action="/new-building">' in page
    assert 'name="grid_x"' in page
    assert 'name="grid_z"' in page
    assert 'type="submit"' in page
    assert "Run design" in page


def test_post_valid_brief_runs_the_pipeline(client, isolated_out):
    response = client.post("/new-building", data=VALID)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Design complete" in page

    root = isolated_out / "task01"
    assert (root / "02_model" / "task01.std").is_file()
    assert (root / "04_design" / "beams.csv").is_file()
    assert sorted((root / "04_design").glob("*.csv")), "expected member schedule CSVs"
    assert (root / "05_foundation" / "footings.csv").is_file()
    assert (root / "08_report" / "report.md").is_file()


def test_post_invalid_brief_reports_the_error(client, isolated_out):
    response = client.post("/new-building", data={**VALID, "grid_x": "not, numbers"})
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    assert "Could not run the design." in page
    assert "Grid X" in page
    assert "Traceback" not in page
    assert not (isolated_out / "task01").exists()
