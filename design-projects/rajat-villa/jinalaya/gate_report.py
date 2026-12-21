"""Gate one or more decks and print findings. Exit 1 on any ERROR."""
import argparse
import json
import sys
from pathlib import Path

import deck_gate


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("decks", nargs="+")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    worst, report = 0, {}
    for d in map(Path, a.decks):
        findings = deck_gate.gate(d)
        errs = [f for f in findings if f.severity == "ERROR"]
        report[d.name] = {"errors": len(errs), "warns": len(findings) - len(errs),
                          "findings": [f"{f.code} {f.where}: {f.msg}" for f in findings]}
        print(f"\n== {d.name}: {len(errs)} ERROR, {len(findings) - len(errs)} WARN")
        deck_gate.render(findings)
        worst = max(worst, 1 if errs else 0)
    if a.json:
        print(json.dumps(report, indent=2))
    return worst


if __name__ == "__main__":
    sys.exit(main())
