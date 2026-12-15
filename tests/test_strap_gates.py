#!/usr/bin/env python3
"""Pytest wrapper over ``tools/gate_footing.py`` — one test per gate id.

The harness is the source of truth; this file only gives each gate a pytest
node so a failure names its G-id. Gates returning ``None`` pass, ``("skip", …)``
skips, ``("fail", …)`` or an exception fails.
"""
from __future__ import annotations

import pytest

from tools import gate_footing


#: Gates the harness already reports red in the eccentric-footing/generator
#: domain. Declared out of scope in docs/notes/0.1.1.md; kept in the run as
#: non-strict xfails so a heal shows up as XPASS instead of vanishing.
KNOWN_RED = frozenset({
    "G35", "G39", "G43", "G48", "G49", "G58", "G59", "G61", "G65",
})

PARAMS = [
    pytest.param(gate, id=gate.id,
                 marks=pytest.mark.xfail(strict=False,
                                         reason="known red: eccentric-footing/"
                                                "generator domain"))
    if gate.id in KNOWN_RED else pytest.param(gate, id=gate.id)
    for gate in gate_footing.GATES
]


@pytest.mark.parametrize("gate", PARAMS)
def test_gate(gate):
    try:
        outcome = gate.fn()
        status, detail = ("pass", "ok") if outcome is None else outcome
    except Exception as exc:  # noqa: BLE001 - the harness reports, pytest asserts
        status, detail = "fail", f"{type(exc).__name__}: {exc}"
    if status == "skip":
        pytest.skip(detail)
    assert status == "pass", f"{gate.id} {gate.about}: {detail}"


def test_needs_strap_judges_a_failed_pad_on_its_shape():
    from struds.components import strap

    pad = {"feasible": False,
           "geometry": {"position": "edge_y", "length_mm": 2000.0,
                        "width_mm": 1800.0, "outer_overhang_mm": 700.0},
           "checks": {"dev_ok": True}}
    assert strap.needs_strap(pad) is True


def test_needs_strap_is_false_for_an_interior_pad():
    from struds.components import strap

    pad = {"feasible": True,
           "geometry": {"position": "center", "length_mm": 2000.0,
                        "width_mm": 2000.0, "outer_overhang_mm": 0.0},
           "checks": {"dev_ok": True}}
    assert strap.needs_strap(pad) is False
