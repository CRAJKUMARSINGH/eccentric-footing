"""Remediation ladder, cover rule and deck patching."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]
                     / "design-projects" / "rajat-villa" / "jinalaya"))
import jinalaya_remediate as rem  # noqa: E402


def test_next_size_moves_up_the_ladder():
    assert rem.next_size(230, 450) == (300, 525)
    assert rem.next_size(230, 300) == (300, 380)


def test_next_size_caps_at_the_top_rung():
    assert rem.next_size(800, 800) == (800, 800)


def test_steel_and_cover_raise_only():
    assert rem.raise_steel(0.37) == 0.8
    assert rem.raise_steel(1.2) == 1.2
    assert rem.raise_cover(25) == 30
    assert rem.raise_cover(45) == 45


def test_parse_and_format_ranges_round_trip():
    assert rem.parse_range("1 TO 3 5 7 TO 9") == [1, 2, 3, 5, 7, 8, 9]
    assert rem.format_ranges([1, 2, 3, 5, 7, 8, 9]) == "1 TO 3 5 7 TO 9"


def test_property_line_splits_on_changed_member():
    deck = "MEMBER PROPERTY CONCRETE\n1 TO 3 PRI 0.230 0.450\n"
    actions = [{"member": 2, "kind": "upsize_column", "to_mm": [300, 525]}]
    text, changed = rem.patch_properties(deck, actions)
    assert changed == 1
    assert "1 PRI 0.230 0.450" in text
    assert "2 PRI 0.300 0.525" in text
    assert "3 PRI 0.230 0.450" in text


def test_cover_line_raised():
    text, count = rem.patch_cover("DESIGN BEAM 1 TO 9 COVER 25\n")
    assert count == 1 and "COVER 30" in text


def test_grid_shift_moves_only_the_outer_ordinate():
    deck = ("JOINT COORDINATES\n1  0.000  0.000  0.000\n2  3.000  0.000  0.000\n"
            "MEMBER INCIDENCES\n")
    text, moved = rem.patch_grid(deck, 0.84)
    assert moved == 1
    assert "3.8400" in text and " 0.0000 " in text


def test_beam_cover_actions_are_planned():
    actions = rem.plan({}, {}, {"7": {"cover_mm": 25.0, "finding": "cover low"}})
    assert actions == [{"member": 7, "kind": "raise_beam_cover",
                        "from_mm": 25.0, "to_mm": 30, "finding": "cover low"}]
