# -*- coding: utf-8 -*-
"""Screening purlin comparison (IS 800 SHS vs IS 801 cold-formed Z)."""
from peb import purlins


def test_shs_props_closed_form():
    p = purlins.shs_props(100.0, 4.0)
    assert p["A_mm2"] == 100 ** 2 - 92 ** 2
    assert abs(p["Ix_mm4"] - (100 ** 4 - 92 ** 4) / 12) < 1e-6
    assert abs(p["Zx_mm3"] - 2 * p["Ix_mm4"] / 100) < 1e-6


def test_z_props_geometry_area():
    p = purlins.z_props(200.0, 65.0, 2.5, 15.0)
    assert p["A_mm2"] > 0 and p["Ix_mm4"] > 0 and p["Zx_mm3"] > 0
    # web + 2 flanges + 2 lips (square corners)
    assert abs(p["A_mm2"] - (200 * 2.5 + 2 * 65 * 2.5 + 2 * 15 * 2.5)) < 1.0


def test_effective_width_reduces_slender_flange():
    b_eff, lam = purlins.effective_width(200.0, 2.0, 250.0)
    assert lam > 0.673
    assert b_eff < 200.0
    # stocky element stays fully effective
    b_full, lam2 = purlins.effective_width(40.0, 6.0, 250.0)
    assert lam2 <= 0.673 and b_full == 40.0


def test_compare_picks_a_winner():
    res = purlins.compare(6.0, 1.5, 0.15, 0.57, 1.0)
    assert res["best_shs"] is not None and res["best_z"] is not None
    assert res["winner"] in ("SHS", "Z purlin")
    assert res["saving_pct"] is not None and res["saving_pct"] >= 0
    for row in res["shs"] + res["z"]:
        assert row["util"] == max(row["util_bend"], row["util_shear"], row["util_defl"])


def test_longer_span_never_lighter():
    short = purlins.compare(5.0, 1.5, 0.15, 0.57, 1.0)["best_z"]["mass_kg"]
    long = purlins.compare(9.0, 1.5, 0.15, 0.57, 1.0)["best_z"]["mass_kg"]
    assert long >= short


def test_purlins_api_compares(client):
    r = client.get("/api/peb/purlins?span=6&spacing=1.5&dead=0.15&live=0.57&wind=1.0")
    assert r.status_code == 200
    body = r.get_json()
    assert body["best_z"] is not None and body["best_shs"] is not None
    assert body["project"] is None
    assert "disclaimer" in body


def test_purlins_api_portfolio_preset(client):
    examples = client.get("/api/peb/examples").get_json()
    first = examples[0]
    r = client.get(f"/api/peb/purlins?model={first['name']}")
    assert r.status_code == 200
    body = r.get_json()
    assert body["project"] == first["name"]
    # the preset span is the frame's bay spacing (the purlin span)
    assert body["span_m"] == first["spacing"]


def test_purlins_api_rejects_bad_input(client):
    assert client.get("/api/peb/purlins?span=abc").status_code == 400
    assert client.get("/api/peb/purlins?span=0").status_code == 400
    assert client.get("/api/peb/purlins?model=no-such-frame").status_code == 404
