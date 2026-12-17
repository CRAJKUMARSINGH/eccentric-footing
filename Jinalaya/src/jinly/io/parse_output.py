"""Ingest STAAD .anl / .out into IR check blocks (ven.txt Step 3 §2).

Tolerant reader: fails loud on format drift, never returns an empty list
where a section should exist.
"""
from __future__ import annotations

import math
import re

ENCODING = "latin-1"


class FormatDrift(RuntimeError):
    pass


SEC = {
    "force": re.compile(r"^\s*MEMBER\s+FORCE"),
    "disp":  re.compile(r"^\s*JOINT\s+DISPLACEMENT"),
    "react": re.compile(r"^\s*SUPPORT\s+REACTION"),
    "beam":  re.compile(r"^\s*BEAM\s+NO\.\s+(\d+)"),
    "col":   re.compile(r"^\s*COLUMN\s+NO\.\s+(\d+)"),
}
COMBO  = re.compile(r"^\s*LOAD\s+(?:COMB|COMBINATION)\s+(\d+)")
FAIL   = re.compile(r"Section fails while designing section:\s*([\d.]+)\s*mm", re.I)
TOP    = re.compile(r"TOP\s*:\s*(.+)")
BOT    = re.compile(r"BOTTOM\s*:\s*(.+)")
ROW    = re.compile(r"^\s*(\d+)\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*$")


def parse(path: str) -> dict:
    """Return check blocks keyed by section type.

    Raises ``FormatDrift`` if the mandatory sections never appear.
    """
    out: dict = {
        "warnings": [],
        "forces":   {},
        "disp":     {},
        "react":    {},
        "beam_bars": {},
        "col_bars":  {},
    }
    combo: int | None = None
    member: int | None = None
    cur: str | None = None
    seen: set[str] = set()

    for ln, line in enumerate(open(path, encoding=ENCODING), 1):
        if m := COMBO.match(line):
            combo = int(m.group(1))
            continue

        for k, rx in SEC.items():
            if rx.search(line):
                seen.add(k)
                cur = k
                break

        if m := FAIL.search(line):
            out["warnings"].append({"line": ln, "kind": "SECTION_FAIL",
                                    "raw": line.strip()})

        if m := SEC["beam"].search(line):
            member = int(m.group(1)); cur = "beam"; continue
        if m := SEC["col"].search(line):
            member = int(m.group(1)); cur = "col"; continue

        if m := ROW.match(line):
            j = int(m.group(1))
            vals = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
            if cur == "disp":
                out["disp"].setdefault(j, {}).setdefault(combo, vals)
            elif cur == "react":
                out["react"].setdefault(j, {}).setdefault(combo, vals)
            elif cur == "force" and member is not None:
                out["forces"].setdefault(member, {}).setdefault(combo, []).append(vals)

        if cur == "beam" and member is not None:
            if t := TOP.search(line):
                out["beam_bars"].setdefault(member, {})["top"] = t.group(1).strip()
            if b := BOT.search(line):
                out["beam_bars"].setdefault(member, {})["bottom"] = b.group(1).strip()
        elif cur == "col" and member is not None:
            if t := TOP.search(line):
                out["col_bars"].setdefault(member, {})["main"] = t.group(1).strip()

    for k in ("force", "disp", "react", "beam"):
        if k not in seen:
            raise FormatDrift(
                f"section '{k}' never appeared — output truncated or format changed"
            )
    return out


def drift(disp: dict, levels: list[float],
          joint_level: dict[int, float] | None = None,
          tol: float = 1e-4) -> list[dict]:
    """Storey drift ratio per adjacent level pair, worst combo.

    ``joint_level`` maps joint-id → storey Y (metres) so pairs are taken
    between joints on adjacent levels, not across the whole flat joint set.
    When omitted every joint is treated as the same column, which is a
    conservative over-count but still correct for a single-column building
    or for first-pass screening.
    """
    out = []
    jl = joint_level or {}

    for i, (lo, hi) in enumerate(zip(levels, levels[1:])):
        h = hi - lo
        if h < tol:
            continue
        worst, wcombo = 0.0, None

        # joints on the lower and upper storey
        lo_joints = {j for j, y in jl.items() if abs(y - lo) < tol} if jl \
            else set(disp)
        hi_joints = {j for j, y in jl.items() if abs(y - hi) < tol} if jl \
            else set(disp)

        for j_lo in lo_joints:
            if j_lo not in disp:
                continue
            for combo, (dx_lo, _, dz_lo) in disp[j_lo].items():
                for j_hi in hi_joints:
                    if j_hi not in disp or combo not in disp[j_hi]:
                        continue
                    dx_hi, _, dz_hi = disp[j_hi][combo]
                    r = math.hypot(dx_hi - dx_lo, dz_hi - dz_lo) / h
                    if r > worst:
                        worst, wcombo = r, combo

        out.append({
            "storey": i, "lo": lo, "hi": hi, "height": h,
            "drift": round(worst * h, 6),
            "ratio": round(worst, 6),
            "combo": wcombo,
            "ok":  worst <= 0.004,          # IS 1893:2016 Cl 7.11.1 (RC)
        })
    return out
