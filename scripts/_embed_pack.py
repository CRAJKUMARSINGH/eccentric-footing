#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Refresh the offline-fallback snapshot embedded in ``make_pack.py``.

Copies the current text of every pack document, deploy asset and starter module
into the ``EMBEDDED`` dict so a lone, copy-pasted ``make_pack.py`` can rebuild
the archive with no repository beside it.

Run from the repo root after editing any of those files:

    python scripts/_embed_pack.py
"""
from __future__ import annotations

import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import make_pack  # noqa: E402  (needs the sys.path shim above)

HEADER = "EMBEDDED: dict[str, str] = {\n"
FOOTER = "}\n"


def build_block(names: list[str]) -> str:
    lines = [HEADER]
    for name in names:
        text = (BASE / name).read_text(encoding="utf-8")
        if not text:
            raise SystemExit(f"refusing to embed an empty file: {name}")
        lines.append(f"    {name!r}: {text!r},\n")
    lines.append(FOOTER)
    return "".join(lines)


def main() -> int:
    names = make_pack.PACK_DOCS + make_pack.DEPLOY_FILES + make_pack.STARTER_FILES
    missing = [n for n in names if not (BASE / n).is_file()]
    if missing:
        raise SystemExit(f"missing source files: {missing}")

    target = BASE / "make_pack.py"
    source = target.read_text(encoding="utf-8")
    lines = source.splitlines(keepends=True)

    try:
        start = next(i for i, line in enumerate(lines)
                     if line.startswith("EMBEDDED: dict[str, str] = "))
    except StopIteration:
        raise SystemExit("EMBEDDED declaration not found in make_pack.py")
    end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "}")

    updated = "".join(lines[:start]) + build_block(names) + "".join(lines[end + 1:])
    target.write_text(updated, encoding="utf-8")
    print(f"embedded {len(names)} files into {target.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
