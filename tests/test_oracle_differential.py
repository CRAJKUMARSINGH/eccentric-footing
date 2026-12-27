"""Differential: the quarantined oracle against the shared solver.

Scoped to the pressure field. The oracle is a pressure model — it has no
self-weight, no section checks, and applies the generator's 0.67 hook factor.
Those three are register entries in docs/audit/oracle_divergence.md, not
tolerances.

Tolerances cite docs/TOLERANCE.md. 1 % here rather than 0.5 kPa because the
oracle works in metres and rounds internally.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from struds.components import contact
from tests.oracles import two_column as oracle

REL = 0.01  # TOLERANCE.md §2


def _uniaxial():
    """Yield (L_mm, B_mm, P_kN, M_kNm) with M = P * e, e <= 0.45 L."""
    for L in (600.0, 1000.0, 1600.0, 2000.0):
        for B in (600.0, 1200.0, 2000.0):
            for P in (200.0, 800.0, 2000.0):
                for frac in (0.0, 0.1, 0.3, 0.45):
                    e_m = frac * L / 1000.0
                    yield L, B, P, P * e_m


def _pair(L_mm: float, B_mm: float, P: float, M: float):
    """Oracle output and model output for the same resultant."""
    L_m, B_m = L_mm / 1000.0, B_mm / 1000.0
    e_m = M / P
    if e_m >= L_m / 2.0:
        return None
    centre = L_m / 2.0
    # p2 is a token positive load at the centre so it shifts the resultant by
    # ~1e-6 — far inside the 1 % band — while satisfying the oracle's
    # strictly-positive-load contract.
    p2 = P * 1e-6
    x1 = max(centre - e_m - 1e-6, 1e-6)  # keep x1 strictly left of centre
    out = oracle.combined(L_m, B_m, x1, centre, P, p2, 250.0, 0.0)
    return out, contact.build_pressure(P, e_m, 0.0, L_m, B_m), L_m


@pytest.mark.parametrize("case", list(_uniaxial()))
def test_peak_pressure_agrees(case):
    pair = _pair(*case)
    if pair is None:
        return
    out, model, _ = pair
    assert model.status == "ok"  # TOLERANCE.md §7
    peak = max(p[1] for p in out["pressure_profile"])
    assert peak == pytest.approx(model.q_max, rel=REL)  # §2


@pytest.mark.parametrize("case", list(_uniaxial()))
def test_contact_length_agrees(case):
    pair = _pair(*case)
    if pair is None:
        return
    out, model, L_m = pair
    assert out["loads"]["Contact length m"] == pytest.approx(
        model.area_ratio * L_m, rel=REL)  # §2


def test_development_divergence_is_registered():
    doc = Path(__file__).parents[1] / "docs/audit/oracle_divergence.md"
    assert "hook factor" in doc.read_text(encoding="utf-8")
