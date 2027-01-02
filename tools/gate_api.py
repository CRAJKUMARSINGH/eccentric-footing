#!/usr/bin/env python3
"""API gate: frozen surface, snapshot diff against the merge-base, version rule.

    python -m tools.gate_api --check
    python -m tools.gate_api --update        # same commit as the version bump

The snapshot is taken from the *effective* ``struds.api`` surface (what a
caller can import), not from the re-export modules' syntax trees, so the
facade layout can change freely while the exported contract stays pinned.

Classification is mechanical: an added symbol, field or enum member is minor;
a removal or a type change is major.  A diff with no version change is red; a
minor bump carrying a breaking diff is red.
"""
from __future__ import annotations

import argparse
import dataclasses
import enum
import inspect
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tools._gate import ROOT as R  # noqa: E402  (after sys.path setup)
from tools._gate import fail, ok, write_json  # noqa: E402

SNAPSHOT = R / "docs" / "audit" / "api_snapshot.json"

SKIP_NAMES = {"API_VERSION", "__all__", "__builtins__", "__doc__", "__file__",
              "__loader__", "__name__", "__package__", "__path__", "__spec__",
              "__cached__", "__version__"}


def _load_api():
    import struds.api as api
    return api


def _symbol_shape(obj) -> dict:
    if dataclasses.is_dataclass(obj):
        fields = {}
        for f in dataclasses.fields(obj):
            fields[f.name] = {
                "type": _ann(f.type),
                "default": "REQUIRED" if f.default is dataclasses.MISSING
                and f.default_factory is dataclasses.MISSING else "optional",
            }
        return {"kind": "class", "fields": fields, "members": [],
                "frozen": bool(obj.__dataclass_params__.frozen),
                "slots": bool(getattr(obj, "__slots__", None) is not None)}
    if isinstance(obj, type) and issubclass(obj, enum.Enum):
        return {"kind": "enum", "fields": {}, "members": sorted(m.name for m in obj),
                "frozen": True, "slots": True}
    if callable(obj):
        try:
            params = list(inspect.signature(obj).parameters)
        except (TypeError, ValueError):
            params = []
        return {"kind": "function", "params": params, "fields": {}, "members": []}
    return {"kind": "value", "fields": {}, "members": []}


def _ann(t) -> str:
    return t if isinstance(t, str) else getattr(t, "__name__", str(t))


def symbols() -> dict:
    api = _load_api()
    out: dict[str, dict] = {}
    for name in sorted(vars(api)):
        if name in SKIP_NAMES or name.startswith("_") or name == "API_VERSION":
            continue
        obj = getattr(api, name)
        if inspect.ismodule(obj) or name == "annotations":
            continue
        shape = _symbol_shape(obj)
        if shape["kind"] == "value":
            continue
        out[name] = shape
    return out


def version() -> tuple[int, int] | None:
    api = _load_api()
    v = getattr(api, "API_VERSION", None)
    return tuple(v) if isinstance(v, (tuple, list)) else None


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=R, capture_output=True,
                          text=True).stdout


def _base() -> str | None:
    ref = os.environ.get("GATE_BASE") or "origin/main"
    return _git("merge-base", "HEAD", ref).strip() or None


_OPTIONAL = re.compile(r"\bOptional\[([^\[\]]+)\]")


def _canon(t: str) -> str:
    """One spelling per type, so a respelling is not reported as a change.

    ``_Optional[float]`` and ``float | None`` are the same contract, as are
    ``_Sequence[str]`` and ``Sequence[str]`` (a private import alias). Without
    this, a formatter rewriting annotations reads as a breaking API change.
    """
    t = re.sub(r"\b_(?=[A-Z])", "", str(t)).replace("typing.", "")
    while True:
        new = _OPTIONAL.sub(lambda m: f"{m.group(1)} | None", t)
        if new == t:
            break
        t = new
    return re.sub(r"\s+", " ", t).strip()


def classify(old: dict, new: dict) -> tuple[list[str], list[str]]:
    add, brk = [], []
    for name in sorted(set(old) - set(new)):
        brk.append(f"removed {name}")
    for name in sorted(set(new) - set(old)):
        add.append(f"added {name}")
    for name in sorted(set(old) & set(new)):
        o, n = old[name], new[name]
        if o["kind"] != n["kind"]:
            brk.append(f"{name}: {o['kind']} -> {n['kind']}")
            continue
        for m in sorted(set(o.get("members", [])) - set(n.get("members", []))):
            brk.append(f"{name}: member {m} removed")
        for m in sorted(set(n.get("members", [])) - set(o.get("members", []))):
            add.append(f"{name}: member {m} added")
        for f in sorted(set(o.get("fields", {})) - set(n.get("fields", {}))):
            brk.append(f"{name}: field {f} removed")
        for f in sorted(set(n.get("fields", {})) - set(o.get("fields", {}))):
            add.append(f"{name}: field {f} added")
        for f in sorted(set(o.get("fields", {})) & set(n.get("fields", {}))):
            if _canon(o["fields"][f]["type"]) != _canon(n["fields"][f]["type"]):
                brk.append(f"{name}: field {f} type "
                           f"{o['fields'][f]['type']} -> {n['fields'][f]['type']}")
        if o["kind"] == "function" and o.get("params") != n.get("params"):
            brk.append(f"{name}: signature changed")
    return add, brk


def check() -> list[str]:
    now = symbols()
    problems = [f"{n}: not frozen" for n, s in now.items()
                if s["kind"] == "class" and not s["frozen"]]
    now_v = version()
    if now_v is None:
        return problems + ["API_VERSION missing or not a (major, minor) pair"]
    base = _base()
    if base is None:
        return problems + ["no merge-base (shallow clone?) — set GATE_BASE"]
    raw = _git("show", f"{base}:{SNAPSHOT.relative_to(R)}")
    if not raw.strip():
        # No snapshot at the merge-base: the snapshot lands with this change.
        return problems
    old = json.loads(raw)
    old_v = tuple(old["version"])
    add, brk = classify(old["symbols"], now)
    if not add and not brk:
        if now_v != old_v:
            problems.append(f"API_VERSION {old_v} -> {now_v} with no surface change")
        return problems
    if now_v == old_v:
        return problems + ["surface changed with no API_VERSION bump"]
    if brk and now_v[0] <= old_v[0]:
        return problems + [f"breaking change needs a major bump, have {now_v}"]
    if now_v < old_v:
        problems.append(f"API_VERSION went backwards: {old_v} -> {now_v}")
    problems += brk
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--update", action="store_true")
    args = ap.parse_args(argv)
    if args.update:
        v = version()
        if v is None:
            return fail("API_VERSION missing")
        write_json(SNAPSHOT, {"schema": 1, "version": list(v), "symbols": symbols()})
        return ok(f"snapshot at {v}")
    problems = check()
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} API problem(s)") if problems else \
        ok(f"API {version()} consistent with base")


if __name__ == "__main__":
    sys.exit(main())
