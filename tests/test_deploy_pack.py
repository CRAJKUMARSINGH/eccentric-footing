"""Deploy pack (docs + starter modules) and the starter behaviour."""
import zipfile

import pytest

from starter import excel_nodes, statements_grammar, strap_detect, struds_std


def test_pack_includes_docs_deploy_files_and_starters(tmp_path):
    import make_pack

    summary = make_pack.pack(zip_path=tmp_path / "pack.zip", do_refresh=False)
    names = set(zipfile.ZipFile(summary["zip"]).namelist())
    root = "auto-struct-deploy-pack"
    for doc in ("DUE-TASKS.md", "5-WEEK-PLAN.md", "TUTORIAL-16.md",
                "COMPONENT-ADDITION.md", "STRUDS-INPUT-BRIDGE.md",
                "BINDER-SPEC.md", "STATEMENTS-GRAMMAR.md", "DEPLOY-NETLIFY.md"):
        assert f"{root}/{doc}" in names
    assert f"{root}/netlify.toml" in names
    assert f"{root}/site/_headers" in names
    for starter in ("__init__.py", "statements_grammar.py", "excel_nodes.py",
                    "strap_detect.py", "struds_std.py"):
        assert f"{root}/starter/{starter}" in names


def test_offline_fallback_rebuilds_without_the_repo(tmp_path, monkeypatch):
    import make_pack

    # No repo files beside the script: the pack must rebuild from EMBEDDED.
    monkeypatch.setattr(make_pack, "BASE", tmp_path)
    summary = make_pack.pack(zip_path=tmp_path / "pack.zip", do_refresh=False)
    names = set(zipfile.ZipFile(summary["zip"]).namelist())
    root = "auto-struct-deploy-pack"
    wanted = make_pack.PACK_DOCS + make_pack.DEPLOY_FILES + make_pack.STARTER_FILES
    for name in wanted:
        assert f"{root}/{name}" in names


def test_pack_refuses_a_blank_archive(tmp_path, monkeypatch):
    import make_pack

    blank = tmp_path / "blank.txt"
    blank.write_bytes(b"")
    monkeypatch.setattr(make_pack, "collect", lambda: [("blank.txt", blank)])
    with pytest.raises(ValueError):
        make_pack.pack(zip_path=tmp_path / "pack.zip", do_refresh=False)


def test_pack_refuses_an_empty_pack_entry(tmp_path, monkeypatch):
    import make_pack

    # A blank file this script owns (docs/deploy/starters) must abort the pack.
    monkeypatch.setattr(make_pack, "collect", lambda: [("DUE-TASKS.md", "")])
    with pytest.raises(ValueError):
        make_pack.pack(zip_path=tmp_path / "pack.zip", do_refresh=False)


def test_pack_reports_a_sized_manifest(tmp_path):
    import make_pack

    summary = make_pack.pack(zip_path=tmp_path / "pack.zip", do_refresh=False)
    assert summary["manifest"]
    assert all(set(row) == {"path", "bytes", "sha256"} for row in summary["manifest"])
    assert any(row["path"].endswith("DUE-TASKS.md") for row in summary["manifest"])


def test_deploy_pack_page_and_api():
    import app_server

    client = app_server.app.test_client()
    page = client.get("/deploy-pack")
    assert page.status_code == 200
    assert b"make_pack.py" in page.data

    data = client.get("/api/deploy-pack").json
    assert data["files"][0]["name"] == "make_pack.py"
    names = {item["name"] for item in data["files"]}
    assert {"netlify.toml", "site/_headers", "DUE-TASKS.md",
            "starter/struds_std.py"} <= names


def test_struds_std_emits_a_staad_slab():
    mesh = struds_std.MeshBuilder()
    a, b, c, d = (mesh.node(x, y) for x, y in [(0, 0), (4, 0), (4, 3), (0, 3)])
    mesh.quad(a, b, c, d)
    nodes = [struds_std.SlabNode(*joint) for joint in mesh.joints]
    text = struds_std.emit_slab(nodes, mesh.quads, 125, finish=1.5, live=2.0)
    assert "UNIT METER KN" in text
    assert "ELEMENT INCIDENCES SHELL" in text
    assert "LOAD COMB 101 1.5(DL+LL)" in text
    assert text.rstrip().endswith("FINISH")


def test_struds_std_rejects_undefined_node():
    with pytest.raises(ValueError):
        struds_std.emit_slab([struds_std.SlabNode(1, 0, 0)], [(1, 2, 3, 4)], 125)


def test_range_of_compresses_runs():
    assert struds_std.range_of([1, 2, 3, 5]) == "1 TO 3 5"
    assert struds_std.range_of([]) == ""


def test_excel_nodes_parses_headers_and_delimiters():
    nodes, warnings = excel_nodes.parse_node_sheet("node,x,y\n1,0,0\n2,5,0\n3,5,4\n4,0,4\n")
    assert not warnings
    assert len(nodes) == 4
    xs, ys = excel_nodes.node_grid(nodes)
    assert xs == [0.0, 5.0] and ys == [0.0, 4.0]

    headerless, _ = excel_nodes.parse_node_sheet("1\t0\t0\n2\t5\t0\n3\t5\t4")
    assert [n.id for n in headerless] == [1, 2, 3]


def test_excel_nodes_parses_rect_slab_sheet():
    slabs, warnings = excel_nodes.parse_rect_slab_sheet(
        "id,n1,n2,n3,n4,thick,finish,live,fck\nS1,1,2,3,4,125,1.5,2.0,25\n")
    assert not warnings
    assert slabs[0].id == "S1"
    assert slabs[0].nodes == (1, 2, 3, 4)
    assert slabs[0].thick == 125 and slabs[0].fck == 25


def test_strap_detect_flags_out_of_kern_and_over_sbc():
    # Large service moment on a small pad -> peak pressure above SBC.
    flagged = strap_detect.strap_required(694.227, 7.330, 5.814, 1400, 1300, sbc=250)
    assert flagged.required
    # Light load well inside the kern and under SBC -> single pad is fine.
    fine = strap_detect.strap_required(1000.0, 10.0, 0.0, 2000, 2000, sbc=300)
    assert not fine.required


def test_statements_grammar_correction_loop():
    fixed, _, status = statements_grammar.correct(
        "COLUMN C1 size=450x300 grade=M25 steel=Fe415 from=+0.000 to=+3.200 grid=A1")
    assert status == "FIXED"
    assert fixed[0].keys["size"] == "300x450"

    _, _, hold = statements_grammar.correct(
        "COLUMN C1 size=230x300 grade=M25 steel=Fe415 from=+3.200 to=+0.000 grid=A1")
    assert hold == "HOLD"

    _, diags, ok = statements_grammar.correct(
        "COLUMN C1 size=230x300 grade=M25 steel=Fe415 from=+0.000 to=+3.200 grid=A1\n"
        "FOOTING F1 size=1400x1300x775 grade=M25 steel=Fe415 under=C1 sbc=250 depth=+0.750")
    assert ok == "OK"
    assert not [d for d in diags if d.severity == "ERROR"]
