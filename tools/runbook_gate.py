#!/usr/bin/env python3
"""Gate: the mandatory runbook exists, is versioned, complete and wired in.

Fails when an agent could plausibly complete a run without meeting it: the
file is missing, a section was deleted, AGENTS.md stopped calling it mandatory,
or the verify/Make wiring was dropped.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = ROOT / "STRUDS-RUNBOOK.md"
AGENTS = ROOT / "AGENTS.md"
MAKEFILE = ROOT / "Makefile"
VERIFY = ROOT / "tools" / "verify.py"

SECTIONS = ("## 0. Preconditions", "## 1. Open the run", "## 4. Live run",
            "## 4b. Wall marks", "## 5. Verify", "## 6. Close and report",
            "## HARD RULES")
MAKE_TARGETS = ("runbook:", "run-status:")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def check() -> list[str]:
    problems: list[str] = []
    member_guide = "docs/RCC-MEMBER-REVISION.md"
    review_sheet = "RCC-MEMBER-REVIEW-SHEET.md"
    for source in (AGENTS, RUNBOOK):
        if member_guide not in _read(source):
            problems.append(f"{source.name} must link to {member_guide}")
    guide = _read(ROOT / member_guide)
    rulebook = _read(ROOT / "docs" / "RULEBOOK.md").lstrip("\ufeff")
    start, end = "<!-- RCC-RULEBOOK:START -->", "<!-- RCC-RULEBOOK:END -->"
    # docs/RULEBOOK.md lives beside docs/RCC-MEMBER-REVISION.md, so its links
    # use the same relative form as the canonical guide (no "docs/" prefix).
    expected = guide.lstrip("\ufeff").strip()
    if not _read(ROOT / "docs" / "BEAM-GROUPING.md").strip():
        problems.append("Beam grouping instructions missing")
    if (not rulebook.startswith(f"{start}\n{expected}\n{end}")
            or rulebook.count(start) != 1 or rulebook.count(end) != 1
            or rulebook.count("# RCC beam and column revision standard") != 1):
        problems.append("docs/RULEBOOK.md must carry the current RCC rulebook copy")
    if review_sheet not in guide or not _read(ROOT / "docs" / review_sheet).strip():
        problems.append("RCC member revision guide or linked review sheet missing")
    if not RUNBOOK.exists():
        return ["STRUDS-RUNBOOK.md is missing"]
    text = RUNBOOK.read_text(encoding="utf-8")
    if "runbook-version:" not in text.lower():
        problems.append("STRUDS-RUNBOOK.md has no Runbook-Version header")
    for section in SECTIONS:
        if section not in text:
            problems.append(f"runbook section missing: {section}")
    if "MANDATORY" not in text:
        problems.append("runbook no longer states it is mandatory")
    agents = _read(AGENTS)
    if "STRUDS-RUNBOOK.md" not in agents:
        problems.append("AGENTS.md does not point at STRUDS-RUNBOOK.md")
    if "mandatory" not in agents.casefold():
        problems.append("AGENTS.md does not call the runbook mandatory")
    makefile = _read(MAKEFILE)
    for target in MAKE_TARGETS:
        if target not in makefile:
            problems.append(f"Makefile target missing: {target}")
    if '"runbook"' not in _read(VERIFY):
        problems.append("tools/verify.py does not run the runbook phase")
    if not (ROOT / "tools" / "run_state.py").exists():
        problems.append("tools/run_state.py is missing")
    return problems


def main(argv=None) -> int:
    problems = check()
    for problem in problems:
        print(f"runbook gate: {problem}", file=sys.stderr)
    if problems:
        print(f"{len(problems)} runbook problem(s)", file=sys.stderr)
        return 1
    print("runbook gate: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
