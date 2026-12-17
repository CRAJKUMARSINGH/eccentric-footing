"""Monotonic RAJT revision stems; rev 0 is frozen and never overwritten."""
from __future__ import annotations

import re
from pathlib import Path

_STEM = re.compile(r"RAJT(\d+)\.[\w]+")


def next_rev(root: Path) -> int:
    seen = [int(m.group(1)) for p in Path(root).glob("RAJT*.*")
            if (m := _STEM.fullmatch(p.name))]
    return max(seen, default=0) + 1


def stem(rev: int, root: Path) -> str:
    if rev == 0:
        for p in Path(root).glob("RAJT0.*"):
            if not p.is_file():
                continue
            try:
                ro = not (p.stat().st_mode & 0o200)
            except OSError:
                ro = False
            if ro:
                raise FileExistsError(f"rev 0 frozen: {p}")
        return "RAJT0"
    return f"RAJT{rev}"
