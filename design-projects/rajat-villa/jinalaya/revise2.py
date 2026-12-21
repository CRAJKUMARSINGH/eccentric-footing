"""jinly2.std — practical revision of the jinly1 upsizing + deck hardening.

jinly1 carries the raw ~10-18 % linear growth the assessment screening
produced (0.531 x 0.974 m etc.). Those sizes are not buildable. This pass
writes ``jinly2.std`` from ``jinly1.std`` with:

  * every FAIL-column override rounded UP to the next 25 mm increment
    (site-practical dimensions), never below the jinly1 target;
  * FC / FYMAIN design lists extended to cover members 333-335, which
    jinly0 sends to DESIGN BEAM but leaves without concrete parameters;
  * an unfactored ``LOAD LIST 1 2`` support-reaction print added ahead of
    the combination prints, so footing sizing gets true service reactions.

Versioning follows the Jinalaya norm: submitted = jinly0, revisions =
jinly1, jinly2, ... (STRUDS short name + revision suffix).
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jinalaya as jl  # noqa: E402

BASE = Path(__file__).resolve().parent

ROUND_MM = 25.0          # site dimension increment
FC_TARGET = "245 TO 332"  # jinly0 FC/FYMAIN list tail that stops short


def round_up_m(target_m: float) -> float:
    """Next 25 mm increment at or above the target size, in metres."""
    mm = math.ceil(round(target_m * 1000.0, 6) / ROUND_MM) * ROUND_MM
    return round(mm / 1000.0, 3)


def rounded_overrides() -> dict[int, tuple[float, float]]:
    """jinly1 override targets -> practical rounded (yd, zd) pairs."""
    rev = json.loads((BASE / "jinly1_revision.json").read_text(encoding="utf-8"))
    out: dict[int, tuple[float, float]] = {}
    for mem, d in rev["applied"].items():
        yd, zd = d["now"]
        out[int(mem)] = (round_up_m(yd), round_up_m(zd))
    return out


def harden_deck(text: str) -> tuple[str, list[str]]:
    """Apply the coverage/reaction/canonicalization fixes; return (text, notes)."""
    notes: list[str] = []

    n_inc = text.count("MEMBER INCIDENCES")
    if n_inc:
        text = text.replace("MEMBER INCIDENCES", "MEMBER INCIDENCE")
        notes.append("'MEMBER INCIDENCES' -> 'MEMBER INCIDENCE' "
                     f"({n_inc} header(s)): the STRUDS STAAD translator "
                     f"IGNORES the plural header (jinly0.err line 53), which "
                     f"leaves the model with zero members and cascades into "
                     f"every 'Beam # not found' failure")

    n_fl = len(re.findall(r"^FLOOR$", text, re.M))
    if n_fl:
        text = re.sub(r"^FLOOR$", "FLOOR GROUP", text, flags=re.M)
        notes.append(f"group header 'FLOOR' -> 'FLOOR GROUP' ({n_fl}x): "
                     "canonical STAAD floor-group syntax; the bare 'FLOOR' "
                     "form left all six group definitions ignored")

    n_cb = len(re.findall(r"^LOAD COMB (\d+)", text, re.M))
    if n_cb:
        text = re.sub(r"^LOAD COMB (\d+)", r"LOAD COMBINATION \1", text,
                      flags=re.M)
        notes.append(f"'LOAD COMB' -> 'LOAD COMBINATION' ({n_cb}x): "
                     "canonical combination keyword for the importer")

    n_fc = text.count(FC_TARGET)
    if n_fc:
        text = text.replace(FC_TARGET, "245 TO 335")
        notes.append(f"FC/FYMAIN design lists extended 245 TO 332 -> "
                     f"245 TO 335 ({n_fc} statements): members 333-335 now "
                     f"carry concrete/steel parameters")

    if not re.search(r"LOAD LIST\s+1\s+2\s*\n\s*PRINT SUPPORT REACTION",
                     text, re.I):
        anchor = "PERFORM ANALYSIS"
        add = ("LOAD LIST 1 2\nPRINT SUPPORT REACTION ALL\nCHANGE\n")
        text = text.replace(anchor, anchor + "\n" + add, 1)
        notes.append("unfactored LOAD LIST 1 2 support-reaction print added "
                     "before the combination prints (service reactions for "
                     "footing sizing)")
    return text, notes


def build(version: int = 2, src_version: int = 1) -> dict:
    overrides = rounded_overrides()
    src = jl.paths(src_version, "std")
    dst = jl.paths(version, "std")
    report = jl.revise_std(src, dst, overrides,
                           note="practical 25 mm-rounded FAIL-column sizes")
    text, notes = harden_deck(dst.read_text(encoding="utf-8",
                                            errors="replace"))
    dst.write_text(text, encoding="utf-8")
    report.update({
        "version": version,
        "src": str(src),
        "dst": str(dst),
        "rounded": {str(m): list(v) for m, v in overrides.items()},
        "hardening_notes": notes,
        "generated": datetime.now().isoformat(timespec="seconds"),
    })
    (BASE / f"jinly{version}_revision.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    return report


def main(argv=None) -> int:
    build()
    rev = json.loads((BASE / "jinly2_revision.json").read_text(encoding="utf-8"))
    print(f"jinly2.std written from {Path(rev['src']).name}")
    for m, d in sorted(rev["applied"].items(), key=lambda kv: int(kv[0])):
        now = rev["rounded"][m]
        print(f"  member {m}: {d['was']} -> {now} (rounded from {d['now']})")
    for n in rev["hardening_notes"]:
        print(f"  + {n}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
