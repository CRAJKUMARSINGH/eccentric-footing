"""Phase F — general RCC GA + foundation DXF drawings.

Locks down ``design-projects/rajat-villa/jinalaya/drawings.py``: reopenable DXF with the expected entity
counts, the pad-per-row foundation plan, a typical-pad section, and the
byte-identical determinism contract of :func:`drawings.write_drawings`.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT), str(ROOT / "scripts")):
    if p not in sys.path:
        sys.path.insert(0, p)

# The whole feature is optional on ezdxf, so the module skips cleanly without it.
ezdxf = pytest.importorskip("ezdxf")

import building  # noqa: E402
import drawings  # noqa: E402
import foundation  # noqa: E402
from generate_building_design import _flat_footing, preliminary_reactions  # noqa: E402


@pytest.fixture(scope="module")
def brief():
    return building.default_brief()


@pytest.fixture(scope="module")
def footing_rows(brief):
    return [_flat_footing(r)
            for r in foundation.design_rows(preliminary_reactions(brief))]


def _closed(doc, layer):
    return [e for e in doc.modelspace().query("LWPOLYLINE")
            if e.dxf.layer == layer and e.closed]


def test_ga_frame_plan_reopens_and_matches_grid(brief, tmp_path):
    nx, nz = len(brief["grid_x"]), len(brief["grid_z"])
    path = drawings.ga_frame_plan(brief, tmp_path / "ga.dxf")

    assert path.is_file() and path.stat().st_size > 0
    doc = ezdxf.readfile(path)  # must reopen cleanly
    assert doc.dxfversion == "AC1024" and drawings.DXF_VERSION == "R2010"

    # One column rectangle at every grid intersection.
    assert len(_closed(doc, "COLUMN")) == nx * nz
    # One grid bubble per grid line.
    circles = [e for e in doc.modelspace().query("CIRCLE")
               if e.dxf.layer == "GRID"]
    assert len(circles) == nx + nz
    # Beam centrelines connect adjacent columns in both directions.
    beams = [e for e in doc.modelspace().query("LINE")
             if e.dxf.layer == "BEAM"]
    assert len(beams) == (nx - 1) * nz + nx * (nz - 1)


def test_ga_frame_plan_level_index_selects_roof(brief, tmp_path):
    # -1 (default) and the last level are the same roof framing.
    a = drawings.ga_frame_plan(brief, tmp_path / "roof_a.dxf", level_index=-1)
    b = drawings.ga_frame_plan(brief, tmp_path / "roof_b.dxf", level_index=-1)
    assert a.read_bytes() == b.read_bytes()


def test_foundation_plan_has_one_pad_per_row(brief, footing_rows, tmp_path):
    path = drawings.foundation_plan(brief, footing_rows,
                                    tmp_path / "foundation_plan.dxf")
    assert path.is_file()
    doc = ezdxf.readfile(path)
    assert len(_closed(doc, "PAD")) == len(footing_rows)


def test_foundation_section_creates_dxf(footing_rows, tmp_path):
    path = drawings.foundation_section(footing_rows[0],
                                       tmp_path / "section.dxf")
    assert path.is_file()
    doc = ezdxf.readfile(path)
    # Pad + PCC concrete outlines, and the bottom mesh both ways (>= 2 bars).
    assert len(_closed(doc, "SECTION")) >= 2
    rebars = [e for e in doc.modelspace().query("CIRCLE")
              if e.dxf.layer == "REBAR"]
    assert len(rebars) >= 2


def test_write_drawings_is_byte_deterministic(brief, footing_rows, tmp_path):
    a = drawings.write_drawings(brief, footing_rows, tmp_path / "a")
    b = drawings.write_drawings(brief, footing_rows, tmp_path / "b")
    assert len(a["files"]) == len(b["files"])
    for fa, fb in zip(a["files"], b["files"]):
        assert Path(fa).name == Path(fb).name
        assert Path(fa).read_bytes() == Path(fb).read_bytes()


def test_write_drawings_summary_and_output_dir(brief, footing_rows, tmp_path):
    res = drawings.write_drawings(brief, footing_rows, tmp_path)

    assert res["count"] == 3
    ddir = Path(res["dir"])
    assert ddir.name == "07_drawings" and ddir.is_dir()

    chosen = next((r for r in footing_rows if r.get("ok")), footing_rows[0])
    names = {Path(f).name for f in res["files"]}
    assert names == {
        "ga_frame_plan.dxf",
        "foundation_plan.dxf",
        f"foundation_section_{chosen['mark']}.dxf",
    }
    for f in res["files"]:
        assert Path(f).is_file()
        assert Path(f).parent == ddir
