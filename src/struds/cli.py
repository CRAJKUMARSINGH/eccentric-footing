#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""struds CLI — parse | check | version
Usage:
    struds parse  <file>   — show parse tree
    struds check  <file>   — validate + IS 456 semantic checks
    struds version         — print version
"""
import sys
from pathlib import Path


def cmd_parse(args):
    from struds.parser import parse_safe
    path = Path(args[0]) if args else None
    text = path.read_text(encoding="utf-8") if path else sys.stdin.read()
    tree, err = parse_safe(text)
    if err:
        print(f"PARSE ERROR:\n{err}", file=sys.stderr)
        sys.exit(1)
    print(tree.pretty())


def cmd_check(args):
    """Parse + semantic validate, print diagnostics, exit 1 on errors."""
    from struds.parser import parse_safe
    from struds.ir import transform, validate_all
    path = Path(args[0]) if args else None
    text = path.read_text(encoding="utf-8") if path else sys.stdin.read()
    tree, err = parse_safe(text)
    if err:
        print(f"PARSE ERROR:\n{err}", file=sys.stderr)
        sys.exit(1)
    nodes = transform(tree)
    diags = validate_all(nodes)
    errors = [d for d in diags if d.sev.value == "ERROR"]
    warns  = [d for d in diags if d.sev.value == "WARN"]
    for d in diags:
        print(d)
    if errors:
        print(f"\nFAIL — {len(errors)} error(s), {len(warns)} warning(s)")
        sys.exit(1)
    print(f"OK — {len(nodes)} node(s), 0 errors, {len(warns)} warning(s)")
    sys.exit(0)


def cmd_version(_):
    from struds import __version__
    print(f"struds {__version__}")


CMDS = {"parse": cmd_parse, "check": cmd_check, "version": cmd_version}


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print("Usage: struds <parse|check|version> [file]")
        sys.exit(0)
    cmd = argv[0].lower()
    if cmd not in CMDS:
        print(f"Unknown command: {cmd!r}. Valid: {', '.join(CMDS)}")
        sys.exit(1)
    CMDS[cmd](argv[1:])


if __name__ == "__main__":
    main()

