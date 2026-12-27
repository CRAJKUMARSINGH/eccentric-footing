"""Scaffold a new AFR row: prose section + machine-table row.

Usage: python tools/afr_new.py AFR-11 "short title" [--status OPEN]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REGISTER = Path("AUTOMATION_FAILURE_REGISTER.md")
TEMPLATE = Path("docs/AFR_TEMPLATE.md")


def next_id(text: str) -> str:
    ids = [int(m.group(1)) for m in re.finditer(r"AFR-(\d+)", text)]
    return f"AFR-{max(ids, default=0) + 1:02d}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("title", nargs="?", default="New automation failure")
    ap.add_argument("--status", default="OPEN")
    ap.add_argument("--id", default=None)
    args = ap.parse_args(argv)

    text = REGISTER.read_text(encoding="utf-8")
    afr_id = args.id or next_id(text)
    section = TEMPLATE.read_text(encoding="utf-8") if TEMPLATE.exists() else ""
    section = section.replace("AFR-NN", afr_id).replace("<title>", args.title)

    # append prose section before the machine-readable table if present
    marker = "## Machine-readable regression table"
    if marker in text:
        text = text.replace(marker, section.rstrip() + "\n\n" + marker, 1)
    else:
        text = text.rstrip() + "\n\n" + section

    # append table row after the table header separator
    row = f"| {afr_id} | {args.title} | {args.status} |  |  |  |  |"
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip().startswith("|") and "ID" in line and "Symptom" in line:
            # find separator then insert after it
            j = i + 1
            while j < len(lines) and not re.match(r"^\|[\s\-|]+\|$", lines[j].strip()):
                j += 1
            lines.insert(j + 1, row)
            break
    REGISTER.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"added {afr_id}: {args.title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
