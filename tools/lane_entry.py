#!/usr/bin/env python3
"""Production entry for the contract lane (``pipeline.run`` + ``select_driver``).

Runs ALONGSIDE ``run_struds_pipeline.py`` until ``ECC_LANE=delegated`` is proven
on a solver machine.  Default mode is preflight-only, mirroring
``run_struds_pipeline``'s own default: a bare invocation must never drive the
desktop.

Exit codes follow :class:`struds_preflight.Code` (0 OK, 10 NOT_INSTALLED, ...).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
from pathlib import Path

# Run by path (``python tools/lane_entry.py``) puts ``tools/`` on sys.path[0],
# not the repo root; the contract lane's modules live at the root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--intake", help="intake payload JSON (required for --execute)")
    ap.add_argument("--project")
    ap.add_argument("--building")
    ap.add_argument("--version")
    ap.add_argument("--execute", action="store_true",
                    help="drive phases; without it, preflight + receipt only")
    ap.add_argument("--preflight-only", action="store_true",
                    help="explicit form of the default (no desktop contact)")
    args = ap.parse_args(argv)

    import pipeline as pl
    import pipeline_state as ps
    import struds_preflight as pf

    run_dir = Path("output") / "runs" / pl.new_run_id()
    run_dir.mkdir(parents=True, exist_ok=True)

    # Intake is optional for a preflight-only record, mandatory to drive phases:
    # never invent a payload (no RAJAT defaults fall back in).
    intake_bytes: bytes | None = None
    if args.intake:
        intake_bytes = Path(args.intake).read_bytes()
        (run_dir / "intake.json").write_bytes(intake_bytes)
    elif args.execute:
        raise SystemExit(
            "no intake payload: pass --intake to --execute "
            "(project/building resolution is not inferred here)")

    exe, searched = pf.resolve_exe(os.environ.get("STRUDS_EXE"))
    if exe is None:
        pf.write_receipt(run_dir / "receipt.json", pf.Result(
            pf.Code.NOT_INSTALLED, "PF-01",
            f"no solver executable; searched {len(searched)} candidates",
            searched=searched,
        ).as_receipt(run_dir.name))
        return int(pf.Code.NOT_INSTALLED)

    state = ps.State(run_id=run_dir.name,
                     input_hash=hashlib.sha256(intake_bytes or b"").hexdigest(),
                     solver={"path": str(exe), "sha256": _sha256(exe)})
    ps.save(run_dir, state)

    if args.preflight_only or not args.execute:
        ps.terminate(run_dir, state, "DONE")
        return 0

    # Imported late: a preflight-only invocation must never pull in the GUI stack.
    from struds_driver import select_driver
    return pl.run(run_dir, state, select_driver(run_dir, exe), exe)


if __name__ == "__main__":
    sys.exit(main())
