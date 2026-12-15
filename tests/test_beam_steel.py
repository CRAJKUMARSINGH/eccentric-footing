import pytest

from struds.components import is456


def test_beam_minimum_exceeds_the_slab_minimum():
    assert (is456.min_steel_beam(300.0, 500.0, 415.0)
            > is456.min_steel_slab(300.0, 550.0, 415.0))


def test_beam_minimum_is_the_clause_ratio():
    assert is456.min_steel_beam(300.0, 500.0, 415.0) == pytest.approx(
        0.85 * 300.0 * 500.0 / 415.0)


def test_beam_minimum_tightens_as_fy_falls():
    assert is456.min_steel_beam(300.0, 500.0, 250.0) > is456.min_steel_beam(
        300.0, 500.0, 500.0)
