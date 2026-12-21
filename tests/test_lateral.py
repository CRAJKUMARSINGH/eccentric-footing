"""Phase C (TASK-01) — IS 1893 seismic + IS 875-3 wind lateral-load blocks.

Checks the statement syntax, the case numbering and the deterministic,
INPUT-WIDTH-safe formatting of ``design-projects/rajat-villa/jinalaya/seismic.py`` and
``design-projects/rajat-villa/jinalaya/wind.py``.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JIN = ROOT / "design-projects/rajat-villa/jinalaya"
for p in (str(JIN), str(ROOT)):
    if p not in sys.path:
        sys.path.insert(0, p)

import seismic
import wind


def _max_line(text: str) -> int:
    return max((len(ln) for ln in text.splitlines()), default=0)


def test_seismic_define_has_zone_rf_and_importance():
    block = seismic.seismic_define()
    assert "DEFINE 1893 LOAD" in block
    assert "ZONE 0.16" in block
    assert "RF 5.0" in block
    assert "I 1.2" in block


def test_seismic_combinations_span_7_to_14():
    combos = seismic.seismic_combinations()
    assert "LOAD COMBINATION 7" in combos
    assert "LOAD COMBINATION 14" in combos


def test_seismic_block_is_deterministic_and_within_width():
    block = seismic.seismic_block()
    assert block == seismic.seismic_block()
    assert _max_line(block) <= 79


def test_wind_define_is_bracketed():
    block = wind.wind_define()
    assert "DEFINE WIND LOAD" in block
    assert "END DEFINE WIND LOAD" in block


def test_wind_block_is_deterministic_and_within_width():
    block = wind.wind_block()
    assert block == wind.wind_block()
    assert _max_line(block) <= 79
