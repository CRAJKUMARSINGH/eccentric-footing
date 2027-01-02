"""UI test gate (vitest).

Exit codes
----------
0  pass, or skipped because node_modules is absent and --require was not given
1  assertion failures
2  usage/infra â€” no package.json, node or vitest missing, bad argv
3  timeout

Failure names are written to ``ui/gate.json`` so the report can list them.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

EXIT_OK, EXIT_FAIL, EXIT_USAGE, EXIT_TIMEOUT = 0, 1, 2, 5
TIMEOUT_S = 600


def _fail(code: int, msg: str, run_dir: str | None) -> int:
    if run_dir:
        path = os.path.join(run_dir, "ui")
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, "gate.json"), "w", encoding="utf-8") as f:
            json.dump({"code": code, "error": msg, "failures": []}, f, indent=2)
    print(f"gate_ui: {msg}", file=sys.stderr)
    return code


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="gate_ui")
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--require", action="store_true",
                    help="fail instead of skipping when node_modules is absent")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or EXIT_USAGE)

    if not os.path.isfile("ui/package.json"):
        return _fail(EXIT_USAGE, "ui/package.json not found", args.run_dir)
    if not os.path.isdir("ui/node_modules"):
        if args.require:
            return _fail(EXIT_USAGE, "ui/node_modules missing; run npm ci", args.run_dir)
        return _fail(EXIT_OK, "skipped: ui/node_modules missing", args.run_dir)

    out = os.path.join(args.run_dir, "ui", "vitest.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cmd = ["npx", "--no-install", "vitest", "run", "--reporter=json",
           f"--outputFile={out}"]
    try:
        subprocess.run(cmd, cwd="ui", capture_output=True, text=True,
                       timeout=TIMEOUT_S)
    except FileNotFoundError:
        return _fail(EXIT_USAGE, "npx not found", args.run_dir)
    except subprocess.TimeoutExpired:
        return _fail(EXIT_TIMEOUT, f"vitest exceeded {TIMEOUT_S}s", args.run_dir)

    failures = _parse_failures(out)
    with open(os.path.join(args.run_dir, "ui", "gate.json"), "w", encoding="utf-8") as f:
        json.dump({"code": EXIT_FAIL if failures else EXIT_OK,
                   "error": None, "failures": failures[:50]}, f, indent=2)
    for name in failures[:50]:
        print(f"gate_ui: FAIL {name}", file=sys.stderr)
    return EXIT_FAIL if failures else EXIT_OK


def _parse_failures(path: str) -> list[str]:
    """Failing assertion names; an unparseable report counts as one failure."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return ["<vitest produced no parsable report>"]
    return [
        f"{r.get('name', '?')} â€º {a.get('fullName') or a.get('title', '?')}"
        for r in data.get("testResults", [])
        for a in r.get("assertionResults", [])
        if a.get("status") == "failed"
    ]


if __name__ == "__main__":
    sys.exit(main())
