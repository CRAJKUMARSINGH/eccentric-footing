"""The instruction checker must never approve input it did not validate."""
from __future__ import annotations

import app_server

COL = "COLUMN C1 size=230x450 grade=M25 steel=Fe415 from=+0.000 to=+3.000 grid=A1\n"


def _check(text):
    return app_server.app.test_client().post("/parse", json={"text": text}).get_json()


def test_nonsense_is_rejected():
    assert _check("THIS IS NOT AN INSTRUCTION")["ok"] is False


def test_unknown_support_is_rejected():
    beam = ("BEAM B1 size=230x450 grade=M25 steel=Fe415 from=A1 to=B1 "
            "load=UDL10 support=C1,C9\n")
    assert _check(COL + beam)["ok"] is False


def test_duplicate_mark_is_rejected():
    assert _check(COL + COL)["ok"] is False


def test_valid_line_is_accepted():
    result = _check(COL)
    assert result["ok"] is True
    assert result["nodes"] == 1


def test_new_building_name_cannot_leave_output_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(app_server, "NEW_BUILDING_OUT_DIR", str(tmp_path / "a" / "b"))
    form = dict(name="../../escaped", grid_x="0 4", grid_z="0 4", storeys="1",
                storey_height="3", column_yd="0.45", column_zd="0.3", beam_yd="0.45",
                beam_zd="0.23", floor_ll="2", floor_finish="1", partition="1",
                sbc_net="250", founding_depth="1.5", seismic_r="5", seismic_i="1")
    page = app_server.app.test_client().post("/new-building", data=form).get_data(as_text=True)
    assert "Design complete" not in page
    assert not list(tmp_path.rglob("*.std"))


def test_solver_status_says_unavailable_with_reasons(monkeypatch):
    monkeypatch.setattr("tools.preflight.find_struds_exe", lambda: None)
    body = app_server.app.test_client().get("/api/solver").get_json()
    assert body["status"] == "unavailable"
    assert body["reasons"]


def test_calculator_short_name_redirects_to_the_react_app():
    client = app_server.app.test_client()
    resp = client.get("/calculator")
    assert resp.status_code in (301, 302, 307, 308)
    assert resp.headers["Location"].endswith("/app/")
    assert client.get("/calculator/").status_code == 200
