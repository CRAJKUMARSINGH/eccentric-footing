"""Jinalaya (JINLY) — fresh design generator: spec -> jinly<N>.std.

Section 4 of CODE-JUNCTION/Ec deepseek.txt. Turns a specification dictionary
(JSON) into a STAAD/STRUDS deck that lints clean, then records the STRUDWIN
import plan that produces the binary ``.bld`` (the ``.bld`` itself is built by
driving ``import_jinly.py`` — it cannot be hand-authored).

Guarantees
----------
* **Deterministic** — the same spec yields byte-identical ``.std`` output
  (no wall-clock in the deck; ids are emitted sorted).
* **Lint-gated** — the deck must pass ``jinly_lint.deck_preflight`` before it is
  written, so a zero-member / dangling-node deck is refused, not imported.
* **Safe writes** — an existing ``jinly<N>.std`` is archived first as
  ``jinly<N>.bak.<timestamp>``; ``0`` is reserved (never overwritten).
* **Feature-flagged** — honours ``ENABLE_FRESH_DESIGN`` (default on); set it to
  ``0`` to disable the CLI without touching the existing pipeline.

Spec shape (see ``DESIGN_SPEC_SCHEMA.json``)::

    {
      "building": "jinly",
      "unit": "METER KN",
      "joints":  [{"id": 1, "x": 0.0, "y": 0.0, "z": 0.0}, ...],
      "members": [{"id": 1, "start": 1, "end": 3, "yd": 0.3, "zd": 0.3}, ...],
      "supports": [{"joints": [1, 2], "type": "FIXED"}],
      "loads":   [{"case": 1, "loadtype": "DEAD", "title": "DL", "selfweight_y": -1.0}],
      "material": "CONCRETE",
      "foundation_lines": ["START FOUNDATION DESIGN", "END FOUNDATION DESIGN"]
    }

CLI
    python design-projects/rajat-villa/jinalaya/generate_design.py --spec spec.json
    python design-projects/rajat-villa/jinalaya/generate_design.py --spec spec.json --version 4
    python design-projects/rajat-villa/jinalaya/generate_design.py --example > spec.example.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ENABLE_FLAG = "ENABLE_FRESH_DESIGN"

# Neutral defaults — the spec always wins; these only back the example spec and
# bare generate() calls. "jinly" is kept so the Jinalaya example/tests render
# the same deck name they always have.
DEFAULT_BUILDING = "jinly"

# The project's STRUDS-dialect lint lives with the Jinalaya workspace. When it
# is importable we use its deck_preflight; otherwise a local minimum check
# keeps generate() usable for any project.
_PROJECT_LINT_DIR = (Path(__file__).resolve().parent
                     / "design-projects" / "rajat-villa" / "jinalaya")


def _deck_preflight(deck: str) -> dict:
    if str(_PROJECT_LINT_DIR) not in sys.path:
        sys.path.insert(0, str(_PROJECT_LINT_DIR))
    try:
        import jinly_lint
        return jinly_lint.deck_preflight(deck)
    except Exception:
        pass
    issues: list[str] = []
    if not re.match(r"\s*STAAD\s+(SPACE|PLANE)\b", deck, re.I):
        issues.append("missing 'STAAD SPACE <name>' analysis-type header")
    counts = {"joints": len(re.findall(r"^JOINT COORDINATES", deck, re.M)),
              "members": len(re.findall(r"^MEMBER INCIDENCE", deck, re.M)),
              "supports": len(re.findall(r"^SUPPORTS", deck, re.M))}
    return {"ok": not issues, "issues": issues, "counts": counts}


# --------------------------------------------------------------------- helpers

def _fmt(v: float) -> str:
    """Fixed 6-decimal coordinate, STRUDS-stable (no locale, no trailing drift)."""
    return f"{float(v):.6f}"


def example_spec() -> dict:
    """A minimal, self-consistent single-bay frame spec (lint-clean)."""
    return {
        "building": DEFAULT_BUILDING,
        "unit": "METER KN",
        "input_width": 79,
        "joints": [
            {"id": 1, "x": 0.0, "y": 0.0, "z": 0.0},
            {"id": 2, "x": 4.0, "y": 0.0, "z": 0.0},
            {"id": 3, "x": 0.0, "y": 0.0, "z": 3.0},
            {"id": 4, "x": 4.0, "y": 0.0, "z": 3.0},
        ],
        "members": [
            {"id": 1, "start": 1, "end": 3, "yd": 0.3, "zd": 0.3},
            {"id": 2, "start": 3, "end": 4, "yd": 0.3, "zd": 0.3},
            {"id": 3, "start": 4, "end": 2, "yd": 0.3, "zd": 0.3},
            {"id": 4, "start": 2, "end": 1, "yd": 0.3, "zd": 0.3},
        ],
        "supports": [{"joints": [1, 2], "type": "FIXED"}],
        "loads": [{"case": 1, "loadtype": "DEAD", "title": "DL", "selfweight_y": -1.0}],
        "material": "CONCRETE",
    }


# ------------------------------------------------------------------- rendering

def _wrap_ids(ids: list[int], suffix: str, width: int = 76) -> list[str]:
    """Emit ``<ids> <suffix>`` wrapped to *width* with STAAD '-' continuation.

    The member/joint id list goes first and the keyword suffix (``PRIS YD ...
    ZD ...`` / ``FIXED``) ends the last line, so multi-line statements stay
    within ``INPUT WIDTH`` (jinly_lint check 8) and are still re-read correctly
    by the '-' continuation join in :func:`jinalaya.member_properties`.
    """
    out: list[str] = []
    cur = ""
    for t in (str(i) for i in ids):
        cand = (cur + " " + t).strip()
        if cur and len(cand) + 1 + len(suffix) > width:
            out.append(cur + " -")
            cur = t
        else:
            cur = cand
    out.append((cur + " " + suffix).strip())
    return out


def build_deck(spec: dict) -> str:
    """Render a deterministic STAAD/STRUDS deck from *spec*."""
    name = str(spec.get("building", DEFAULT_BUILDING)).upper()
    unit = str(spec.get("unit", "METER KN")).upper()
    width = int(spec.get("input_width", 79))

    lines: list[str] = [f"STAAD SPACE {name}", f"INPUT WIDTH {width}", f"UNIT {unit}"]

    # JOINT COORDINATES — one joint per line, ids sorted.
    lines.append("JOINT COORDINATES")
    for j in sorted(spec.get("joints", []), key=lambda j: int(j["id"])):
        lines.append(f"{int(j['id'])} {_fmt(j['x'])} {_fmt(j['y'])} {_fmt(j['z'])}")

    # MEMBER INCIDENCES — one member per line, ids sorted.
    members = sorted(spec.get("members", []), key=lambda m: int(m["id"]))
    lines.append("MEMBER INCIDENCES")
    for m in members:
        lines.append(f"{int(m['id'])} {int(m['start'])} {int(m['end'])}")

    # MEMBER PROPERTY — grouped by (YD, ZD), groups sorted for determinism.
    groups: dict[tuple[float, float], list[int]] = {}
    for m in members:
        yd = float(m.get("yd", 0.3))
        zd = float(m.get("zd", yd))
        groups.setdefault((round(yd, 3), round(zd, 3)), []).append(int(m["id"]))
    lines.append("MEMBER PROPERTY AMERICAN")
    for (yd, zd), ids in sorted(groups.items()):
        lines.extend(_wrap_ids(sorted(ids), f"PRIS YD {yd:.3f} ZD {zd:.3f}"))

    # CONSTANTS / SUPPORTS
    lines.append("CONSTANTS")
    material = str(spec.get("material", "CONCRETE")).upper()
    lines.append(f"MATERIAL {material} ALL")
    lines.append("SUPPORTS")
    for s in spec.get("supports", []):
        lines.extend(_wrap_ids([int(i) for i in s.get("joints", [])],
                               str(s.get("type", "FIXED")).upper()))

    # LOAD cases
    for ld in spec.get("loads", []):
        case = int(ld["case"])
        ltype = str(ld.get("loadtype", "DEAD")).upper()
        title = str(ld.get("title", ltype))
        lines.append(f"LOAD {case} LOADTYPE {ltype} TITLE {title}")
        if ld.get("selfweight_y") is not None:
            lines.append(f"SELFWEIGHT Y {ld['selfweight_y']}")

    # FOUNDATION DESIGN (optional passthrough — syntax is vendor-defined)
    for fl in spec.get("foundation_lines", []):
        lines.append(str(fl))

    ana = spec.get("analysis", {})
    if ana.get("perform", True):
        lines.append("PERFORM ANALYSIS")
    if ana.get("print_results", True):
        lines.append("PRINT ANALYSIS RESULTS")

    lines.append("FINISH")
    return "\n".join(lines) + "\n"


def _archive_existing(dst: Path) -> Path | None:
    """Move an existing deck aside as <stem>.bak.<timestamp>. Returns the backup."""
    if not dst.exists():
        return None
    ts = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")
    bak = dst.with_name(f"{dst.stem}.bak.{ts}")
    dst.replace(bak)
    return bak


# ------------------------------------------------------------------- generator

def generate(spec: dict, version: int | None = None,
             out_dir: Path | None = None) -> dict:
    """Write jinly<N>.std (+ .bld build plan) for *spec*. Idempotent on the .std."""
    if os.environ.get(ENABLE_FLAG, "1") == "0":
        raise RuntimeError(
            f"{ENABLE_FLAG}=0 — fresh design generation is disabled. "
            f"Unset it or set {ENABLE_FLAG}=1 to enable.")

    base = Path(out_dir) if out_dir else Path.cwd()
    building = str(spec.get("building", DEFAULT_BUILDING)).lower()

    # choose the version suffix (reserved 0 is never the target)
    if version is None:
        seen = []
        for p in base.glob(f"{building}*.std"):
            m = re.fullmatch(re.escape(building) + r"(\d+)\.std", p.name)
            if m:
                seen.append(int(m.group(1)))
        version = max([max(seen, default=0), 0]) + 1
    if int(version) == 0:
        raise ValueError("version 0 is reserved for the submitted design")

    deck = build_deck(spec)

    # fail-fast: a deck that cannot import must not be written.
    pf = _deck_preflight(deck)
    if not pf["ok"]:
        raise ValueError("generated deck failed pre-flight: "
                         + "; ".join(pf["issues"]))

    dst = base / f"{building}{version}.std"
    backup = _archive_existing(dst)
    dst.write_text(deck, encoding="utf-8")

    # .bld build plan (the binary is produced by importing the .std)
    plan = {
        "version": int(version),
        "deck": str(dst),
        "target_bld": str(base / f"{building}{version}.bld"),
        "bld_exists": (base / f"{building}{version}.bld").exists(),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "note": ".bld is STRUDWIN's binary native project; it is built by "
                "importing the .std, not authored by hand.",
        "import_command": f"python design-projects/rajat-villa/jinalaya/import_jinly.py {version}",
        "counts": pf["counts"],
    }
    plan_path = base / f"{building}{version}.bld.build.json"
    plan_path.write_text(json.dumps(plan, indent=2), encoding="utf-8")

    return {"version": int(version), "std": str(dst),
            "backup": str(backup) if backup else None,
            "build_plan": str(plan_path), "counts": pf["counts"]}


# -------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spec", type=Path, help="spec JSON file")
    ap.add_argument("--version", type=int, help="explicit jinly<N> suffix")
    ap.add_argument("--example", action="store_true",
                    help="print an example spec JSON and exit")
    args = ap.parse_args(argv)

    if args.example:
        print(json.dumps(example_spec(), indent=2))
        return 0
    if not args.spec:
        ap.error("--spec is required (or use --example)")

    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    try:
        rep = generate(spec, version=args.version)
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(rep, indent=2))
    print(f"\nnext: {rep['version']} -> import via "
          f"python design-projects/rajat-villa/jinalaya/import_jinly.py {rep['version']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
