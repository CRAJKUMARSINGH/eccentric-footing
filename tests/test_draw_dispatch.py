"""G3 migration: canonical twin of struds-design-automation/tests/golden/test_dispatch.py."""
from __future__ import annotations

import pytest

from struds.binder.registry import Registry, SheetRecord
from struds.draw.dispatch import DispatchError, Model, render_all
from struds.draw.grid import GridFrame
from struds.draw.detail_junction import JunctionDetail


@pytest.fixture
def model(tmp_path):
    return Model(
        frame=GridFrame.from_axes("AB", "1,2,3"),
        columns=[{"mark": "C1", "grid": "A1", "b": 300, "d": 450,
                  "main_bars": "8-T16", "ties": "T8@150",
                  "bar_marks": [("C-01", 16, 8)], "group": "CG-1"}],
        beams=[], slabs=[], footings=[], bbs=[],
        junction=JunctionDetail("C1", "B1", 300, 450, 450, 25, 750, 16, "CH-1"),
        project="P-1042", rev="R3", approver="A. Singh",
    )


def test_unknown_type_raises(model, tmp_path):
    reg = Registry()
    reg.add(SheetRecord("BOGUS", "ALL", "P-1042", ("A",), "1:100", 0, "R3", ""))
    with pytest.raises(DispatchError):
        render_all(reg, model, tmp_path)


def test_empty_scope_raises(model, tmp_path):
    reg = Registry()
    reg.add(SheetRecord("SLAB_SECTION", "SG-9", "P-1042", ("A",), "1:20", 0, "R3", ""))
    with pytest.raises(DispatchError):
        render_all(reg, model, tmp_path)


def test_render_writes_file(model, tmp_path):
    reg = Registry()
    reg.add(SheetRecord("COL_PLAN", "ALL", "P-1042", ("A", "B"), "1:100", 0, "R3", ""))
    paths = render_all(reg, model, tmp_path)
    assert len(paths) == 1 and paths[0].stat().st_size > 2000
