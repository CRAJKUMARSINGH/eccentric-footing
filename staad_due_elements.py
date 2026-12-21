#!/usr/bin/env python3
"""LIST step — components StrudWin does not cover, so STAAD must design them.

StrudWin 2009 does preliminary frame design (columns, beams, slabs, footings).
Everything else is out of its scope and must go to STAAD: lift, stairs, shear
walls, lintels, sunshades, plinth beams. This module turns that knowledge into
a machine-readable due list plus a Markdown work order, so the step is
generated instead of remembered.

Usage:
    python staad_due_elements.py build --auto -o output/runs/<id>
    python staad_due_elements.py build --register design-projects/rajat-villa/output/components.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

# kind -> (covered_by, design_module, staad_generator, note)
COVERAGE = {
    "column": ("strudwin", None, None, "frame member — StrudWin RCC design"),
    "beam": ("strudwin", None, None, "frame member — StrudWin RCC design"),
    "slab": ("strudwin", None, "slab", "floor panel — StrudWin / slab generator"),
    "footing": ("strudwin", "eccentric_footing", None, "StrudWin footing schedule"),
    "lift": ("staad", "lift_design", "lift-core", "lift shaft walls + pit"),
    "stair": ("staad", "staircase_design", "stair", "dog-legged flight"),
    "shear_wall": ("staad", "shear_wall_design", "shear-wall", "RCC shear wall"),
    "lintel": ("staad", "lintel_design", "lintel", "beam over an opening"),
    "sunshade": ("staad", "sunshade_design", "sunshade", "cantilever chhajja"),
    "plinth_beam": ("staad", "plinth_beam_design", "plinth-beam", "tie beam"),
}

KEYWORDS = {
    "lift": ("lift", "shaft", "elevator"),
    "stair": ("stair", "staircase", "flight", "riser", "tread"),
    "shear_wall": ("shear wall", "shear-wall", "sw1", "sw-1", "core wall"),
    "lintel": ("lintel", "opening", "door head", "window head"),
    "sunshade": ("sunshade", "chhajja", "chajja", "projection"),
    "plinth_beam": ("plinth beam", "plinth-beam", "tie beam", "pb1", "pb-1"),
}


def infer_kinds(text: str) -> list[str]:
    """Kinds mentioned in free text (intake notes, drawing OCR, statements)."""
    low = text.casefold()
    return sorted({kind for kind, words in KEYWORDS.items()
                   if any(word in low for word in words)})


def _register_kinds(path: Path) -> list[str]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = {str(item.get("kind", "")).casefold().replace(" ", "_")
           for item in data.get("components", [])}
    return sorted(kind for kind in raw if kind in COVERAGE)


def build(kinds: list[str], run_id: str, source: str) -> dict:
    due, blocked = [], []
    for kind in sorted(set(kinds)):
        covered_by, module, generator, note = COVERAGE.get(
            kind, ("unknown", None, None, "not in the coverage table"))
        row = {"kind": kind, "covered_by": covered_by, "design_module": module,
               "staad_generator": generator, "note": note}
        if covered_by == "staad":
            due.append(row)
            if module and not (Path(__file__).parent / f"{module}.py").exists():
                blocked.append(kind)
    return {
        "run_id": run_id,
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": source,
        "due": due,
        "blocked": blocked,
        "covered_by_strudwin": [k for k in sorted(set(kinds))
                                if COVERAGE.get(k, ("",))[0] == "strudwin"],
    }


def to_markdown(result: dict) -> str:
    lines = [
        f"# STAAD due elements — run {result['run_id']}",
        "",
        f"Generated {result['generated']} from {result['source']}.",
        "",
        "| Component | Design module | STAAD generator | Note |",
        "|---|---|---|---|",
    ]
    for row in result["due"]:
        lines.append(f"| {row['kind']} | `{row['design_module']}` | "
                     f"`{row['staad_generator']}` | {row['note']} |")
    if not result["due"]:
        lines.append("| — | — | — | nothing due |")
    if result["blocked"]:
        lines += ["", "## Blocked (no design module in this tree)", ""]
        lines += [f"- {kind}" for kind in result["blocked"]]
    return "\n".join(lines) + "\n"


def write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        handle.write(payload)
        temporary = Path(handle.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["build"])
    ap.add_argument("-o", "--outdir", type=Path, default=Path("output/staad_due"))
    ap.add_argument("--register", type=Path, default=None,
                    help="component register JSON to read kinds from")
    ap.add_argument("--auto", action="store_true",
                    help="infer kinds from design-projects/rajat-villa/input/project_basis.json + STATE.md")
    ap.add_argument("--run-id", default=None)
    args = ap.parse_args(argv)

    kinds: list[str] = []
    sources: list[str] = []
    if args.register:
        kinds += _register_kinds(args.register)
        sources.append(str(args.register))
    if args.auto:
        for probe in (Path("design-projects/rajat-villa/input/project_basis.json"), Path("STATE.md")):
            if probe.exists():
                kinds += infer_kinds(probe.read_text(encoding="utf-8", errors="ignore"))
                sources.append(str(probe))

    run_id = args.run_id or datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    result = build(kinds, run_id, ", ".join(sources) or "no source")
    outdir = args.outdir
    write(outdir / "staad_due_elements.json", json.dumps(result, indent=2) + "\n")
    write(outdir / "STAAD-DUE-ELEMENTS.md", to_markdown(result))
    print(f"{len(result['due'])} component kind(s) due for STAAD design")
    for row in result["due"]:
        print(f"  {row['kind']:12s} -> {row['design_module']}")
    if result["blocked"]:
        print(f"  blocked: {', '.join(result['blocked'])}")
    print(f"written to {outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
