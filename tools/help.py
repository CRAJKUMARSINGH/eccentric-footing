"""List make targets with their descriptions. Exit 1 if any lacks one."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAKEFILE = ROOT / "Makefile"
TARGET = re.compile(r"^([a-z][a-z-]*):(?!=)")
DESC = "## "


def parse(text):
    out = []
    for line in text.splitlines():
        match = TARGET.match(line)
        if not match:
            continue
        desc = line.split(DESC, 1)[1].strip() if DESC in line else ""
        out.append((match.group(1), desc))
    return out


def missing(entries):
    return [name for name, desc in entries if not desc]


def report(entries, stream=None):
    stream = stream or sys.stdout
    width = max((len(name) for name, _ in entries), default=0)
    for name, desc in entries:
        print(f"  {name.expandtabs():<{width}}  {desc}".rstrip(), file=stream)


def main(argv=None):
    entries = parse(MAKEFILE.read_text(encoding="utf-8"))
    report(entries)
    gaps = missing(entries)
    if gaps:
        print(f"help: no description: {', '.join(gaps)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
