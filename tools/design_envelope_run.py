#!/usr/bin/env python3
"""Sample → reactions → bridge → footings → envelope, in one command.

    python -m tools.design_envelope_run --sample s01 --dry-run
    python -m tools.design_envelope_run --sample s01

Each stage digests its inputs *and* its outputs, so a silent input swap between
stages is visible in the receipt. `dev_ok` is MAJOR (ADR 0001) so it is counted
and printed per stage but does not block.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from tools import run_receipt
from tools._gate import ROOT, fail, ok

# pyproject shim: the typed footing surface lives under src/ and is importable
# when pytest runs (root conftest) or after `pip install -e .`; the CLI needs
# it on the path explicitly.
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

STAGES = ("frame", "reactions", "bridge", "footings", "envelope")


def _digest(payload) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True,
                                     default=str).encode()).hexdigest()[:16]


def run(sample: str, out: Path, *, dry: bool) -> dict:
    from peb.bridge import reactions_to_footings
    from peb.optimize import optimize
    from peb.samples import load_sample
    from peb.schema import to_dict
    from struds.api import design
    from tools import _envelope as envelope

    trail: dict = {"sample": sample, "stages": {}, "majors": {}}
    spec = load_sample(sample)
    trail["stages"]["frame"] = {"in": _digest(spec.name), "out": _digest(to_dict(spec))}

    best = optimize(spec)["best"]
    trail["stages"]["reactions"] = {"in": _digest(best), "out": _digest(best)}

    jobs = reactions_to_footings(best, spec)
    trail["stages"]["bridge"] = {"in": _digest(best), "out": _digest(jobs)}

    results, majors = [], 0
    for index, req in enumerate(jobs):
        res = design(req)
        checks = res.raw.get("checks", {}) if isinstance(res.raw, dict) else {}
        if not checks.get("dev_ok", True):
            majors += 1
        results.append({"job": index, "L_mm": res.L, "B_mm": res.B, "D_mm": res.D,
                        "q_max_kPa": res.pressure.q_max_kpa,
                        "governing": res.raw.get("governing")})
    trail["stages"]["footings"] = {"in": _digest(jobs), "out": _digest(results),
                                   "rows": results}
    trail["majors"]["dev_ok"] = majors

    if not dry:
        out.mkdir(parents=True, exist_ok=True)
        (out / "footings.json").write_text(json.dumps(results, indent=2) + "\n",
                                           encoding="utf-8")
        env = envelope.emit(sample=sample, footings=results, out_dir=out)
        trail["stages"]["envelope"] = {"in": _digest(results), "out": _digest(env)}
        run_receipt.write(out, declared=list(STAGES))
    return trail


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", type=Path, default=ROOT / "output" / "envelope")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    try:
        trail = run(args.sample, args.out, dry=args.dry_run)
    except Exception as exc:                              # noqa: BLE001
        return fail(f"{type(exc).__name__}: {exc}")
    print(json.dumps(trail, indent=2))
    if trail["majors"]["dev_ok"]:
        print(f"\n{trail['majors']['dev_ok']} pad(s) held on dev_ok (MAJOR, ADR 0001)")
    if args.dry_run:
        run_receipt.plan(args.out, declared=list(STAGES))
        return ok("dry run — nothing written")
    return ok(f"envelope in {args.out.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
