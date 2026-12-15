"""Remove build output. .venv only with --venv."""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATHS = ["dist", "build", ".pytest_cache", ".ruff_cache", ".mypy_cache"]
GLOBS = ["*.egg-info", "src/*.egg-info", "docs/_build", "**/__pycache__"]


def victims(root=None, venv=False):
    root = Path(root) if root is not None else ROOT
    out = [root / p for p in PATHS if (root / p).exists()]
    for pattern in GLOBS:
        out.extend(p for p in root.glob(pattern) if p.is_dir())
    if venv and (root / ".venv").exists():
        out.append(root / ".venv")
    return sorted(set(out))


def remove(paths, dry_run=False):
    for path in paths:
        try:
            shown = path.relative_to(ROOT)
        except ValueError:
            shown = path
        print(f"{'would remove' if dry_run else 'removing'} {shown}")
        if not dry_run:
            shutil.rmtree(path, ignore_errors=False)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    paths = victims(venv="--venv" in args)
    if not paths:
        print("clean: nothing to remove")
        return 0
    remove(paths, dry_run="--dry-run" in args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
