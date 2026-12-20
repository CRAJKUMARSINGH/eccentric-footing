"""New component designers and their STAAD generators."""
import pytest


def test_lintel_designs_a_sane_opening():
    from struds.components import lintel
    result = lintel.design(clear_span_mm=1200, bearing_mm=230, D_mm=300, b_mm=230)
    assert result["feasible"]
    assert result["main_steel"]["provided_mm2"] >= result["Ast_min_mm2"]


def test_lintel_flags_a_shallow_section():
    from struds.components import lintel
    assert not lintel.design(D_mm=120, b_mm=230)["feasible"]


def test_sunshade_feasible_and_thin_section_fails():
    from struds.components import sunshade
    assert sunshade.design()["feasible"]
    assert not sunshade.design(thickness_mm=50)["feasible"]


def test_plinth_beam_cover_rule():
    from struds.components import plinth_beam
    assert plinth_beam.design()["checks"]["cover_ok"]
    assert not plinth_beam.design(cover_mm=25)["checks"]["cover_ok"]


def test_registry_exposes_the_new_components():
    from struds.components import REGISTRY
    assert {"lintel", "sunshade", "plinth_beam"} <= set(REGISTRY)


@pytest.mark.parametrize("slug", ["lintel", "plinth-beam"])
def test_new_staad_generators_emit_wellformed_files(slug):
    from struds.staad_generators import GENERATORS
    if slug == "lintel":
        result = GENERATORS[slug](1200, 230, 2700, 230, 230, 300, wall_load=12)
    else:
        result = GENERATORS[slug](3000, 230, 450, 2700, 230, wall_load=12)
    assert result.text.startswith("STAAD SPACE")
    assert result.text.endswith("PERFORM ANALYSIS\nFINISH")
    assert "MEMBER INCIDENCES" in result.text and "MEMBER PROPERTY CONCRETE" in result.text
    assert "SUPPORTS" in result.text
