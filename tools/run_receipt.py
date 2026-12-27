"""Write and verify a run receipt.

    python -m tools.run_receipt --write output/runs/<utc> --phases LAUNCH,OPEN
    python -m tools.run_receipt --plan  output/runs/<utc> --phases LAUNCH
    python -m tools.run_receipt --verify output/runs/<utc>

A receipt makes a run checkable after the fact and a partial run obviously
incomplete. ``--plan`` writes a ``dry_run`` receipt and hashes nothing.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from tools._gate import ROOT, fail, ok

PHASES = ("LAUNCH", "OPEN", "ANALYSE", "DESIGN", "FOOTING", "SAVE", "EXPORT")
MANIFEST = "manifest.json"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _phases(value: str) -> list[str]:
    got = [p.strip().upper() for p in value.split(",") if p.strip()]
    unknown = sorted(set(got) - set(PHASES))
    if unknown:
        raise argparse.ArgumentTypeError(f"unknown phases {unknown}")
    return got


def _head() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT,
                              capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return ""


def _base(run_dir: Path, *, mode: str, declared: list[str], argv: list[str],
          trace: Path | None) -> dict:
    reached = sorted({p.name for p in run_dir.glob("*") if p.is_dir()
                      and p.name.upper() in PHASES}) if run_dir.exists() else []
    return {
        "mode": mode,
        "head": _head(),
        "written_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "tool": Path(sys.argv[0]).stem,
        "argv": argv,
        "trace": ({"name": trace.name, "sha256": _sha(trace)} if trace else None),
        "phases_declared": declared,
        "phases_reached": reached,
        "missing_phases": [p for p in declared if p not in reached],
    }


def write(run_dir: Path, *, declared: list[str], argv: list[str] | None = None,
          trace: Path | None = None) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    data = _base(run_dir, mode="run", declared=declared, argv=argv or [], trace=trace)
    data["artefacts"] = [
        {"path": str(p.relative_to(run_dir)), "sha256": _sha(p),
         "size": p.stat().st_size}
        for p in sorted(run_dir.rglob("*"))
        if p.is_file() and p.name != MANIFEST]
    data["verdict"] = "pass" if not data["missing_phases"] else "fail"
    out = run_dir / MANIFEST
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return out


def plan(run_dir: Path, *, declared: list[str], argv: list[str] | None = None) -> Path:
    """Dry run: no directory created, nothing hashed."""
    data = _base(run_dir, mode="dry_run", declared=declared, argv=argv or [],
                 trace=None)
    data["planned"] = declared
    data["artefacts"] = []
    data["verdict"] = "planned"
    out = run_dir / MANIFEST
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return out


def verify(run_dir: Path) -> list[str]:
    path = run_dir / MANIFEST
    if not path.exists():
        return ["no manifest.json"]
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    if data.get("mode") not in ("run", "dry_run"):
        problems.append(f"bad mode {data.get('mode')!r}")
    for entry in data.get("artefacts", []):
        if entry["path"] == MANIFEST:
            problems.append("manifest.json lists itself")
        target = run_dir / entry["path"]
        if not target.exists():
            problems.append(f"missing artefact {entry['path']}")
        elif _sha(target) != entry["sha256"]:
            problems.append(f"artefact changed {entry['path']}")
    listed = {e["path"] for e in data.get("artefacts", [])}
    for stray in sorted(run_dir.rglob("*")):
        if (stray.is_file() and stray.name != MANIFEST
                and str(stray.relative_to(run_dir)) not in listed):
            problems.append(f"unlisted file {stray.relative_to(run_dir)}")
    if data.get("mode") == "run" and data.get("missing_phases"):
        problems.append(f"missing phases {data['missing_phases']}")
    if data.get("mode") == "run" and not data.get("artefacts"):
        problems.append("run receipt with no artefacts")
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", type=Path)
    g.add_argument("--plan", type=Path)
    g.add_argument("--verify", type=Path)
    ap.add_argument("--phases", type=_phases, default=[])
    ap.add_argument("--trace", type=Path)
    args = ap.parse_args(argv)
    if args.write:
        if not args.phases:
            return fail("--write needs --phases")
        return ok(str(write(args.write, declared=args.phases,
                            trace=args.trace).relative_to(ROOT)))
    if args.plan:
        if not args.phases:
            return fail("--plan needs --phases")
        return ok(str(plan(args.plan, declared=args.phases).relative_to(ROOT)))
    problems = verify(args.verify)
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    return fail(f"{len(problems)} problem(s)") if problems else ok("receipt verified")


if __name__ == "__main__":
    sys.exit(main())