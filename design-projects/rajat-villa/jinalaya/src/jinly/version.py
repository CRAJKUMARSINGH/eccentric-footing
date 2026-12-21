"""Revision law — VEN.txt Part B.1.

``0`` is reserved for the submitted (as-found) design; ``1,2,3...`` are strictly
monotonic revisions. Never reuse, never backfill.

Observed deviation (see ``CONVENTIONS.md``): this repo's stem is lower-case
``jinly<N>`` (the short name STRUDS 2009 actually reads/writes), not the
upper-case ``JINLY<N>`` shown in the spec. The matcher is case-insensitive so
both resolve.
"""
from __future__ import annotations

import os
import pathlib
import re

_REV = re.compile(r"jinly(\d+)\.(\w+)$", re.IGNORECASE)


def revisions(root) -> list[int]:
    """Sorted revision numbers present under *root*."""
    seen: set[int] = set()
    for p in pathlib.Path(root).glob("*"):
        m = _REV.fullmatch(p.name)
        if m:
            seen.add(int(m.group(1)))
    return sorted(seen)


def current_rev(root) -> int:
    revs = revisions(root)
    return revs[-1] if revs else -1


def next_rev(root) -> int:
    """Monotonic next revision number."""
    return max(revisions(root), default=0) + 1


def stem(rev: int, root) -> str:
    """Return the ``jinly<N>`` stem, refusing to hand back a frozen revision.

    A revision whose any sidecar is read-only is frozen; raising here is the
    spec's refusal to overwrite ``0`` (VEN.txt Part I ``version.stem``).
    """
    rev = int(rev)
    for p in pathlib.Path(root).glob(f"jinly{rev}.*"):
        if not os.access(p, os.W_OK):
            raise FileExistsError(f"rev {rev} is frozen (read-only): {p.name}")
    return f"jinly{rev}"
