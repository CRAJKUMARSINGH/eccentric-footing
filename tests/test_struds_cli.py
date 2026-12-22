"""Packaged-CLI twins — xfail until the cli.py MERGE row lands.

DELETE-COPIES.md lists ``apply``/``undo``/``review``/``draw-dxf`` as packaged
subcommands still to be ported into canonical ``src/struds/cli.py``. These tests
pin the expected behaviour; ``xfail_strict`` turns the eventual port into an
XPASS failure so the marker cannot be forgotten.
"""
import sqlite3

import pytest

from struds import cli
from struds.txn import Journal

_PEND = pytest.mark.xfail(
    strict=True,
    reason="canonical cli.py lacks apply/undo/review/draw-dxf "
           "(DELETE-COPIES.md cli.py MERGE row still pending)",
)


@_PEND
def test_undo_restores_element_kind_and_rejects_a_second_undo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "column.txt"
    template = "COLUMN C1 size={}x450 grade=M25 steel=Fe500 from=+0.000 to=+3.000 grid=A1"

    source.write_text(template.format(300), encoding="utf-8")
    assert cli.main(["apply", str(source)]) == 0
    directory = Journal(tmp_path).dir
    before = set(directory.glob("*.json"))

    source.write_text(template.format(450), encoding="utf-8")
    assert cli.main(["apply", str(source)]) == 0
    txid = (set(directory.glob("*.json")) - before).pop().stem
    assert cli.main(["undo", txid]) == 0

    with sqlite3.connect(cli.DB) as connection:
        kind, data = connection.execute("SELECT kind, data FROM element").fetchone()
    assert kind == "Column"
    assert "300" in data
    assert cli.main(["undo", txid]) == 2
    assert cli.main(["review", "--project", "DEMO", "--rev", "R1"]) == 0


@_PEND
def test_native_section_dxf_contains_editable_geometry(tmp_path, monkeypatch):
    from pathlib import Path

    import ezdxf

    fixture = Path(__file__).resolve().parents[1] / "fixtures" / "sample_valid.txt"
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "S1-section.dxf"
    assert cli.main([
        "draw-dxf", str(fixture), "--sheet", "SLAB_SECTION", "--scope", "S1",
        "--project", "P-701", "--rev", "R1", "--out", str(path),
    ]) == 0
    drawing = ezdxf.readfile(path)
    assert drawing.units == ezdxf.units.MM
    assert not drawing.audit().errors
    kinds = {entity.dxftype() for entity in drawing.modelspace()}
    assert {"LINE", "TEXT", "LWPOLYLINE", "CIRCLE"} <= kinds
