"""Run every check. Never stops early; fails at the end if anything failed.

`--phase NAME` (repeatable) selects a subset, `--all` runs everything,
`--list` indexes the phases. Bare runs all phases in order.
"""
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPES = ["docs", "README.md"]
CODE = ["src/struds", "tools"]

PACKAGED = ROOT / "struds-design-automation"

PHASES = [
    ("lint", [sys.executable, "-m", "ruff", "check", *CODE], ROOT),
    ("docs", [sys.executable, "-m", "tools.gen_clauses", "--check"], ROOT),
    ("codes-doc", [sys.executable, "-m", "tools.gen_codes", "--check"], ROOT),
    ("docs-links", [sys.executable, "-m", "tools.docs", "--check"], ROOT),
    ("prose", [sys.executable, "-m", "tools.prose", *SCOPES], ROOT),
    ("repo", [sys.executable, "-m", "tools.gate_repo"], ROOT),
    ("runbook", [sys.executable, "-m", "tools.runbook_gate"], ROOT),
    ("design", [sys.executable, "-m", "tools.design_lint", "--check"], ROOT),
    ("gate-api", [sys.executable, "-m", "tools.gate_api", "--check"], ROOT),
    ("gate-units", [sys.executable, "-m", "tools.gate_units", "--check"], ROOT),
    ("gate-golden", [sys.executable, "-m", "tools.gate_golden", "--check"], ROOT),
    ("gate-tolerance", [sys.executable, "-m", "tools.gate_tolerance"], ROOT),
    ("drawings", [sys.executable, "-m", "tools.gate_drawings"], ROOT),
    ("pragma", [sys.executable, "-m", "tools.gate_pragma"], ROOT),
    ("session", [sys.executable, "-m", "tools.gate_session"], ROOT),
    ("matrix", [sys.executable, "-m", "tools.gate_session_matrix"], ROOT),
    ("changelog", [sys.executable, "-m", "tools.changelog", "check"], ROOT),
    ("pack-sync", [sys.executable, "-m", "pytest", "tests/test_pack_sync.py", "-q"], ROOT),
    ("nav", [sys.executable, "-m", "pytest", "tests/test_nav_contract.py", "-q"], ROOT),
    ("test", [sys.executable, "-m", "pytest", "tests/", "-q"], ROOT),
    ("test-slow", [sys.executable, "-m", "pytest", "tests/", "-m", "slow", "--slow", "-q"], ROOT),
    # Patch 011 E7: ``-m struds`` — without it this phase re-ran the entire
    # suite (the ``test`` phase, ~12-17 min) with the desktop tests appended.
    ("test-struds", [sys.executable, "-m", "pytest", "tests/", "-q",
                     "-m", "struds", "--live-struds"], ROOT),
    ("harness", [sys.executable, "-m", "pytest", "tests/test_harness_contract.py", "-q"], ROOT),
    ("packaged-test", [sys.executable, "-m", "pytest", "tests/", "-q"], PACKAGED),
    ("gate", [sys.executable, "-m", "tools.gate_repo"], ROOT),
    ("gate-footing", [sys.executable, "-m", "tools.gate_footing"], ROOT),
    ("e2e", [sys.executable, "-m", "pytest", "tests/", "-m", "e2e", "--slow", "-q"], ROOT),
]

MODULES = {"struds": "struds not importable",
           "struds.cli": "console script missing — reinstall with 'make rebootstrap'"}

#: Phases that need a host capability. Exit code 5 means "no desktop" (conftest
#: message: "strudwin.exe not found"), which is a skip, not a failure, so a
#: machine without STRUDS can still run ``verify --all``.
OPTIONAL = {"test-struds"}

EXIT_PREFLIGHT = 2


def _resolve(cmd: list[str]) -> str | None:
    """Why ``cmd`` cannot run, or ``None``. Checks the executable, not the args."""
    exe = cmd[0]
    if exe == sys.executable:
        return None
    if os.sep in exe or Path(exe).is_absolute():
        return None if Path(exe).exists() else f"{exe} is missing"
    return None if shutil.which(exe) else f"{exe} is not on PATH"


def preflight():
    if sys.version_info < (3, 11):  # noqa: UP036 - runtime guard for fresh clones
        return f"python 3.11+ required, got {sys.version.split()[0]}"
    for name, why in MODULES.items():
        if importlib.util.find_spec(name) is None:
            return f"{why} — run 'make bootstrap'"
    if importlib.util.find_spec("ruff") is None:
        return "dev extra missing — run 'make bootstrap'"
    # derived from PHASES: a new phase cannot skip its own binary check
    for _, cmd, _ in PHASES:
        why = _resolve(cmd)
        if why:
            return f"{why} — run 'pip install -e .'"
    return None


def run(name, cmd, cwd):
    proc = subprocess.run(cmd, capture_output=True, text=True, cwd=cwd)
    return name, proc.returncode, proc.stdout + proc.stderr


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", action="append", choices=[p[0] for p in PHASES],
                        help="run only the named phase; repeat to select several")
    parser.add_argument("--all", action="store_true", help="every phase (the default)")
    parser.add_argument("--list", action="store_true", help="index the phases and exit")
    args = parser.parse_args(argv)
    if args.list:
        for name, _, cwd in PHASES:
            print(f"{name:15s} cwd={cwd.relative_to(ROOT) or '.'}")
        return 0
    if args.phase:
        wanted = set(args.phase)
        phases = [p for p in PHASES if p[0] in wanted]
    else:
        # ``gate`` is an alias for ``repo`` kept for ``Makefile --phase gate``;
        # avoid running tools.gate_repo twice during a full run.
        phases = [p for p in PHASES if p[0] != "gate"]
    problem = preflight()
    if problem:
        print(f"verify: {problem}", file=sys.stderr)
        return EXIT_PREFLIGHT
    results = []
    for name, cmd, cwd in phases:
        print(f"── {name}", file=sys.stderr, flush=True)
        t0 = time.monotonic()
        result = run(name, cmd, cwd)
        elapsed = time.monotonic() - t0
        # Exit 5 alone is ambiguous: it is also pytest's "no tests collected",
        # so a misspelled marker would masquerade as a skip. Require the
        # conftest's wording before downgrading to success.
        if (name in OPTIONAL and result[1] == 5
                and "strudwin.exe not found" in result[2]):
            result = (name, 0, result[2] + f"\n[skipped: {name} needs strudwin.exe]")
        print(f"   {name}: rc={result[1]} ({elapsed:.1f}s)", file=sys.stderr, flush=True)
        results.append(result)
    failed = [name for name, code, _ in results if code]
    for name, code, out in results:
        if code:
            body = out.rstrip() or f"(exited {code} with no output)"
            print(f"\n=== {name} failed ===\n{body}")
    if failed:
        print(f"\n{len(failed)} phase(s) failed: {', '.join(failed)}")
        return 1
    print(f"{len(results)} phase(s) passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
