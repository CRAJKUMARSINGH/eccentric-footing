import sys
sys.path.insert(0, '.')
from footing_drafting import PadOutline, BarItem, LAYERS, REQUIRED_FIELDS, DXF_VERSION, COVER_MM

# PadOutline checks
p = PadOutline(0.0, 0.0, 2200.0, 2200.0)
assert p.width_mm == 2200.0
assert p.height_mm == 2200.0
assert p.cx == 1100.0
assert p.cy == 1100.0

p2 = PadOutline(100.0, 200.0, 1800.0, 2000.0)
assert p2.width_mm == 1700.0
assert p2.cy == 1100.0

# frozen check
try:
    p.x0 = 99  # type: ignore
    raise AssertionError("Should be frozen")
except Exception as e:
    assert "frozen" in str(e).lower() or "cannot" in str(e).lower(), str(e)

# BarItem checks
b = BarItem("FG1", "X-MESH", "FG1-X1", 10, "STRAIGHT", 11, 180, 2350.0, 1.5)
assert b.group == "FG1"
assert b.member == "X-MESH"
assert b.dia_mm == 10
assert b.weight_kg == 1.5

# HOLD row
h = BarItem("FG4", "HOLD", "FG4-HOLD", 0, "STRAIGHT", 0, 0, 0.0, 0.0)
assert h.member == "HOLD"
assert h.count == 0

# Constants
assert DXF_VERSION == "R2010"
assert COVER_MM == 50.0
assert "FOOT-PAD" in LAYERS
assert "BBS-TABLE" in LAYERS
assert "name" in REQUIRED_FIELDS
assert "ok_all" in REQUIRED_FIELDS

print("ALL CHECKS PASSED")
