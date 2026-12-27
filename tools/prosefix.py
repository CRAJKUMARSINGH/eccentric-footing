"""Mechanical prose fixes. Dry by default; --write applies."""
import argparse
import subprocess
import sys

from tools import _scope
from tools._prose import apply_line, fix_body, read, write

__all__ = ["fix", "fix_body", "main", "apply"]

apply = apply_line


def fix(path):
    return fix_body(read(path))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="prosefix", description="mechanical prose fixes")
    ap.add_argument("paths", nargs="*",
                    help="files or directories (default: docs, README.md)")
    ap.add_argument("--write", action="store_true", help="apply instead of reporting")
    ap.add_argument("--hook", action="store_true",
                    help="apply, re-stage, and exit 0 for pre-commit")
    args = ap.parse_args(argv)
    write_ = args.write or args.hook
    try:
        files, frozen, made = _scope.split(_scope.resolve(args.paths))
    except _scope.ScopeError as exc:
        print(f"prosefix: {exc}", file=sys.stderr)
        return 2
    total = 0
    pending = 0
    touched = []
    for path in sorted(files):
        body, n, review = fix(path)
        if not n:
            if review:
                print(f"{path}: {review} finding(s) for review")
                pending += review
            continue
        total += n
        pending += review
        touched.append(path)
        tail = f", {review} for review" if review else ""
        print(f"{path}: {n} line(s){tail}")
        if write_:
            write(path, body)
    if args.hook and touched:
        subprocess.run(["git", "add", "--", *map(str, touched)],
                       cwd=_scope.ROOT, check=False)
        print(f"prosefix: staged {len(touched)} file(s)")
    if frozen:
        print(f"{len(frozen)} frozen file(s) skipped: {' '.join(p.name for p in frozen)}")
    if made:
        print(f"{len(made)} generated file(s) skipped: {' '.join(p.name for p in made)}")
    print(f"{total} line(s) {'fixed' if write_ else 'to fix'}")
    if pending:
        print(f"{pending} finding(s) need review")
    return 0 if write_ or not (total or pending) else 1


if __name__ == "__main__":
    raise SystemExit(main())
