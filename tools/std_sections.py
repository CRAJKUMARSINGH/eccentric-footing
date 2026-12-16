"""Readers for STAAD `.std` exports. No desktop imports, so they test anywhere."""
from __future__ import annotations

import hashlib
import os
import re

SECTION_LABEL = re.compile(r"^\s*(?:MEMBER\s+PROPERTY|CONSTANTS)\b(.*)$", re.IGNORECASE)
#: A section token, tolerant of the separators and case STRUDS may normalise to.
SECTION_TOKEN = re.compile(r"\b([BC])[\s\-_]?(\d{3,4})[\sXx*by]+(\d{3,4})\b")


def shape(label):
    """(letter, w, h) for a section label or an existing match tuple.

    Accepts both because `findall` yields tuples while callers hold strings, and
    conflating the two silently produces a shape of `('B230x450',)`.
    """
    if isinstance(label, tuple):
        return label if len(label) == 3 else None
    if not isinstance(label, str):
        return None
    match = SECTION_TOKEN.search(label.upper().replace("×", "x"))
    return (match.group(1), match.group(2), match.group(3)) if match else None


def sections_in_std(path):
    """Section shapes present in a STAAD export.

    Reads MEMBER PROPERTY and CONSTANTS blocks only — labels also appear in
    design output and comments, so a whole-file grep over-reports.

    Shapes rather than labels: STRUDS normalises what it stores, so the label
    that goes in is not the label that comes out. Shape survives that; the
    literal does not.
    """
    found = set()
    if not path or not os.path.isfile(path):
        return found
    in_block = False
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            match = SECTION_LABEL.match(line)
            if match:
                in_block = True
                found.update(shape(token) for token in SECTION_TOKEN.findall(match.group(1)))
                continue
            if in_block:
                if not line.strip() or line.lstrip().startswith("*"):
                    in_block = False
                    continue
                found.update(shape(token) for token in SECTION_TOKEN.findall(line))
    return {item for item in found if item}


PROPERTY_DIMS = re.compile(r"\bYD\s+([-\d.]+)\s+ZD\s+([-\d.]+)", re.IGNORECASE)


def dims_in_std(path):
    """(minor, major) section dims in mm from 'PRI YD <> ZD <>' exports.

    STRUDS' STAAD export writes member properties as dimensions
    ('PRI YD 0.450 ZD 0.230'), not section labels, so sections_in_std sees
    nothing. This is the dimension-side view of the same evidence.
    """
    dims = set()
    if not path or not os.path.isfile(path):
        return dims
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            for match in PROPERTY_DIMS.finditer(line):
                try:
                    a = float(match.group(1)) * 1000
                    b = float(match.group(2)) * 1000
                except ValueError:
                    continue
                dims.add((int(round(min(a, b))), int(round(max(a, b)))))
    return dims


def snapshot(directory, suffix=".std"):
    """mtime map of every matching file, for detecting what an export created."""
    taken = {}
    for name in os.listdir(directory) if os.path.isdir(directory) else ():
        if not name.lower().endswith(suffix):
            continue
        path = os.path.join(directory, name)
        try:
            taken[path] = os.path.getmtime(path)
        except OSError:
            continue
    return taken


def discover(directory, before, suffix=".std", exclude=()):
    """Newest file matching `suffix` that is new or newer than the snapshot.

    The fallback for an export that does not prompt: rather than guess where
    STRUDS wrote, find what it wrote. `exclude` drops the working model so a
    verification artefact is preferred when both changed.
    """
    best = None
    best_time = 0.0
    current = snapshot(directory, suffix)
    for path, stamp in current.items():
        if path in exclude:
            continue
        previous = before.get(path)
        if previous is None or previous < stamp:
            if stamp > best_time:
                best, best_time = path, stamp
    return best


def advanced(before, path):
    """True when `path` exists and is newer than its snapshot entry, or is new.

    The companion to `discover` for the file `discover` excludes: an export that
    overwrites in place creates nothing new, so the mtime is the only evidence.
    """
    if not path or not os.path.isfile(path):
        return False
    previous = before.get(path)
    return previous is None or os.path.getmtime(path) > previous


def digest(path):
    """SHA-256 of a file, for proving what was on disk at a point in time."""
    sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


if __name__ == "__main__":
    raise SystemExit(__doc__)
