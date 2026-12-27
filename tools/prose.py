"""Prose checks for the docs. Line rules and document rules, no rewriting."""
import argparse
import sys

from tools import _scope
from tools._prose import check_text, read
from tools._scope import frozen as is_frozen
from tools._scope import generated as is_generated


def check(path):
    return check_text(read(path))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="prose", description="prose checks for the docs")
    ap.add_argument("paths", nargs="*",
                    help="files or directories (default: docs, README.md)")
    ap.add_argument("--check", action="store_true",
                    help="accepted for symmetry; nothing is ever written")
    args = ap.parse_args(argv)
    try:
        files = _scope.resolve(args.paths)
        _, frozen, made = _scope.split(files)
    except _scope.ScopeError as exc:
        print(f"prose: {exc}", file=sys.stderr)
        return 2
    total = 0
    pending = 0
    for path in sorted(files):
        tag = (" [generated]" if is_generated(path)
               else " [frozen]" if is_frozen(path) else "")
        for line, name, message, fixable in check(path):
            where = f"{path}:{line}" if line else str(path)
            review = "" if fixable else " [review]"
            print(f"{where}: {name}: {message}{review}{tag}")
            total += 1
            if not fixable:
                pending += 1
    notes = "".join(f", {len(g)} {w}" for g, w in ((frozen, "frozen"), (made, "generated")) if g)
    tail = f", {pending} for review" if pending else ""
    print(f"{len(files)} file(s){notes}, {total} finding(s){tail}")
    return 1 if total else 0


if __name__ == "__main__":
    raise SystemExit(main())
