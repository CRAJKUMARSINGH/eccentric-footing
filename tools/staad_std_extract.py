"""Reconstruct a STAAD .std input deck from a STAAD.Pro report PDF.

The report echoes every input command as a numbered line ('123. MEMBER
PROPERTY AMERICAN'). Stripping the numbers and page furniture yields the
original .std deck — joints, members, properties, supports, loads and the
concrete-design commands — which strudwin.exe can re-import via
File > Import > STAAD.Pro (.std) File to build a .bld project.

Usage:
    python tools/staad_std_extract.py "DESIGN REPORT 01.pdf" -o JAIN_MANDIR.std
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.staad_report import find_staad_report, pdf_text  # noqa: E402

_NUMBERED = re.compile(r"^\s*(\d+)\.\s+(.*)$")
_HEADER = re.compile(r"^STAAD\s+(SPACE|PLANE)\b", re.I)


def extract_std(text: str) -> str:
    """Return the .std command deck embedded in report text."""
    lines = []
    started = False
    for raw in text.splitlines():
        m = _NUMBERED.match(raw)
        if not m:
            continue
        body = m.group(2).strip()
        if not body:
            continue
        if not started:
            # Capture from the analysis-type command too, so the mandatory
            # 'STAAD SPACE <name>' header is not lost (STRUDS' importer
            # rejects a deck without it — see design-projects/rajat-villa/jinalaya/jinly0.err).
            if _HEADER.match(body) or "JOINT COORDINATES" in body \
                    or "START JOB" in body:
                started = True
            else:
                continue
        lines.append(body)
        if re.match(r"FINISH\b", body):
            break
    # drop the job-info echo lines that are not .std commands
    drop = {"START JOB INFORMATION", "END JOB INFORMATION"}
    out = []
    for ln in lines:
        head = ln.split()[0] if ln.split() else ""
        if ln in drop or head in ("ENGINEER", "DATE"):
            continue
        out.append(ln)
    # STAAD grammar requires the analysis-type command as the first line; hoist
    # it if the report echoed it later, else prepend a default header.
    for i, ln in enumerate(out):
        if _HEADER.match(ln):
            out.insert(0, out.pop(i))
            break
    else:
        out.insert(0, "STAAD SPACE")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf", help="STAAD report PDF or sample folder")
    ap.add_argument("-o", "--out", required=True, help="output .std path")
    args = ap.parse_args(argv)
    src = Path(args.pdf)
    pdf = find_staad_report(src) if src.is_dir() else src
    if pdf is None:
        print(f"no STAAD report PDF found in {src}", file=sys.stderr)
        return 2
    std = extract_std(pdf_text(pdf))
    Path(args.out).write_text(std, encoding="utf-8")
    print(f"wrote {args.out}: {len(std.splitlines())} command lines, "
          f"{len(std)} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
