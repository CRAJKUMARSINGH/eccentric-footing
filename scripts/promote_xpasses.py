#!/usr/bin/env python3
"""Promote XPASSing tests to ordinary tests.

An ``xpass`` is a test marked ``xfail`` that now passes: previously-broken
behaviour that works. Left alone the mark silently tolerates a future
regression, so xpasses are debt.

Order of operations, nothing written until every step is clean:

1. collect the xpass node ids from a real run;
2. re-run each one alone -- an xpass that disappears in isolation is an
   order-dependent flake and stays marked;
3. strip the ``xfail`` decorator, and for the gate wrapper drop the id out of
   ``KNOWN_RED``.

Dry run by default. ``--write`` applies. Afterwards: run the suite, then
verify ``xfail_strict = true`` is set in pyproject.toml.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATES = ROOT / "tests" / "test_strap_gates.py"

XFAIL = re.compile(r"^\s*@pytest\.mark\.xfail\b")
DEF = re.compile(r"^(\s*)(?:async\s+)?def\s+(\w+)\s*\(")


def _pytest(*args):
    return subprocess.run([sys.executable, "-m", "pytest", *args, "--tb=no",
                           "-p", "no:cacheprovider"],
                          cwd=ROOT, capture_output=True, text=True)


def xpasses(tests):
    """Return node ids that XPASS in a full run."""
    out = _pytest(tests, "-q", "-rX").stdout
    return [ln.split()[1] for ln in out.splitlines() if ln.startswith("XPASS")]


def confirmed(node_ids):
    """Return node ids that pass when run alone (not order-dependent flakes).

    Uses ``--runxfail`` so the xfail mark is ignored and the test runs
    normally. returncode 0 means the test passed on its own merits.
    An xfail-in-isolation also returns 0 without ``--runxfail``, which is
    why we need the flag here.
    """
    kept = []
    for nid in node_ids:
        result = _pytest(nid, "-q", "--runxfail")
        if result.returncode == 0:
            kept.append(nid)
        else:
            print(f"  flaky (fails alone), left marked: {nid}")
    return kept


def _balanced(text):
    return text.count("(") - text.count(")")


def strip_decorators(path, names):
    """Remove ``@pytest.mark.xfail`` immediately above ``def <name>``."""
    lines = path.read_text(encoding="utf-8").splitlines(True)
    out, pending, removed = [], [], []
    i = 0
    while i < len(lines):
        line = lines[i]
        if XFAIL.match(line):
            block = [line]
            while _balanced("".join(block)) > 0 and i + 1 < len(lines):
                i += 1
                block.append(lines[i])
            pending.append(block)
            i += 1
            continue
        match = DEF.match(line)
        if match:
            hit = match.group(2) in names
            for block in pending:
                if hit:
                    removed.append(block[0].strip())
                else:
                    out.extend(block)
            pending.clear()
            out.append(line)
            i += 1
            continue
        if line.strip() and not line.lstrip().startswith("#"):
            for block in pending:
                out.extend(block)
            pending.clear()
        out.append(line)
        i += 1
    for block in pending:
        out.extend(block)
    path.write_text("".join(out), encoding="utf-8")
    return removed


def strip_known_red(ids):
    text = GATES.read_text(encoding="utf-8")
    for gid in ids:
        text = re.sub(rf'^\s*"{gid}",\s*\n', "", text, flags=re.M)
    GATES.write_text(text, encoding="utf-8")


def dirty(paths):
    proc = subprocess.run(["git", "status", "--porcelain", "--", *map(str, paths)],
                          cwd=ROOT, capture_output=True, text=True)
    return proc.returncode == 0 and proc.stdout.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tests", default="tests", help="test path to scan")
    ap.add_argument("--write", action="store_true", help="apply (default: dry run)")
    ap.add_argument("--force", action="store_true", help="write over a dirty tree")
    args = ap.parse_args(argv)

    found = xpasses(args.tests)
    if not found:
        print("no xpasses")
        return 0
    print(f"{len(found)} xpass(es); confirming each in isolation")
    keep = confirmed(found)
    if not keep:
        print("none survived isolation -- all order-dependent, nothing to do")
        return 1

    by_file = {}
    gate_ids = []
    for nid in keep:
        path, _, name = nid.partition("::")
        name = name.split("[")[0]
        by_file.setdefault(path, set()).add(name)
        if path.endswith("test_strap_gates.py") and "[" in nid:
            gate_ids.append(nid.split("[", 1)[1].rstrip("]"))

    targets = [Path(p) for p in by_file] + ([GATES] if gate_ids else [])
    if args.write and not args.force and dirty(targets):
        print("target files are dirty -- commit or pass --force")
        return 2

    unhandled = []
    for path, names in by_file.items():
        p = Path(path)
        if not args.write:
            print(f"{path}: would strip xfail from {', '.join(sorted(names))}")
            continue
        removed = strip_decorators(p, names)
        for name in sorted(names - {n.split("(")[0] for n in removed}):
            unhandled.append(f"{path}::{name}")
        print(f"{path}: stripped {len(removed)}")

    if gate_ids:
        if args.write:
            strip_known_red(gate_ids)
        print(f"{GATES.name}: {'removed' if args.write else 'would remove'} "
              f"{len(gate_ids)} KNOWN_RED entr(ies)")

    for item in unhandled:
        print(f"  class-level or dynamic xfail, strip by hand: {item}")
    if not args.write:
        print("\ndry run -- re-run with --write")
    else:
        print("\nnow: pytest tests -q, then confirm xfail_strict = true in pyproject.toml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
