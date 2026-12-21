"""deck_gate tests — calibrated to the real STRUDS export dialect.

The gate must accept what strudwin.exe actually writes: plural keywords
(``MEMBER INCIDENCES``, ``JOINT COORDINATES``), ``-``-continued design id
lists, ``MEMBER PROPERTIES INDIAN`` with ``YD``/``ZD``, absent ``LOAD LIST``,
non-contiguous joint ids, and repeated property lines (last wins -> WARN).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "design-projects/rajat-villa/jinalaya"))

import deck_gate  # noqa: E402


def _write(tmp_path: Path, body: str, header: str | None = None) -> Path:
    deck = tmp_path / "t.std"
    head = header if header is not None else "STAAD SPACE T"
    deck.write_text(f"{head}\nUNIT METER KN\n{body}", encoding="utf-8")
    return deck


GOOD_BODY = """JOINT COORDINATES
1  0.0 0.0 0.0
2  4.0 0.0 0.0
3  0.0 3.0 0.0
4  4.0 3.0 0.0
MEMBER INCIDENCES
1 1 2
2 1 3
3 3 4
4 2 4
MEMBER PROPERTIES INDIAN
1 2 3 4  0.230 0.450 0.230 0.450  YD 0.230 ZD 0.450
SUPPORTS
1 2  FIXED
LOAD 1 DL
LOAD 2 LL
PERFORM ANALYSIS
FINISH
"""


def _errors(findings):
    return [f for f in findings if f.severity == "ERROR"]


def test_expand_to_ranges():
    assert deck_gate.expand("1 TO 3 8") == [1, 2, 3, 8]
    assert deck_gate.expand("5") == [5]
    assert deck_gate.expand("1 TO 2 5 TO 6") == [1, 2, 5, 6]


def test_good_deck_has_no_errors(tmp_path):
    findings = deck_gate.gate(_write(tmp_path, GOOD_BODY))
    assert _errors(findings) == []


def test_missing_finish_is_error(tmp_path):
    findings = deck_gate.gate(_write(tmp_path, GOOD_BODY.replace("FINISH\n", "")))
    codes = {f.code for f in _errors(findings)}
    assert "no-terminator" in codes


def test_support_at_nonzero_y_rejected(tmp_path):
    body = GOOD_BODY.replace("1  0.0 0.0 0.0", "1  0.0 0.6 0.0")
    findings = deck_gate.gate(_write(tmp_path, body))
    assert any(f.code == "support-y-nonzero" for f in _errors(findings))


def test_dangling_member_joint_rejected(tmp_path):
    body = GOOD_BODY.replace("4 2 4", "4 2 99")
    findings = deck_gate.gate(_write(tmp_path, body))
    assert any(f.code == "member-dangling" for f in _errors(findings))


def test_kns_unit_warns(tmp_path):
    deck = _write(tmp_path, GOOD_BODY, header="STAAD SPACE T")
    deck.write_text(deck.read_text().replace("UNIT METER KN", "UNIT KNS METER"),
                    encoding="utf-8")
    findings = deck_gate.gate(deck)
    assert any(f.code == "unit-kns" and f.severity == "WARN" for f in findings)
    assert not any(f.code == "unit-kns" for f in _errors(findings))


def test_over_width_line_warns(tmp_path):
    body = GOOD_BODY.replace("1 1 2", "1 1 2 " + "X" * 85)
    findings = deck_gate.gate(_write(tmp_path, body))
    assert any(f.code == "over-width" and f.severity == "WARN"
               for f in findings)
    assert not any(f.code == "over-width" for f in _errors(findings))


def test_dash_continuation_in_design_block(tmp_path):
    body = GOOD_BODY + "DESIGN BEAM -\n1 TO 2 -\n3 4\nDESIGN COLUMN\n5\n"
    # member 5 doesn't exist -> design-not-a-member ERROR, but the '-' join
    # must not corrupt the parse
    findings = deck_gate.gate(_write(tmp_path, body))
    codes = {f.code for f in findings}
    assert "member-malformed" not in codes


def test_duplicate_member_property_is_warn_not_error(tmp_path):
    body = GOOD_BODY + ("MEMBER PROPERTIES INDIAN\n"
                        "1  YD 0.230 ZD 0.450\n")
    findings = deck_gate.gate(_write(tmp_path, body))
    warns = [f for f in findings if f.severity == "WARN"]
    assert any(f.code == "member-prop-duplicate" for f in warns)
    assert _errors(findings) == []


def test_real_jinly_decks_pass_if_present():
    for name in ("jinly2s.std", "jinly3s.std", "jinly0s.std"):
        deck = ROOT / "design-projects/rajat-villa/jinalaya" / name
        if not deck.exists():
            pytest.skip(f"{name} not present")
        findings = deck_gate.gate(deck)
        assert _errors(findings) == [], \
            f"gate errors on {name}: {[f.msg for f in _errors(findings)]}"
