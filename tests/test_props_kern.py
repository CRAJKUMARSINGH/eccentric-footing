"""Property tests for the kern (middle-third) predicate. Cites TOLERANCE.md §5."""
from __future__ import annotations

import pytest

from struds.api import kern_ok


@pytest.mark.parametrize("ex", [0.0, 0.1, 1.0 / 3.0])
def test_inside_or_on_the_kern_boundary_is_ok(ex):
    # §5 ratios: boundary comparisons are exact, tolerance 1e-9.
    assert kern_ok(2.0, 2.0, ex, 0.0)


@pytest.mark.parametrize("ex", [1.0 / 3.0 + 0.01, 0.5, 1.0])
def test_outside_the_kern_is_rejected(ex):
    assert not kern_ok(2.0, 2.0, ex, 0.0)


def test_kern_uses_the_respective_side():
    # A long pad tolerates more eccentricity along its length than its width.
    assert kern_ok(6.0, 1.0, 0.9, 0.0)
    assert not kern_ok(6.0, 1.0, 0.0, 0.9)
    assert not kern_ok(1.0, 6.0, 0.9, 0.0)


def test_negative_eccentricity_uses_magnitude():
    assert kern_ok(2.0, 2.0, -1.0 / 3.0, 0.0)      # §5 ratios
    assert not kern_ok(2.0, 2.0, -(1.0 / 3.0 + 0.01), 0.0)
