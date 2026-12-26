#!/usr/bin/env python3
"""Readable footing-golden failures: expected vs actual, per field.

    python -m tools.golden_audit                 # console table
    python -m tools.golden_audit --markdown       # markdown table on stdout
    python -m tools.golden_audit --out FILE.md    # also write the table

Exit 0 when every fixture agrees inside its tolerances; exit 1 with one row
per drifting field otherwise, so CI output names the number that moved.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from struds.api import design  # noqa: E402
from struds.errors import CodeViolation  # noqa: E402
from tools.seed_goldens import GOLDEN, request_of  # noqa: E402


def audit() -> list[tuple[str, str, str, str]]:
    rows: list[tuple[str, str, str, str]] = []
    for path in sorted(GOLDEN.glob("*.json")):
        if path.name.startswith("_"):
            continue
        import json
        data = json.loads(path.read_text(encoding="utf-8"))
        case = data.get("id", path.stem)
        expected = data["expected"]
        tol = expected.get("tolerance", {})
        try:
            res = design(request_of(data))
        except CodeViolation as exc:
            if "raises" not in expected:
                rows.append((case, "raises", "-", f"unexpected CodeViolation "
                             f"({exc.field})"))
            elif exc.field != expected.get("governing_field"):
                rows.append((case, "governing_field", expected["governing_field"],
                             str(exc.field)))
            continue
        if "raises" in expected:
            rows.append((case, "raises", expected.get("governing_field", ""),
                         "designed instead of raising"))
            continue
        checks = [
            ("L", res.L, expected.get("L"), tol.get("L_mm", 50)),
            ("B", res.B, expected.get("B"), tol.get("B_mm", 50)),
            ("D", res.D, expected.get("D"), tol.get("D_mm", 50)),
            ("q_max_kpa", res.pressure.q_max_kpa, expected.get("q_max_kpa"),
             tol.get("q_kpa", 5)),
            ("q_min_kpa", res.pressure.q_min_kpa, expected.get("q_min_kpa"),
             tol.get("q_kpa", 5)),
        ]
        for field, got, want, tolv in checks:
            if want is None:
                continue
            if abs(float(got) - float(want)) > float(tolv):
                rows.append((case, field, f"{want}", f"{got:.3f} "
                             f"({float(got) - float(want):+.3f})"))
        if res.pressure.status.name != expected.get("status"):
            rows.append((case, "status", str(expected.get("status")),
                         res.pressure.status.name))
        if res.single_pad_ok is not expected.get("single_pad_ok"):
            rows.append((case, "single_pad_ok", str(expected.get("single_pad_ok")),
                         str(res.single_pad_ok)))
    return rows


def markdown(rows) -> str:
    lines = ["<!-- golden-audit -->", "### Golden audit", ""]
    if not rows:
        lines.append("Every fixture agrees inside its tolerances.")
        return "\n".join(lines) + "\n"
    lines += ["| Case | Field | Expected | Actual |", "|---|---|---|---|"]
    lines += [f"| `{c}` | `{f}` | {e} | {a} |" for c, f, e, a in rows]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    rows = audit()
    if args.markdown:
        print(markdown(rows), end="")
    else:
        for case, field, want, got in rows:
            print(f"{case:<12} {field:<14} want {want:<12} got {got}")
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(markdown(rows), encoding="utf-8")
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
