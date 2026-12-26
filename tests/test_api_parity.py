"""The API must not change a single number: parity with the engine, exactly."""
from __future__ import annotations

import warnings

import pytest

from struds.api import DesignRequest, design
from struds.components import eccentric_footing as ef

CASES = [
    dict(P_kN=694.227, Mx_kNm=10.995, My_kNm=8.721,
         col_x_mm=230.0, col_y_mm=300.0,
         length_mm=1600.0, width_mm=2000.0, depth_mm=525.0,
         net_sbc_kpa=250.0, df_mm=750.0, position="center"),
    dict(P_kN=890.0, Mx_kNm=0.0, My_kNm=0.0,
         col_x_mm=300.0, col_y_mm=450.0,
         length_mm=2200.0, width_mm=2400.0, depth_mm=600.0,
         net_sbc_kpa=250.0, df_mm=750.0, position="center"),
    dict(P_kN=760.0, Mx_kNm=12.0, My_kNm=0.0,
         col_x_mm=230.0, col_y_mm=600.0,
         length_mm=1800.0, width_mm=2000.0, depth_mm=600.0,
         net_sbc_kpa=250.0, df_mm=750.0, position="center"),
]


def _typed(kw) -> DesignRequest:
    from struds.api import ColumnStub, Constraints, Loads, Material, Soil
    return DesignRequest(
        column=ColumnStub(bx=kw["col_x_mm"], by=kw["col_y_mm"], cover_mm=50.0),
        loads=Loads(N=kw["P_kN"], Mx=kw.get("Mx_kNm", 0.0),
                    My=kw.get("My_kNm", 0.0)),
        soil=Soil(sbc_kpa=kw["net_sbc_kpa"], gamma_soil=18.0),
        material=Material(fck=25.0, fy=415.0),
        constraints=Constraints(
            position="interior", outer_overhang_mm=50.0,
            max_iterations=200,
        ),
        start_L=kw["length_mm"],
        start_B=kw["width_mm"],
        start_D=kw["depth_mm"],
    )


@pytest.mark.parametrize("kw", CASES)
def test_api_matches_engine(kw):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        engine = ef.design(**kw)
    res = design(_typed(kw))
    assert res.raw["geometry"]["length_mm"] == engine["geometry"]["length_mm"]
    assert res.raw["geometry"]["width_mm"] == engine["geometry"]["width_mm"]
    assert res.raw["geometry"]["depth_mm"] == engine["geometry"]["depth_mm"]
    assert res.raw["checks"]["qmax_kpa"] == pytest.approx(engine["checks"]["qmax_kpa"])
    assert res.raw["feasible"] == engine["feasible"]


@pytest.mark.parametrize("kw", CASES)
def test_api_check_matches_engine_check(kw):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        engine = ef.design(**kw)
    from struds.api import check
    res = check(_typed(kw),
                engine["geometry"]["length_mm"],
                engine["geometry"]["width_mm"],
                engine["geometry"]["depth_mm"])
    assert res.raw["checks"]["qmax_kpa"] == pytest.approx(engine["checks"]["qmax_kpa"])
    assert res.raw["checks"]["punch_ok"] == engine["checks"]["punch_ok"]
