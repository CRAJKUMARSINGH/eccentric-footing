"""Tests for the parametric STAAD .STD generators and the node-table slab."""
import pytest


def _generators():
    from struds.staad_generators import (
        generate_lift_core, generate_shear_wall, generate_staircase,
        generate_sunshade,
    )
    return generate_shear_wall, generate_lift_core, generate_staircase, generate_sunshade


def test_shear_wall_emits_joints_material_loads_and_combinations():
    (generate_shear_wall, *_ ) = _generators()
    result = generate_shear_wall(4.0, 3.0, 200, mesh_x=4, mesh_z=4,
                                 top_dead=100, top_live=40, lateral=60)
    text = result.text
    assert text.startswith("STAAD SPACE")
    assert text.endswith("PERFORM ANALYSIS\nFINISH")
    assert "UNIT METER KN" in text
    assert "ELEMENT INCIDENCES" in text
    assert "ELEMENT PROPERTY CONCRETE\n1 TO 16 TH 0.200" in text
    assert "SUPPORTS\n" in text and "FIXED" in text
    assert "LOAD 1 LOADTYPE DEAD" in text and "LOAD 3 LOADTYPE WIND" in text
    assert "LOAD COMB 101 1.5(DL+LL)" in text
    assert "LOAD COMB 102 1.2(DL+LL+WL)" in text
    assert {"1 1.5 2 1.5", "1 1.2 2 1.2 3 1.2"} <= set(text.splitlines())
    assert result.filename == "struds-shear-wall.std"


def test_shear_wall_without_lateral_drops_the_wind_case():
    (generate_shear_wall, *_ ) = _generators()
    text = generate_shear_wall(3.0, 3.0, 200, lateral=0).text
    assert "LOADTYPE WIND" not in text
    assert "LOAD COMB 101 1.5(DL+LL)" in text
    assert "1.5(DL+WL)" not in text


def test_lift_core_builds_three_walls():
    (_, generate_lift_core, *_ ) = _generators()
    result = generate_lift_core(2.5, 2.5, 200, 3.0, floor_dead=200, floor_live=80)
    assert result.text.count(";") >= 48          # three 4×4 plate walls
    assert result.filename == "struds-lift-core.std"
    assert "U-shaped" in result.title


def test_staircase_supports_both_landing_edges():
    (_, _, generate_staircase, _ ) = _generators()
    text = generate_staircase(150, 1.2, 1.2, 1.2, 150, 300, 11,
                              finish_load=2.0, live_load=3.0).text
    supports = text.split("SUPPORTS\n", 1)[1].split("\nLOAD", 1)[0]
    assert supports.count("FIXED") == 2          # start + end landing edges
    assert "LOAD 2 LOADTYPE LIVE" in text


def test_sunshade_has_members_properties_and_no_combinations():
    (_, _, _, generate_sunshade) = _generators()
    text = generate_sunshade(6.0, 1.2, 120, 3.0, 300, 250, 450, 3.0,
                             finish_load=1.5).text
    assert "MEMBER INCIDENCES" in text
    assert "MEMBER PROPERTY CONCRETE" in text
    assert "PRI 0.300 0.300" in text          # column stubs
    assert "PRI 0.250 0.450" in text          # floor beams
    assert "LOAD COMB" not in text            # includeCombos = false


def test_edge_shares_and_range_of_helpers():
    from struds.staad_generators import edge_shares, range_of
    assert edge_shares(0, 100) == []
    assert edge_shares(1, 100) == [100]
    assert edge_shares(5, 400) == [50, 100, 100, 100, 50]
    assert range_of([1, 2, 3, 5, 6, 9]) == "1 TO 3 5 TO 6 9"
    assert range_of([]) == ""


def test_parse_node_table_reads_header_and_headerless_id_column():
    from struds.staad_generators import parse_node_table
    nodes, warnings, delimiter = parse_node_table(
        "node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n")
    assert delimiter == "comma" and warnings == []
    assert [(n.x, n.y) for n in nodes] == [(0, 0), (5, 0), (5, 4), (0, 4)]

    headerless, warnings, _ = parse_node_table("1,0,0\n2,5,0\n3,5,4\n4,0,4\n")
    assert [n.x for n in headerless] == [0, 5, 5, 0]

    tabbed, _, delim = parse_node_table("1\t0\t0\n2\t5\t0\n3\t5\t4\n4\t0\t4\n")
    assert delim == "tab" and len(tabbed) == 4


def test_generate_slab_places_supports_on_the_node_grid():
    from struds.staad_generators import generate_slab, parse_node_table
    nodes, _, _ = parse_node_table(
        "node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n5,2.5,0\n6,2.5,4\n")
    result = generate_slab(nodes, 150, 1.5, 3.0)
    assert result["warnings"] == []
    assert "1 TO 8" in result["text"]           # 2 × 1 grid cells × (2×2 plates)
    assert "FIXED" in result["text"]
    summary = dict(result["summary"])
    assert summary["Supports"] == "6 joints FIXED (from the node table)"
    assert summary["Slab"] == "150 mm; finish 1.5 kN/m²; live 3.0 kN/m²"


def test_generate_slab_needs_four_nodes():
    from struds.staad_generators import generate_slab
    result = generate_slab([], 150, 1.5, 3.0)
    assert result["text"] == "" and result["warnings"]


def test_staad_generator_routes():
    import app_server
    client = app_server.app.test_client()

    listing = client.get("/staad/generators")
    assert listing.status_code == 200
    assert {"shear-wall", "lift-core", "stair", "sunshade",
            "lintel", "plinth-beam"} <= set(listing.json)

    ok = client.post("/staad/generate/shear-wall", json={
        "wall_length": 4, "wall_height": 3, "thickness": 200, "lateral": 60})
    assert ok.status_code == 200
    assert ok.json["filename"] == "struds-shear-wall.std"
    assert "STAAD SPACE" in ok.json["text"]

    assert client.post("/staad/generate/nope", json={}).status_code == 404
    assert client.post("/staad/generate/shear-wall", json={"bogus": 1}).status_code == 400

    slab = client.post("/staad/slab", json={
        "table": "node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n", "thickness": 150})
    assert slab.status_code == 200
    assert slab.json["delimiter"] == "comma"
    assert client.post("/staad/slab", json={"table": 5}).status_code == 400
