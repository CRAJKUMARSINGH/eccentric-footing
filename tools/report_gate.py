#!/usr/bin/env python3
"""Gate a filled run report against docs/RUN-REPORT-TEMPLATE.md.

Fails when a report is empty where the template expects substance: no run id,
no status word, an empty stage table, no evidence paths, no next action. This is
the machine half of "silence is the failure mode".
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REQUIRED = ("## Status", "## Stage table", "## Evidence",
            "## Engineering result", "## Open items and next action")
STATUS = re.compile(r"\b(COMPLETE|BLOCKED|FAILED)\b")
PATHLIKE = re.compile(r"(output/|RAJAT VILLA/|\.html|\.json|\.pdf|\.std)")


def check(path: Path) -> list[str]:
    problems = []
    if not path.exists():
        return [f"{path} does not exist"]
    text = path.read_text(encoding="utf-8")
    if not re.search(r"Run report — \S+", text):
        problems.append("no run id in the title")
    for section in REQUIRED:
        if section not in text:
            problems.append(f"section missing: {section}")
            continue
        body = text.split(section, 1)[1].split("\n## ", 1)[0]
        if not body.strip().lstrip("|- ").strip():
            problems.append(f"section empty: {section}")
    if not STATUS.search(text):
        problems.append("no COMPLETE / BLOCKED / FAILED status")
    if not PATHLIKE.search(text):
        problems.append("no evidence paths")
    if "<" in text and ">" in text and text.count(">") > text.count("\n"):
        problems.append("template placeholders left unfilled")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("report", type=Path)
    args = ap.parse_args(argv)
    problems = check(args.report)
    for problem in problems:
        print(f"report gate: {problem}", file=sys.stderr)
    if problems:
        return 1
    print("report gate: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
