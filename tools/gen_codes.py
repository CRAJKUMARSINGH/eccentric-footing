"""Render ``docs/codes.md`` from the catalogue.

``--check`` exits 1 when the file is stale, ``--write`` rewrites it, ``--hook``
rewrites and stages it for pre-commit. The catalogue is the only source; the
file is never edited by hand.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (str(ROOT), str(ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from struds import codes, messages  # noqa: E402
from tools import _scope  # noqa: E402
from tools._prose import fix_body, read, write  # noqa: E402

OUT = _scope.ROOT / "docs" / "codes.md"

HEADER = """\
# Finding codes

Generated from `struds/codes` by `tools/gen_codes.py`; do not edit.

Every code `struds` can report. Severity is the default; `--strict` may raise
the exit status, never the severity. Rules (R) are report-level; checks (E) are
per-footing.

| Code | Severity | Clause | Title |
| --- | --- | --- | --- |
"""


def render() -> str:
    rows = "".join(
        f"| {c.id} | {c.sev.name} | {c.clause} | {c.title} |\n" for c in codes.ALL
    )
    notes = [c for c in codes.ALL if c.note]
    if not notes:
        return fix_body(HEADER + rows)[0]
    listed = "".join(
        f"- `{c.id}` — `{messages.FORMATTERS[c.id].__name__}`\n" for c in notes
    )
    body = HEADER + rows + "\n## Notes\n\nAppended by `struds/messages.py`:\n\n" + listed
    return fix_body(body)[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="gen_codes", description=__doc__.splitlines()[0])
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail when stale")
    mode.add_argument("--write", action="store_true", help="rewrite the file")
    mode.add_argument("--hook", action="store_true", help="rewrite and stage")
    args = ap.parse_args(argv)

    body = render()
    current = read(OUT) if OUT.exists() else ""

    if body == current:
        print(f"{OUT.name} is current ({len(codes.ALL)} code(s))")
        return 0

    if args.check or not (args.write or args.hook):
        print(f"{OUT.name} is stale; run `make codes`", file=sys.stderr)
        return 1

    write(OUT, body)
    print(f"{OUT.name}: rewritten ({len(codes.ALL)} code(s))")
    if args.hook:
        subprocess.run(["git", "add", "--", str(OUT)], cwd=_scope.ROOT, check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
