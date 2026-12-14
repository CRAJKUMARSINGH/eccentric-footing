"""Run the repository's verification phases from any working directory."""
import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PHASES = {
    "lint": ("ruff", "check", "src/struds", "tools"),
    "docs": ("tools.gen_clauses", "--check"),
    "test": ("pytest", "tests"),
    "packaged-test": ("pytest", "tests"),
}
DEPENDENCIES = {"lint": "ruff", "test": "pytest", "packaged-test": "pytest"}
PACKAGED_ROOT = ROOT / "struds-design-automation"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", action="append", choices=PHASES,
                        help="run the selected phase; repeat to select several")
    args = parser.parse_args(argv)
    selected = [name for name in PHASES if not args.phase or name in args.phase]
    missing = [module for name, module in DEPENDENCIES.items()
               if name in selected and importlib.util.find_spec(module) is None]
    if missing:
        parser.error(f"missing {', '.join(missing)}; install the root project with its dev extra")
    failures = []
    for name in selected:
        print(f"Checking {name}", file=sys.stderr, flush=True)
        directory = PACKAGED_ROOT if name == "packaged-test" else ROOT
        result = subprocess.run(
            [sys.executable, "-m", *PHASES[name]], cwd=directory, check=False
        )
        if result.returncode:
            failures.append(f"{name} ({result.returncode})")
    if failures:
        print("Failed phases: " + ", ".join(failures), file=sys.stderr)
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
