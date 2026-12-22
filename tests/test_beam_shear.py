from itertools import islice

import pytest

from beam_shear import parse_error, section_trials


def test_default_trials_are_cumulative():
    assert list(islice(section_trials(230, 450), 5)) == [
        (300, 450), (300, 600), (350, 600), (350, 700), (350, 800)
    ]


def test_independent_projects_do_not_share_trials_or_reduce_width():
    first = section_trials(230, 450)
    assert next(first) == (300, 450)
    assert next(section_trials(400, 500)) == (400, 650)
    assert next(section_trials(230, 500)) == (300, 500)
    assert next(first) == (300, 600)


def test_capacity_message_requires_beam_and_dimensions():
    assert parse_error("Design Shear 316.41 > Maximum Allowable Shear 265.93in Beam B5( 0.230m x 0.450m)") == ("B5", (230, 450))
    with pytest.raises(RuntimeError):
        parse_error("Unidentified shear warning")


# ---------------------------------------------------------------------------
# TrialState — persistent codex position (survives an aborted run)
# ---------------------------------------------------------------------------

from beam_shear import TrialState


def test_trial_state_round_trips_through_disk(tmp_path):
    path = tmp_path / "trials.json"
    state = TrialState()
    assert state.next_trial("B5", (230, 450)) == (300, 450)
    state.dump(path)
    restored = TrialState.load(path)
    assert restored.next_trial("B5", (300, 450)) == (300, 600)
    restored.dump(path)
    assert TrialState.load(path).next_trial("B5", (300, 600)) == (350, 600)


def test_trial_state_corrupt_file_starts_fresh(tmp_path):
    path = tmp_path / "trials.json"
    path.write_text("not json{")
    assert TrialState.load(path).next_trial("B7", (230, 450)) == (300, 450)


def test_trial_state_rejects_external_section_change(tmp_path):
    state = TrialState()
    state.next_trial("B6", (230, 450))            # current now (300, 450)
    with pytest.raises(RuntimeError, match="externally"):
        state.next_trial("B6", (230, 450))       # dialog shows the old section


def test_trial_state_clear_storey_resets_independently(tmp_path):
    state = TrialState()
    state.next_trial("B12", (230, 450))
    state.clear_storey()
    # After a storey boundary the same beam id restarts the codex sequence.
    assert state.next_trial("B12", (230, 450)) == (300, 450)


def test_trial_state_marks_pass_and_blocks_further_trials():
    state = TrialState()
    state.next_trial("B20", (230, 450))
    state.record_pass("B20")
    assert state.is_passed("B20")
    with pytest.raises(RuntimeError, match="already passed"):
        state.next_trial("B20", (300, 450))


def test_trial_state_stops_at_geometry_limits():
    state = TrialState()
    dims = (230, 450)
    with pytest.raises(RuntimeError, match="geometry limits"):
        for _ in range(20):
            dims = state.next_trial("B22", dims)
