"""Ensure AUTOMATION_FAILURE_REGISTER.md carries the regression-table columns.

The register keeps its prose ``### AFR-NN`` sections; the machine-readable
summary table lives under ``## Machine-readable regression table`` and must
have every column in REQUIRED_COLUMNS. Idempotent; exits 1 if the table is
missing entirely.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

REGISTER = Path("AUTOMATION_FAILURE_REGISTER.md")
TABLE_HEADING = "## Machine-readable regression table"
REQUIRED_COLUMNS = ("ID", "Symptom", "Status", "Scenario", "Expected",
                    "Test", "P0")

_ROW = re.compile(r"^\|\s*([^|]+?)\s*\|")


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def ensure_columns(path: Path = REGISTER) -> bool:
    text = path.read_text(encoding="utf-8")
    if TABLE_HEADING not in text:
        return False
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == TABLE_HEADING:
            # header is the next line starting with |
            j = i + 1
            while j < len(lines) and not lines[j].lstrip().startswith("|"):
                j += 1
            if j >= len(lines):
                return False
            header = _split_row(lines[j])
            missing = [c for c in REQUIRED_COLUMNS if c not in header]
            if not missing:
                return True
            for col in missing:
                header.append(col)
            lines[j] = "| " + " | ".join(header) + " |"
            # separator row: keep existing dashes count or extend
            if j + 1 < len(lines):
                sep_line = lines[j + 1]
                is_separator = set(
                    sep_line.replace("|", "").replace("-", "").strip()) <= {" "}
            else:
                is_separator = False
            if is_separator:
                sep = "|" + "|".join([" --- "] * len(header)) + "|"
                lines[j + 1] = sep
            path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            return True
    return False


def main(argv=None) -> int:
    ok = ensure_columns()
    print("afr columns ok" if ok else "afr table missing or unfixable")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
