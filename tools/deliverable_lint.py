#!/usr/bin/env python3
"""Design guardrail for generated deliverables: RAJAT VILLA/**, design-projects/** and output/**.

The served surfaces are covered by tools/design_lint.py. Generated HTML (lift
sketches, run indexes, binder previews) escaped that net. This scans them
against the DESIGN.md palette with the same ratchet: only *new* drift fails,
existing drift lives in tools/deliverable_baseline.json until it is migrated.

Usage:
    python -m tools.deliverable_lint --check
    python -m tools.deliverable_lint --update-baseline
    python -m tools.deliverable_lint --report DELIVERABLE-REVIEW.md
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
BASELINE = ROOT / "tools" / "deliverable_baseline.json"

GLOBS = ("RAJAT VILLA/**/*.html", "design-projects/**/*.html", "output/**/*.html")
SKIP_PARTS = {"_archive", "node_modules", ".venv", "dist"}

HEX = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
RADIUS = re.compile(r"border-radius\s*:\s*([^;}]+)")
SHADOW = re.compile(r"box-shadow\s*:\s*([^;}]+)")
GRADIENT = re.compile(r"(linear|radial)-gradient\s*\(")
FONT = re.compile(r"font-family\s*:\s*([^;}]+)")

MONO_HINTS = ("monospace", "ui-monospace", "consolas", "sfmono", "menlo", "courier")

# Colours used only by generated deliverables, pending promotion into DESIGN.md.
# Keep this list short and shrinking: anything here is a known token gap, not a
# licence to invent colour.
DELIVERABLE_EXTRAS = {"#ffffff", "#13862e"}


def palette() -> set[str]:
    """Every hex colour declared in DESIGN.md, lowercased."""
    if not DESIGN.exists():
        return set()
    return {h.lower() for h in HEX.findall(DESIGN.read_text(encoding="utf-8"))}


def _norm(value: str) -> str:
    value = value.strip().lower()
    if len(value) == 4 and value.startswith("#"):
        return "#" + "".join(c * 2 for c in value[1:])
    return value


def scan_file(path: Path, allowed: set[str]) -> Counter:
    text = path.read_text(encoding="utf-8", errors="ignore")
    found: Counter = Counter()
    for raw in HEX.findall(text):
        colour = _norm(raw)
        if colour not in allowed and colour not in DELIVERABLE_EXTRAS:
            found[f"colour {colour}"] += 1
    for value in RADIUS.findall(text):
        if value.strip() not in ("0", "0px", "0rem", "none"):
            found[f"radius {value.strip()}"] += 1
    for value in SHADOW.findall(text):
        if value.strip() not in ("none", "0"):
            found["shadow"] += 1
    if GRADIENT.search(text):
        found["gradient"] += 1
    for value in FONT.findall(text):
        if not any(hint in value.lower() for hint in MONO_HINTS):
            found[f"font {value.strip()[:40]}"] += 1
    return found


def targets() -> list[Path]:
    paths: list[Path] = []
    for pattern in GLOBS:
        for path in ROOT.glob(pattern):
            if path.is_file() and not (set(path.relative_to(ROOT).parts) & SKIP_PARTS):
                paths.append(path)
    return sorted(paths)


def scan() -> dict[str, Counter]:
    allowed = palette()
    return {str(p.relative_to(ROOT)).replace("\\", "/"): scan_file(p, allowed)
            for p in targets()}


def load_baseline() -> dict[str, dict[str, int]]:
    if not BASELINE.exists():
        return {}
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def drift(found: dict[str, Counter], baseline: dict) -> dict[str, dict[str, int]]:
    out = {}
    for name, counts in found.items():
        allowed = baseline.get(name, {})
        excess = {k: v - allowed.get(k, 0) for k, v in counts.items()
                  if v - allowed.get(k, 0) > 0}
        if excess:
            out[name] = excess
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail on new drift")
    ap.add_argument("--update-baseline", action="store_true")
    ap.add_argument("--report", type=Path, default=None)
    args = ap.parse_args(argv)

    found = scan()
    if args.update_baseline:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(json.dumps({k: dict(v) for k, v in found.items()},
                                       indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"baseline captured: {len(found)} file(s) -> {BASELINE.relative_to(ROOT)}")
        return 0

    excess = drift(found, load_baseline())
    if args.report:
        lines = ["# Deliverable design review", ""]
        for name, counts in sorted(excess.items()):
            lines.append(f"## {name}")
            lines += [f"- {key}: {value}" for key, value in sorted(counts.items())]
            lines.append("")
        args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"report -> {args.report}")
    for name, counts in sorted(excess.items()):
        print(f"{name}: " + ", ".join(f"{k} x{v}" for k, v in sorted(counts.items())))
    if args.check and excess:
        print(f"{len(excess)} deliverable(s) with new drift", file=sys.stderr)
        return 1
    print(f"{len(found)} deliverable(s) scanned, {len(excess)} with new drift")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
