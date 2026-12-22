"""Column codex decision tests — pure logic, no GUI."""
from column_resize import MAX_DEPTH_MM, MAX_WIDTH_MM, decide


def test_over_ceiling_steel_resizes_via_shared_trial_order():
    # RAJAT 230x300 group at 4.0093%: resize, never raise the ceiling.
    assert decide("230", "300", "4", "4.0093") == ("resize", (300, 300))


def test_software_target_below_ceiling_raises_limit_for_one_group():
    assert decide("230", "350", "2", "2.06057") == ("set_ceiling", 4.0)


def test_limit_above_ceiling_stops():
    assert decide("300", "450", "5", "2.0")[0] == "stop"


def test_missing_actual_steel_stops():
    assert decide("300", "450", "4", "0")[0] == "stop"
    assert decide("300", "450", "4", "")[0] == "stop"


def test_trial_exhaustion_escalates_at_geometry_limits():
    action, payload = decide("350", "750", "4", "5")
    assert action == "escalate"
    assert payload[0] > MAX_WIDTH_MM or payload[1] > MAX_DEPTH_MM


def test_within_ceiling_and_at_ceiling_limit_stops_cleanly():
    assert decide("300", "450", "4", "3.2")[0] == "stop"
