import pytest

from app_server import app


@pytest.fixture()
def client():
    app.config.update(TESTING=True)
    return app.test_client()


GOOD = dict(P_kN=700.0, Mx_kNm=7.33, My_kNm=5.81, col_x_mm=230, col_y_mm=300,
            length_mm=2500, width_mm=2500, depth_mm=650, net_sbc_kpa=250,
            df_mm=750, position="center")


def test_component_list_covers_the_registry(client):
    from struds.components import REGISTRY

    data = client.get("/components").get_json()
    assert set(data) == set(REGISTRY)
    assert {"staircase", "lift_well", "shear_wall", "eccentric_footing"} <= set(data)
    assert all(isinstance(v, str) and v for v in data.values())


def test_design_page_is_served(client):
    r = client.get("/design/")
    assert r.status_code == 200
    assert b"Component designer" in r.data


def test_valid_design_returns_two_hundred(client):
    r = client.post("/component/eccentric_footing", json=GOOD)
    assert r.status_code == 200
    body = r.get_json()
    assert "feasible" in body and "checks" in body


def test_unknown_component_is_not_found(client):
    r = client.post("/component/pile_cap", json={})
    assert r.status_code == 404
    assert "unknown component" in r.get_json()["error"]


def test_bad_position_is_a_bad_request(client):
    r = client.post("/component/eccentric_footing", json={**GOOD, "position": "middle"})
    assert r.status_code == 400
    assert r.get_json()["field"] == "position"


def test_pad_smaller_than_column_is_a_bad_request(client):
    r = client.post("/component/eccentric_footing",
                    json={**GOOD, "length_mm": 200, "width_mm": 200})
    assert r.status_code == 400
    assert r.get_json()["field"] == "length_mm"


def test_hopeless_pad_is_unprocessable_with_the_attempt(client):
    r = client.post("/component/eccentric_footing", json={**GOOD, "P_kN": 20000.0})
    assert r.status_code == 422
    body = r.get_json()
    assert body["governing"] == "bearing_ok"
    assert body["result"]["governing"] == "bearing_ok"
    assert body["result"]["geometry"]["length_mm"] > 2500


def test_misspelled_key_is_a_bad_request(client):
    r = client.post("/component/eccentric_footing", json={**GOOD, "P_kNn": 700.0})
    assert r.status_code == 400
    assert "bad input" in r.get_json()["error"]


def test_other_components_still_dispatch(client):
    r = client.post("/component/shear_wall",
                    json=dict(thickness_mm=200, wall_length_mm=1800,
                              wall_height_mm=3300, Pu_kN=0, Mu_kNm=0, Vu_kN=0))
    assert r.status_code == 200
