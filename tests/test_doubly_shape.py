import pytest

from struds.components import eccentric_footing as ef


def test_mesh_block_has_top_keys_on_both_shapes():
    stop = ef.check(900.0, My_kNm=1400.0, length_mm=900, width_mm=900,
                    depth_mm=600, net_sbc_kpa=250.0)
    full = ef.check(800.0, length_mm=2400, width_mm=2400, depth_mm=700,
                    net_sbc_kpa=250.0)
    assert set(stop["mesh"]) == set(full["mesh"])
    assert set(stop["mesh"]) == {"along_x", "along_y", "along_x_top", "along_y_top"}


def test_asc_is_reported_on_both_shapes():
    stop = ef.check(900.0, My_kNm=1400.0, length_mm=900, width_mm=900,
                    depth_mm=600, net_sbc_kpa=250.0)
    assert stop["checks"]["flexure_x_asc_mm2"] == 0.0


def test_top_meshes_are_independent_dicts():
    r = ef.check(2800.0, length_mm=2000, width_mm=2000, depth_mm=300,
                 sbc_gross_kpa=800.0)
    assert r["mesh"]["along_x_top"] is not r["mesh"]["along_x"]
