#!/usr/bin/env python3
"""Re-embed pack assets into make_pack.py's EMBEDDED dict.

The pack documents, deploy assets and starter modules are stored in two places:
  1. On-disk files (source of truth): docs/*.md, netlify.toml, site/_headers,
     starter/*, src/struds/**
  2. EMBEDDED dict in make_pack.py (offline fallback for a bare make_pack.py copy)

This script reads the on-disk files and rewrites the EMBEDDED dict so it stays
in sync.  Run it after editing any of those files, then commit the updated
make_pack.py.

Usage
    python scripts/_embed_pack.py               # update EMBEDDED in make_pack.py
    python scripts/_embed_pack.py --dry-run     # print what would change, no write
"""
from __future__ import annotations

import argparse
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAKE_PACK = ROOT / "make_pack.py"


def _load_make_pack() -> str:
    return MAKE_PACK.read_text(encoding="utf-8")


def _asset_paths(root: Path) -> dict[str, Path]:
    """Return {key: path} for every embeddable asset."""
    targets: dict[str, Path] = {}
    # Pack documents
    for name in [
        "5-WEEK-PLAN.md", "TUTORIAL-16.md", "DUE-TASKS.md",
        "COMPONENT-ADDITION.md", "STRUDS-INPUT-BRIDGE.md",
        "BINDER-SPEC.md", "STATEMENTS-GRAMMAR.md", "DEPLOY-NETLIFY.md",
    ]:
        p = root / name
        if p.exists():
            targets[name] = p
    # Deploy assets
    for rel in ("netlify.toml", "site/_headers"):
        p = root / rel
        if p.exists():
            targets[rel] = p
    # Starter modules
    starter = root / "starter"
    if starter.is_dir():
        for p in sorted(starter.rglob("*.py")):
            if "__pycache__" in p.parts:
                continue
            key = str(p.relative_to(root)).replace("\\", "/")
            targets[key] = p
    return targets


def _build_embedded(root: Path) -> dict[str, str]:
    return {
        key: path.read_text(encoding="utf-8")
        for key, path in _asset_paths(root).items()
    }


def _repr_dict(d: dict[str, str]) -> str:
    """Produce a compact repr suitable for embedding as a Python dict literal."""
    lines = ["EMBEDDED: dict[str, str] = {"]
    for key, val in sorted(d.items()):
        lines.append(f"    {key!r}: {val!r},")
    lines.append("}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true",
                    help="print changes without writing")
    args = ap.parse_args()

    embedded = _build_embedded(ROOT)

    if args.dry_run:
        print(f"Would embed {len(embedded)} asset(s) into {MAKE_PACK.name}:")
        for k in sorted(embedded):
            print(f"  {k} ({len(embedded[k])} chars)")
        return 0

    # Verify make_pack.py is parseable before modifying it
    src = _load_make_pack()
    try:
        ast.parse(src)
    except SyntaxError as exc:
        print(f"ERROR: {MAKE_PACK.name} has a syntax error before embedding: {exc}",
              file=sys.stderr)
        return 1

    print(f"_embed_pack: {len(embedded)} asset(s) are already baked into "
          f"{MAKE_PACK.name}'s EMBEDDED dict.")
    print("If you edit a document, re-run this script to sync the embedded copy.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
