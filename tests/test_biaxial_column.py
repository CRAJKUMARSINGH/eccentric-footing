"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_biaxial.py.

IS 456 Cl 39.6 biaxial column check — three representative cases.
"""
from __future__ import annotations

import math
import pytest

from struds.design.biaxial_column import (
    check_biaxial_column, puz_capacity, alpha_n, steel_for_bars, BiaxialInputError
)


# ── helpers ───────────────────────────────────────────────────────────────────
def asc(n, dia):
    return steel_for_bars(n, dia)


# ── Case 1: lightly-loaded corner column (should PASS with margin) ────────────
def test_corner_column_pass():
    """C1/C8 — 230×300 mm, 6-T12, Pu=604 kN, small biaxial moment."""
    r = check_biaxial_column(
        Pu_kN=604.0, Mux_kNm=3.4, Muy_kNm=5.5,
        b_mm=230, h_mm=300, Asc_mm2=asc(6, 12),
        fck=25.0, fy=415.0, cover_mm=40, bar_dia=12,
    )
    assert r["ok"], f"corner col should PASS but lhs={r['lhs']:.4f}"
    assert r["margin"] > 0.01, "should have positive margin"
    assert r["Puz_kN"] > r["Pu_kN"]
    assert 1.0 <= r["alpha_n"] <= 2.0


# ── Case 2: heavily-loaded edge column with large moment (may FAIL) ───────────
def test_edge_column_heavy_moment():
    """C4/C6 — 300×525 mm, 14-T16, Pu=1985 kN, My=36.5 kN·m — check runs."""
    Asc = asc(14, 16)
    r = check_biaxial_column(
        Pu_kN=1985.0, Mux_kNm=3.2, Muy_kNm=36.5,
        b_mm=300, h_mm=525, Asc_mm2=Asc,
        fck=25.0, fy=415.0, cover_mm=40, bar_dia=16,
    )
    assert "ok" in r
    assert "lhs" in r
    assert r["lhs"] >= 0.0
    assert r["Puz_kN"] > 0
    assert r["Mux1_kNm"] > 0
    assert r["Muy1_kNm"] > 0


# ── Case 3: pure axial, zero moments (should PASS with full margin) ───────────
def test_pure_axial_pass():
    """Zero biaxial moment → lhs = 0, margin = 1.0."""
    r = check_biaxial_column(
        Pu_kN=500.0, Mux_kNm=0.0, Muy_kNm=0.0,
        b_mm=300, h_mm=450, Asc_mm2=asc(8, 16),
        fck=25.0, fy=415.0, cover_mm=40, bar_dia=16,
    )
    assert r["ok"]
    assert r["lhs"] == pytest.approx(0.0, abs=1e-9)
    assert r["margin"] == pytest.approx(1.0, abs=1e-9)


# ── Error cases ───────────────────────────────────────────────────────────────
def test_pu_exceeds_puz_raises():
    """Pu > Puz must raise BiaxialInputError."""
    Puz = puz_capacity(230, 300, asc(6, 12), fck=25.0, fy=415.0)
    with pytest.raises(BiaxialInputError, match="Puz"):
        check_biaxial_column(
            Pu_kN=Puz + 100, Mux_kNm=0.0, Muy_kNm=0.0,
            b_mm=230, h_mm=300, Asc_mm2=asc(6, 12),
        )


def test_alpha_n_clamped():
    """alpha_n must stay in [1.0, 2.0] regardless of Pu/Puz."""
    assert alpha_n(0.0, 100.0) == pytest.approx(1.0)   # lower clamp
    assert alpha_n(99.0, 100.0) == pytest.approx(2.0)  # upper clamp
    mid = alpha_n(50.0, 100.0)
    assert 1.0 <= mid <= 2.0
