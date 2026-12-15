"""Wording for findings.

Checks decide; this module describes. Nothing here imports ``checks``, so a
formatter can be tested and reused without building a ``Finding``, and the
import direction stays one-way: checks -> messages.

``FORMATTERS`` is keyed by code. A catalogue entry with ``note=True`` must
appear in it; ``tests/test_codes.py`` holds that closed.
"""
from __future__ import annotations

from collections.abc import Callable

#: Substring marking an allowance that has run past the footing edge. Kept as a
#: constant because the render and the tests both name it, not because any code
#: compares findings against it.
PAST_EDGE = "edge exceeded"


def past_edge(edge: float, allow: float) -> str:
    """Note for an allowance past ``edge``, appended to the finding message."""
    return f"; {PAST_EDGE} {edge:.0f} at allowance {allow:.0f}, unbounded"


#: Code -> formatter. Each takes the finding's ``meta`` as keywords.
FORMATTERS: dict[str, Callable[..., str]] = {}


def note_for(finding) -> str:
    """The note for ``finding``, or ``""`` when its code has no formatter."""
    fn = FORMATTERS.get(finding.code)
    return fn(**finding.meta) if fn else ""
