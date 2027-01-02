#!/usr/bin/env python3
"""DESIGN.md guardrail for every served UI surface. Exit 1 on any drift.

The repo adopted the PlanetScale design system (``DESIGN.md``, from
``VoltAgent/awesome-design-md``) on 2026-12-17. This is the automated design
review that keeps it applied: it reads the token palette out of ``DESIGN.md``
so the check never drifts from the source, then scans the served HTML/CSS
surfaces for the drift the manual rollout kept re-introducing.

Checks (all token-driven, never hard-coded to a page):
  D01 off-palette colour   hex not declared in DESIGN.md ``colors:``
  D02 legacy palette       a colour from a theme the rollout replaced
  D03 rounded corner       ``border-radius`` beyond the 2px token
  D04 shadow               ``box-shadow`` other than the documented field hint
  D05 gradient              any ``*-gradient()``
  D06 second typeface      a ``font-family`` stack without a monospace face

Run bare for the report, ``--json`` for machine output, ``--report PATH`` to
write the DESIGN-REVIEW.md artefact, ``--paths`` to list the scanned surfaces.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "DESIGN.md"
#: Ratchet baseline. ``--check`` fails only on drift NOT listed here, so the
#: guardrail can land today and still block every *new* off-token surface.
BASELINE = ROOT / "tools" / "design_baseline.json"

#: Served / built UI surfaces. Calculation reports under ``RAJAT VILLA/FOOTING
#: DESIGN/``, ``output/`` and ``docs/`` are deliverables, not chrome, and are
#: intentionally out of scope (see AGENTS.md).
TARGETS = (
    "index.html",
    "components.html",
    "new_project.html",
    "pdf_drafting.html",
    "deploy_pack.html",
    "footing_calculator.html",
    "structcalc_landing.html",
    "automation.html",
    "tutorials.html",
    "site/index.html",
    "site/landing.html",
    "src/style.css",
    "design-projects/rajat-villa/output/LIFT DESIGN/RAJAT_VILLA_LIFT_SKETCH.html",
    "struds-design-automation/src/struds/web/static/index.html",
    "struds-design-automation/src/struds/web/static/workflow.html",
    "struds-design-automation/src/struds/web/static/eccentric.html",
)

#: Palettes retired by the 2026-12-17 PlanetScale rollout. Named so the report
#: says which theme a stray colour came from instead of just "unknown hex".
LEGACY = {
    "#bf4b2a": "old orange (rajat theme)",
    "#e67e22": "old orange (flat-ui)",
    "#98420b": "old dark-orange",
    "#7b2d00": "old brown",
    "#0f172a": "old slate navy",
    "#b45309": "old amber",
    "#faf7f1": "old warm canvas",
    "#002c22": "old deep green",
    "#fff9e6": "old cream",
    "#fffde7": "old pale yellow",
    "#e3f2fd": "old pale blue",
    "#102a43": "old navy ink",
    "#334e68": "old slate",
    "#627d98": "old slate muted",
}

#: A colour literal: ``#`` + 3/6/8 hex digits, not followed by an identifier
#: character. The trailing guard stops id selectors such as ``#add-load`` being
#: mis-read as the colour ``#add``.
HEX = re.compile(r"#[0-9a-fA-F]{3,8}(?![0-9a-zA-Z_-])")
RADIUS = re.compile(r"border-radius\s*:\s*([^;{}\n]+)")
SHADOW = re.compile(r"box-shadow\s*:\s*([^;{}\n]+)")
GRADIENT = re.compile(r"\b(?:linear|radial|conic)-gradient\s*\(")
FONT = re.compile(r"font-family\s*:\s*([^;{}\n]+)")


def _front_matter(text: str, key: str) -> str:
    """Body of a top-level ``key:`` block in the DESIGN.md front matter."""
    lines = text.splitlines()
    out, on = [], False
    for line in lines:
        if re.match(rf"^{key}\s*:", line):
            on = True
            continue
        if on and line and not line[0].isspace():
            break
        if on:
            out.append(line)
    return "\n".join(out)


def tokens() -> tuple[set[str], float]:
    """(palette hexes, max corner radius in px) straight from DESIGN.md."""
    text = DESIGN.read_text(encoding="utf-8")
    palette = {m.group(0).lower() for m in HEX.finditer(_front_matter(text, "colors"))}
    radii = [float(m.group(1)) for m in re.finditer(r"([\d.]+)px",
                                                    _front_matter(text, "rounded"))]
    return palette, (max(radii) if radii else 0.0)


def _norm_hex(raw: str) -> str:
    body = raw[1:].lower()
    if len(body) == 3:
        body = "".join(c * 2 for c in body)
    elif len(body) >= 6:
        body = body[:6]
    return f"#{body}"


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def scan_file(path: Path, palette: set[str], max_radius: float) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    out: list[dict] = []

    def add(code, line, detail):
        out.append({"code": code, "line": line, "detail": detail})

    for m in HEX.finditer(text):
        if m.start() and text[m.start() - 1] == "&":
            continue                                   # HTML numeric entity (&#8862;)
        hexed = _norm_hex(m.group(0))
        if hexed in palette:
            continue
        line = _line_of(text, m.start())
        if hexed in LEGACY:
            add("D02", line, f"legacy colour {m.group(0)} ({LEGACY[hexed]})")
        else:
            add("D01", line, f"off-palette colour {m.group(0)} — not in DESIGN.md")

    for m in RADIUS.finditer(text):
        value = m.group(1)
        if "var(" in value:
            continue
        if "50%" in value and not re.search(r"[\d.]+(?:px|rem|em)", value):
            continue                                   # a circle, the one round mark
        nums = [float(v) for v in re.findall(r"([\d.]+)\s*(?:px|rem|em)?", value) if v]
        worst = max(nums, default=0.0)
        if worst > max_radius:
            add("D03", _line_of(text, m.start()),
                f"border-radius {value.strip()} exceeds the {max_radius:g}px token")

    for m in SHADOW.finditer(text):
        value = m.group(1).strip()
        if value == "none" or value.startswith("0 1px 2px"):
            continue                                   # the documented field hint
        add("D04", _line_of(text, m.start()),
            f"box-shadow {value} — elevation is a 1px rule only")

    for m in GRADIENT.finditer(text):
        add("D05", _line_of(text, m.start()),
            f"gradient {m.group(0)} — the system forbids gradients")

    for m in FONT.finditer(text):
        value = m.group(1)
        low = value.lower()
        if any(k in low for k in ("mono", "var(", "inherit", "icon", "awesome", "glyph")):
            continue
        add("D06", _line_of(text, m.start()),
            f"font-family {value.strip()} has no monospace face")

    return out


def _counts(result: dict) -> Counter:
    """(file, code, detail) -> multiplicity, from a ``review()`` result."""
    c: Counter = Counter()
    for f in result["files"]:
        for v in f["violations"]:
            c[(f["path"], v["code"], v["detail"])] += 1
    return c


def _load_baseline() -> Counter:
    if not BASELINE.is_file():
        return Counter()
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    return Counter({(v["file"], v["code"], v["detail"]): v["count"]
                    for v in data.get("violations", [])})


def _write_baseline(result: dict) -> None:
    live = _counts(result)
    payload = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "design": "DESIGN.md",
        "note": ("Known DESIGN.md drift captured as a ratchet baseline. "
                 "design_lint --check fails only on drift NOT listed here; "
                 "regenerate with --update-baseline as surfaces are migrated."),
        "total": sum(live.values()),
        "violations": [
            {"file": k[0], "code": k[1], "detail": k[2], "count": n}
            for k, n in sorted(live.items())
        ],
    }
    BASELINE.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")


def review(with_baseline: bool = False) -> dict:
    palette, max_radius = tokens()
    files, total = [], 0
    for rel in TARGETS:
        path = ROOT / rel
        if not path.is_file():
            files.append({"path": rel, "status": "skip", "violations": []})
            continue
        violations = scan_file(path, palette, max_radius)
        total += len(violations)
        files.append({"path": rel, "status": "drift" if violations else "ok",
                      "violations": violations})
    result = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "design": "DESIGN.md",
        "palette_size": len(palette),
        "max_radius_px": max_radius,
        "scanned": sum(f["status"] != "skip" for f in files),
        "violations": total,
        "files": files,
        "status": "DRIFT" if total else "CLEAN",
    }
    if with_baseline:
        base = _load_baseline()
        live = _counts(result)
        new = live - base                       # Counter keeps positives only
        fixed = base - live
        result["baseline"] = str(BASELINE) if BASELINE.is_file() else None
        result["baselined"] = sum((live & base).values())
        result["regressions"] = sum(new.values())
        result["burned_down"] = sum(fixed.values())
        result["new"] = [f"{f}: {c} {d}" for (f, c, d) in sorted(new)]
        result["status"] = ("REGRESSION" if result["regressions"]
                            else "BASELINED" if result["baselined"] else "CLEAN")
    return result


def _report_md(r: dict) -> str:
    lines = [
        f"# DESIGN-REVIEW — UI design-system compliance: **{r['status']}**",
        "",
        f"Source of truth: `{r['design']}` "
        f"({r['palette_size']} colours, {r['max_radius_px']:g}px corner token)  ",
        f"Scanned {r['scanned']} surface(s); **{r['violations']} violation(s)**.",
    ]
    if "regressions" in r:
        base = Path(r["baseline"]).name if r["baseline"] else "none"
        lines.append(
            f"Baseline `{base}`: {r['baselined']} known, "
            f"**{r['regressions']} new**, {r['burned_down']} cleared since capture.")
    lines += [
        "",
        "| Code | Meaning |",
        "|------|---------|",
        "| D01 | off-palette colour |",
        "| D02 | legacy palette colour |",
        "| D03 | rounded corner beyond token |",
        "| D04 | box-shadow |",
        "| D05 | gradient |",
        "| D06 | non-monospace typeface |",
        "",
    ]
    if r.get("new"):
        lines += ["## New drift (fails CI)", ""]
        lines += [f"- {line}" for line in r["new"]]
        lines += [""]
    for f in r["files"]:
        if f["status"] == "ok":
            lines.append(f"- OK — `{f['path']}`")
        elif f["status"] == "skip":
            lines.append(f"- skip — `{f['path']}` (absent)")
        else:
            lines.append(f"- **{len(f['violations'])}** in `{f['path']}`:")
            lines += [f"  - L{v['line']} {v['code']}: {v['detail']}"
                      for v in f["violations"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--report", metavar="PATH", help="write the DESIGN-REVIEW.md artefact")
    ap.add_argument("--paths", action="store_true", help="list the scanned surfaces")
    ap.add_argument("--check", action="store_true",
                    help="CI mode: fail only on new drift, quiet when clean")
    ap.add_argument("--update-baseline", action="store_true",
                    help="record the current drift as the ratchet baseline")
    args = ap.parse_args(argv)

    if args.paths:
        for rel in TARGETS:
            print(rel)
        return 0

    if args.update_baseline:
        result = review()
        _write_baseline(result)
        print(f"baseline: {result['violations']} known drift(s) across "
              f"{sum(f['status'] == 'drift' for f in result['files'])} file(s) "
              f"-> {BASELINE.relative_to(ROOT)}")
        return 0

    result = review(with_baseline=True)
    if args.report:
        Path(args.report).write_text(_report_md(result), encoding="utf-8")
    if args.json:
        print(json.dumps(result, indent=2))
        return 1 if result["regressions"] else 0

    for f in result["files"]:
        if args.check:
            break
        for v in f["violations"]:
            print(f"{f['path']}:{v['line']}: {v['code']} {v['detail']}")

    if result["regressions"]:
        print(f"\ndesign: {result['regressions']} NEW drift(s) not in the "
              "baseline:", file=sys.stderr)
        for line in result["new"]:
            print(f"  {line}", file=sys.stderr)
        return 1
    if not args.check:
        if result["status"] == "CLEAN":
            print(f"design: {result['scanned']} surface(s) match DESIGN.md")
        else:
            print(f"design: {result['baselined']} known drift(s) at baseline "
                  f"({result['violations']} today); no new drift")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
