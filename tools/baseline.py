#!/usr/bin/env python3
"""Capture the pre-hardening baseline. Run once, at the tag, never again silently.

    python -m tools.baseline --write
    python -m tools.baseline --check          # drift against a frozen baseline

The baseline converts "the repo feels fragile" into fragility = f(diff). It is
deliberately expensive and deliberately boring: a full suite run, coverage JSON,
a gate inventory, and a file census. Three of those numbers are quoted in the
programme issue and re-read in week 26.

Dependency note: the original programme snippet drove pytest through
``pytest-json-report`` and ``pytest-cov``. Neither is a declared dependency of
this repo, so the counts are parsed from pytest's own summary line and coverage
degrades to ``null`` when the ``coverage`` package is absent. Both paths stay
honest — a missing plugin is reported, never silently zeroed.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
from datetime import UTC, datetime

from tools._gate import ROOT, fail, ok, write_json

OUT = ROOT / "docs" / "audit" / "baseline.json"
SRC = ROOT / "src" / "struds"

#: pytest's own summary counts, e.g. "1543 passed, 12 skipped in 61.2s".
_COUNT_KEYS = ("passed", "failed", "error", "errors", "skipped", "xfailed",
               "xpassed", "deselected")


def _sha() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True, check=True).stdout.strip()


def _parse_counts(text: str) -> dict:
    """Reduce a pytest run's tail to pass/fail/skip/xfail/error counts."""
    counts = {k: 0 for k in ("passed", "failed", "error", "skipped", "xfailed")}
    summary = None
    for line in text.splitlines():
        if re.search(r"\b\d+\s+(passed|failed|error|skipped|xfailed|xpassed)\b", line):
            summary = line
    if not summary:
        return counts
    for token in re.finditer(r"(\d+)\s+(passed|failed|error|errors|skipped|xfailed|xpassed)",
                             summary):
        n, key = int(token.group(1)), token.group(2)
        if key == "errors":
            key = "error"
        if key in counts:
            counts[key] = n
    return counts


def _pytest() -> dict:
    """One full run, parsed from stdout. Slow and intentional.

    ``addopts`` already carries ``-q``; a second ``-q`` here would make it
    ``-qq``, which suppresses the summary line the parser needs.
    """
    proc = subprocess.run([sys.executable, "-m", "pytest", "tests/",
                           "-p", "no:warnings", "-p", "no:cacheprovider"],
                          cwd=ROOT, capture_output=True, text=True)
    counts = _parse_counts(proc.stdout + "\n" + proc.stderr)
    counts["total"] = (counts["passed"] + counts["failed"] + counts["skipped"]
                       + counts["xfailed"])
    counts["returncode"] = proc.returncode
    return counts


def _coverage() -> dict:
    """Coverage of the solver core, or ``{"percent": None}`` when unavailable."""
    if importlib.util.find_spec("coverage") is None:
        return {"percent": None, "note": "coverage package not installed"}
    cov = ROOT / ".baseline-coverage.json"
    subprocess.run([sys.executable, "-m", "coverage", "run", "--source=src/struds",
                    "-m", "pytest", "tests/", "-q", "-p", "no:warnings",
                    "-p", "no:cacheprovider"],
                   cwd=ROOT, capture_output=True)
    subprocess.run([sys.executable, "-m", "coverage", "json", "-o", str(cov)],
                   cwd=ROOT, capture_output=True)
    if not cov.exists():
        return {"percent": None}
    totals = json.loads(cov.read_text(encoding="utf-8"))["totals"]
    cov.unlink(missing_ok=True)
    return {"percent": round(totals["percent_covered"], 2),
            "statements": totals["num_statements"]}


def _census() -> dict[str, int]:
    return {str(p.relative_to(ROOT)): len(p.read_text(encoding="utf-8").splitlines())
            for p in sorted(SRC.rglob("*.py"))}


def _gates() -> list[str]:
    return sorted(p.stem for p in (ROOT / "tools").glob("gate_*.py"))


def _known_red() -> list[str]:
    path = ROOT / "tests" / "test_strap_gates.py"
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    match = re.search(r"KNOWN_RED\s*=\s*frozenset\(\s*\{([^}]*)\}", text, re.S)
    if not match:
        return []
    return sorted(re.findall(r"[\"']([^\"']+)[\"']", match.group(1)))


def snapshot() -> dict:
    return {
        "schema": 1,
        "captured_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "head": _sha(),
        "tests": _pytest(),
        "coverage": _coverage(),
        "gates": _gates(),
        "census": _census(),
        "known_red": _known_red(),
    }


def compare(frozen: dict, now: dict) -> list[str]:
    problems = []
    t = frozen["tests"]
    n = now["tests"]
    if n["passed"] < t["passed"]:
        problems.append(f"passed {t['passed']} -> {n['passed']} (suite shrank)")
    if n["failed"] > t["failed"]:
        problems.append(f"failed {t['failed']} -> {n['failed']}")
    if frozen["coverage"]["percent"] is not None and (
            now["coverage"]["percent"] or 0) < frozen["coverage"]["percent"] - 1.0:
        problems.append(f"coverage {frozen['coverage']['percent']} -> "
                        f"{now['coverage']['percent']}")
    if len(now["known_red"]) > len(frozen["known_red"]):
        problems.append(f"KNOWN_RED grew {len(frozen['known_red'])} -> "
                        f"{len(now['known_red'])}")
    if set(now["known_red"]) - set(frozen["known_red"]):
        problems.append(f"new KNOWN_RED ids "
                        f"{sorted(set(now['known_red']) - set(frozen['known_red']))}")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    now = snapshot()
    if args.write:
        write_json(OUT, now)
        t = now["tests"]
        print(f"  tests: {t['passed']} passed, {t['failed']} failed, "
              f"{t['skipped']} skipped, {t['xfailed']} xfailed",
              file=sys.stderr)
        return ok(f"wrote {OUT.relative_to(ROOT)} at {now['head'][:8]} — "
                  f"tag it before any hardening lands")
    if not OUT.exists():
        return fail("no baseline — run --write at the pre-hardening tag")
    problems = compare(json.loads(OUT.read_text(encoding="utf-8")), now)
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} regression(s)") if problems else ok("no regression vs baseline")


if __name__ == "__main__":
    raise SystemExit(main())
