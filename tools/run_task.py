#!/usr/bin/env python3
"""Run a Makefile target without GNU make — the Windows single-user path.

A stock Windows box has no ``make``, so the quickstart in AGENTS.md
(``make struds``, ``make verify-fast``, …) would fail there. This executes the
same recipe, reading ``Makefile`` so the commands never drift.

    python tools/run_task.py --list
    python tools/run_task.py preflight
    python tools/run_task.py verify-fast
    python tools/run_task.py wall-confirm ACCEPT="W-01 W-03"

Recipe lines that are plain ``python``/``pytest`` run as-is; the POSIX-isms the
Makefile uses (``mkdir -p``, ``test -s``, ``echo``, ``$(foreach …)``) are
handled here. Variables come from ``NAME=value`` arguments or the environment.
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAKEFILE = ROOT / "Makefile"

TARGET = re.compile(r"^([a-z][a-z-]*):(?!=)")
VAR = re.compile(r"\$\((\w+)\)")
FOREACH_OPEN = "$(foreach"


def parse(text: str) -> dict[str, list[str]]:
    """Return ``target -> [recipe line, …]`` for every target that has one."""
    recipes: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        match = TARGET.match(line)
        if match:
            current = match.group(1)
            recipes.setdefault(current, [])
        elif line.startswith("\t") and current:
            recipes[current].append(line[1:])
        elif line.strip():
            current = None
    return {name: body for name, body in recipes.items() if body}


def _split_top(text: str) -> list[str]:
    """Split on commas that are not inside ``$( … )``."""
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for char in text:
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return parts


def _find_foreach(line: str) -> tuple[int, int] | None:
    """Span of the first ``$(foreach …)``, matched by balanced parentheses."""
    start = line.find(FOREACH_OPEN)
    if start == -1:
        return None
    depth = 0
    for index in range(start, len(line)):
        if line[index] == "(":
            depth += 1
        elif line[index] == ")":
            depth -= 1
            if depth == 0:
                return start, index + 1
    return None


def expand(line: str, variables: dict[str, str]) -> str:
    """Substitute ``$(foreach v,$(LIST),body)`` and ``$(NAME)`` recursively."""
    while True:
        span = _find_foreach(line)
        if span is None:
            break
        start, end = span
        parts = _split_top(line[start + len(FOREACH_OPEN):end - 1])
        var, list_expr, body = (part.strip() for part in parts)
        listed = VAR.fullmatch(list_expr)
        items = variables.get(listed.group(1), "") if listed else ""
        body = " ".join(body.replace(f"$({var})", item) for item in items.split())
        line = line[:start] + body + line[end:]
    previous = None
    while previous != line:
        previous = line
        line = VAR.sub(lambda m: variables.get(m.group(1), ""), line)
    return line


def _execute(text: str) -> int:
    if text.startswith("mkdir -p "):
        for name in text[len("mkdir -p "):].split():
            (ROOT / name).mkdir(parents=True, exist_ok=True)
        return 0
    if text.startswith("test -s "):
        target = ROOT / text[len("test -s "):].strip()
        return 0 if target.is_file() and target.stat().st_size else 1
    if text.startswith("test -f "):
        return 0 if (ROOT / text[len("test -f "):].strip()).is_file() else 1
    if text.startswith("echo "):
        print(text[len("echo "):].strip().strip('"'))
        return 0
    argv = shlex.split(text)
    if argv and argv[0] in ("python", "python3"):
        argv[0] = sys.executable
    return subprocess.run(argv, cwd=ROOT).returncode


def run_line(line: str, variables: dict[str, str]) -> int:
    text = expand(line, variables).strip()
    if not text:
        return 0
    silent = ignore = False
    while text[:1] in ("@", "-"):
        silent = silent or text[0] == "@"
        ignore = ignore or text[0] == "-"
        text = text[1:].lstrip()
    if not silent:
        print(f"+ {text}", file=sys.stderr)
    code = _execute(text)
    return 0 if (code and ignore) else code


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    variables: dict[str, str] = dict(os.environ)
    positional: list[str] = []
    for arg in args:
        if "=" in arg and not arg.startswith("-"):
            key, _, value = arg.partition("=")
            variables[key] = value
        else:
            positional.append(arg)
    recipes = parse(MAKEFILE.read_text(encoding="utf-8"))
    if not positional or positional[0] in ("--list", "-l", "help"):
        for name in recipes:
            print(name)
        return 0
    name = positional[0]
    if name not in recipes:
        print(f"run_task: no target {name!r}; try --list", file=sys.stderr)
        return 2
    for line in recipes[name]:
        code = run_line(line, variables)
        if code:
            print(f"run_task: {name} failed ({code})", file=sys.stderr)
            return code
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
