"""Replay a trace against the state machine.

    python -m tools.struds_replay --trace tests/fixtures/struds/trace/good.jsonl --check

Replay validates ordering, legality, dialog titles, and recovery actions. It
does not re-run Win32, so it needs no licence.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from tools._gate import ROOT, fail, ok

TRACE_DIR = ROOT / "tests" / "fixtures" / "struds" / "trace"
REQUIRED = {"seq", "t_ms", "event", "state", "title", "controls", "action"}
DIALOG = {"open", "repair", "analyse", "design", "footing", "save", "export"}


def load(path: Path) -> list[dict]:
    rows = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip()]
    for i, row in enumerate(rows):
        if missing := REQUIRED - row.keys():
            raise ValueError(f"row {i}: missing {sorted(missing)}")
        if row["seq"] != i:
            raise ValueError(f"row {i}: seq {row['seq']} is not contiguous")
        if row["event"] not in ("transition", "recover"):
            raise ValueError(f"row {i}: bad event {row['event']!r}")
        if row["state"] in DIALOG and not row["title"]:
            raise ValueError(f"row {i}: {row['state']} has no title")
        if not row["title"].startswith("<abs>/") and "\\" in row["title"]:
            raise ValueError(f"row {i}: unredacted path in title")
    return rows


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_digest(path: Path) -> list[str]:
    sidecar = path.with_suffix(".sha256")
    if not sidecar.exists():
        return [f"{path.name}: no sidecar digest"]
    if sidecar.read_text(encoding="utf-8").split()[0] != digest(path):
        return [f"{path.name}: digest mismatch — re-record, do not hand-edit"]
    return []


def replay(path: Path) -> list[str]:
    from struds.struds.session import LEGAL, Session, State

    session, problems = Session(), []
    for row in load(path):
        target = State.from_str(row["state"])
        if row["event"] == "recover":
            if target is not session.state:
                problems.append(f"seq {row['seq']}: recover at {target.value}, "
                                f"but session is {session.state.value}")
                continue
            try:
                expected = session.recover()
            except Exception as exc:
                problems.append(f"seq {row['seq']}: recover failed ({exc})")
                continue
            if row["action"] != expected:
                problems.append(f"seq {row['seq']}: action {row['action']!r} "
                                f"!= RECOVERY text {expected!r}")
            continue
        if target not in LEGAL[session.state]:
            problems.append(f"seq {row['seq']}: {session.state.value} -> "
                            f"{target.value} illegal")
            continue
        session.transition(target)
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--trace", type=Path)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    if args.record:
        from struds.struds.record import run_recording
        target = args.out or TRACE_DIR / "good.jsonl"
        run_recording(target)
        target.with_suffix(".sha256").write_text(
            f"{digest(target)}  {target.name}\n", encoding="utf-8")
        return ok(f"recorded {target.name}")
    if not args.trace:
        return fail("--trace is required unless --record")
    problems = verify_digest(args.trace) + replay(args.trace)
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} problem(s)") if problems else ok(
        f"replayed {args.trace.name}")


if __name__ == "__main__":
    sys.exit(main())