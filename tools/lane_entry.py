#!/usr/bin/env python3
"""Production entry for the contract lane (``pipeline.run`` + ``select_driver``).

Runs ALONGSIDE ``run_struds_pipeline.py`` until ``ECC_LANE=delegated`` is proven
on a solver machine.  Default mode is preflight-only, mirroring
``run_struds_pipeline``'s own default: a bare invocation must never drive the
desktop.

Exit codes follow :class:`struds_preflight.Code` (0 OK, 10 NOT_INSTALLED, ...).

Patch 011: every refusal is a typed receipt in the run directory, never a
traceback or a bare message — the dashboard reads the receipt.  ``--execute``
drives the real solver only when ``ECC_LANE=delegated``; the offline fake lane
needs an explicit ``--simulate`` and stamps its run ``SIMULATED.json``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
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
    ap.add_argument("--simulate", action="store_true",
                    help="allow --execute on the offline fake lane; the run is "
                         "stamped SIMULATED and its artifacts are not deliverables")
    args = ap.parse_args(argv)

    lane = os.environ.get("ECC_LANE", "fake")
    execute = args.execute and not args.preflight_only
    live = execute and lane == "delegated"
    if execute and not live and not args.simulate:
        # Before patch 011 this ran FakeDriver end to end and reported DONE
        # beside real runs, with nothing saying the artifacts were synthetic.
        ap.error(f"--execute drives the real solver only when ECC_LANE=delegated "
                 f"(lane is {lane!r}); pass --simulate to run the offline fake lane")

    import pipeline as pl
    import pipeline_state as ps
    import struds_preflight as pf

    run_dir = Path("output") / "runs" / pl.new_run_id()
    run_dir.mkdir(parents=True, exist_ok=True)

    def refuse(result: pf.Result, state=None) -> int:
        """Typed, receipted refusal.  The desktop has not been touched."""
        pf.write_receipt(run_dir / "receipt.json", result.as_receipt(run_dir.name))
        if state is not None:
            ps.terminate(run_dir, state, "FAILED")
        return int(result.code)

    # Intake is optional for a preflight-only record, mandatory to drive phases:
    # never invent a payload (no RAJAT defaults fall back in).
    intake_bytes: bytes | None = None
    if args.intake:
        try:
            intake_bytes = Path(args.intake).read_bytes()
        except OSError as exc:
            return refuse(pf.Result(pf.Code.INTAKE_INVALID, "IN-01",
                                    f"cannot read intake {args.intake}: {exc}"))
        (run_dir / "intake.json").write_bytes(intake_bytes)
    elif execute:
        return refuse(pf.Result(
            pf.Code.INTAKE_INVALID, "IN-01",
            "no intake payload: pass --intake to --execute "
            "(project/building resolution is not inferred here)"))

    # Whatever the dashboard's probe (tools.preflight) can find, the lane must
    # find too: its answer goes in as the first candidate.
    from tools.preflight import find_struds_exe
    exe, searched = pf.resolve_exe(os.environ.get("STRUDS_EXE") or find_struds_exe())
    if exe is None:
        return refuse(pf.Result(
            pf.Code.NOT_INSTALLED, "PF-01",
            f"no solver executable; searched {len(searched)} candidates",
            searched=searched))
    if live and exe.name.lower() != "strudwin.exe":
        # resolve_exe also knows design.exe and STAAD; the delegated lane
        # drives the STRUDWIN main frame and nothing else.
        return refuse(pf.Result(
            pf.Code.NOT_INSTALLED, "PF-01",
            f"resolved {exe.name}, not strudwin.exe; set STRUDS_EXE",
            searched=searched))

    # PF-02/03: a 0-byte or non-PE file is not a solver; a live run also
    # requires the pinned build.  Typed here so it is a receipt, not the
    # traceback select_driver() used to raise before pipeline.run began.
    binary = pf.check_binary(exe, require_pin=live)
    if not binary.ok:
        binary.searched = searched
        return refuse(binary)

    state = ps.State(run_id=run_dir.name,
                     input_hash=hashlib.sha256(intake_bytes or b"").hexdigest(),
                     solver={"path": str(exe), "sha256": _sha256(exe)})
    ps.save(run_dir, state)

    if not execute:
        verdict = pf.Result(
            pf.Code.OK, "PF-03",
            "preflight only: solver binary present; the desktop was not driven",
            searched=searched)
        try:
            import solver_status
            verdict.evidence = {"availability": solver_status.availability()}
        except Exception as exc:        # the receipt is still worth writing
            verdict.warnings.append(f"availability probe failed: {exc!r}")
        pf.write_receipt(run_dir / "receipt.json", verdict.as_receipt(run_dir.name))
        ps.terminate(run_dir, state, "DONE")
        return 0

    # One driver on the desktop at a time: the same lock the owner stack
    # (run_struds_pipeline.main) takes.  Never blocks — a busy desktop is an
    # answer, not something to wait on silently.
    import struds_session
    lock = struds_session.SessionLock(struds_session.DEFAULT_LOCK,
                                      owner=f"lane_entry:{lane}:{run_dir.name}")
    got = lock.acquire(block=False)
    if not got["acquired"]:
        holder = got["holder"] or {}
        return refuse(pf.Result(
            pf.Code.INSTANCE_BUSY, "PF-04",
            f"desktop session held by pid={holder.get('pid')} "
            f"owner={holder.get('owner')!r}; wait for it to finish, or "
            "`python struds_session.py release --force` if it is dead",
            evidence={"holder": holder}), state)
    try:
        with lock.heartbeat():
            if not live:
                (run_dir / "SIMULATED.json").write_text(json.dumps({
                    "simulated": True, "lane": lane,
                    "note": "offline fake driver; artifacts are not "
                            "engineering deliverables"}), encoding="utf-8")
            # Imported late: a preflight-only invocation must never pull in
            # the GUI stack.
            from struds_driver import select_driver
            try:
                driver = select_driver(run_dir, exe)
            except pl.PhaseError as exc:
                return pl.abort(run_dir, state, state.phase, exc.code, str(exc))
            return pl.run(run_dir, state, driver, exe)
    finally:
        lock.release()


if __name__ == "__main__":
    sys.exit(main())
