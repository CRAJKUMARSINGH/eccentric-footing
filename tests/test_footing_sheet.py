#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""A4 eccentric-footing sheet contract tests (one footing per A4, 15 mm margin)."""
from __future__ import annotations
import sys
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import footing_sheet as fs  # noqa: E402


CORNER = {
    "name": "FG1", "pos": "corner", "arrangement": "strap",
    "L": 1.225, "B": 1.600, "D": 1.025,
    "xp": 0.0, "yp": 0.0875,
    "l": 0.230, "b": 0.300,
    "bars_x": {"dia_mm": 12, "count": 18, "spacing_mm": 88},
    "bars_y": {"dia_mm": 12, "count": 14, "spacing_mm": 87},
    "straps": [{"target": "FG4", "dir": "y", "span": 2.85,
                "nt": 4, "sv": 150, "D": 0.65}],
    "ok_all": True, "infeasible": False,
}
INTERIOR = {
    "name": "FG2", "pos": "interior", "arrangement": "concentric",
    "L": 2.200, "B": 2.200, "D": 0.850,
    "xp": 0.0, "yp": 0.0,
    "l": 0.230, "b": 0.450,
    "bars_x": {"dia_mm": 12, "count": 14, "spacing_mm": 150},
    "bars_y": {"dia_mm": 12, "count": 14, "spacing_mm": 150},
    "straps": [],
    "ok_all": True, "infeasible": False,
}
UNISSUED = dict(CORNER, name="FG11", ok_all=False)


@pytest.fixture(scope="module")
def sheet_paths(tmp_path_factory):
    d = tmp_path_factory.mktemp("sheets")
    got = fs.write_footing_sheet(
        CORNER,
        dxf_path=d / "FG1_SHEET.dxf",
        pdf_path=d / "FG1_SHEET.pdf",
    )
    assert got and "dxf" in got and "pdf" in got
    return got


def test_one_footing_one_a4_both_backends(sheet_paths):
    dxf, pdf = sheet_paths["dxf"], sheet_paths["pdf"]
    assert dxf.is_file() and pdf.is_file()
    assert pdf.stat().st_size > 1000


def test_sheet_contents_within_15mm_margin_and_a4(sheet_paths):
    info = fs.verify_sheet_file(sheet_paths["dxf"])
    x0, y0, x1, y1 = info["extents"]
    assert x0 >= fs.MARGIN_MM - fs.FRAME_TOL_MM
    assert y0 >= fs.MARGIN_MM - fs.FRAME_TOL_MM
    assert x1 <= fs.PAGE_W_MM - fs.MARGIN_MM + fs.FRAME_TOL_MM
    assert y1 <= fs.PAGE_H_MM - fs.MARGIN_MM + fs.FRAME_TOL_MM
    # Nothing may cross the page edge either — the sheet IS the page.
    assert x0 >= -fs.FRAME_TOL_MM and y0 >= -fs.FRAME_TOL_MM
    assert x1 <= fs.PAGE_W_MM + fs.FRAME_TOL_MM
    assert y1 <= fs.PAGE_H_MM + fs.FRAME_TOL_MM


def test_interior_concentric_sheet_fits_too(tmp_path):
    got = fs.write_footing_sheet(
        INTERIOR,
        dxf_path=tmp_path / "FG2_SHEET.dxf",
        pdf_path=tmp_path / "FG2_SHEET.pdf")
    assert got
    fs.verify_sheet_file(got["dxf"])


def test_unissued_record_writes_no_sheet(tmp_path):
    assert fs.write_footing_sheet(
        UNISSUED,
        dxf_path=tmp_path / "FG11_SHEET.dxf",
        pdf_path=tmp_path / "FG11_SHEET.pdf") is None
    assert not (tmp_path / "FG11_SHEET.dxf").exists()


def test_margin_frame_is_exactly_15mm_on_297x210():
    assert fs.PAGE_W_MM == 297.0 and fs.PAGE_H_MM == 210.0
    assert fs.FRAME_X0 == fs.FRAME_Y0 == 15.0
    assert fs.FRAME_X1 == 282.0 and fs.FRAME_Y1 == 195.0


def test_layout_error_aborts_write(tmp_path, monkeypatch):
    """A primitive escaping the frame must abort — no partial sheet on disk."""
    real_text = fs._SheetDraw.text

    def leaky(self, s, x, y, h, layer, rotation=0.0):
        real_text(self, s, x + 250.0, y, h, layer, rotation)  # far outside

    monkeypatch.setattr(fs._SheetDraw, "text", leaky)
    with pytest.raises(fs.SheetLayoutError):
        fs.write_footing_sheet(CORNER,
                               dxf_path=tmp_path / "X_SHEET.dxf",
                               pdf_path=tmp_path / "X_SHEET.pdf")
    assert not list(tmp_path.glob("X_SHEET*"))
