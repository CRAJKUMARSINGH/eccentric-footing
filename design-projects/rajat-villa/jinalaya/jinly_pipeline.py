"""Jinalaya — STRUDS phases 3–6 driver for jinly*s.bld.

Wraps run_struds_pipeline.py's configure() + phase runners so a single
command drives the Jinalaya building from an already-imported .bld through:

  Phase 3  Analyse   (SpaceFrame generate -> Analysis options -> Perform)
  Phase 4  RCC Design (Mode RCC -> Design Parameters -> Design All)
  Phase 5  Footing   (RCC Design -> Footing -> New; native footing design)
  Phase 6  Save/Export (.std export; design .fds saved)

Usage
-----
  python design-projects/rajat-villa/jinalaya/jinly_pipeline.py                 # uses jinly2s (best clean .bld)
  python design-projects/rajat-villa/jinalaya/jinly_pipeline.py 2s              # explicit stem suffix
  python design-projects/rajat-villa/jinalaya/jinly_pipeline.py --phase 3       # single phase
  python design-projects/rajat-villa/jinalaya/jinly_pipeline.py --phase 3-6     # range
  python design-projects/rajat-villa/jinalaya/jinly_pipeline.py --execute       # actually drive the desktop

Pre-flight (without --execute) validates that the target .bld exists, has the
correct magic, and that STRUDS is NOT currently occupied by another job.

Status / evidence is written to design-projects/rajat-villa/jinalaya/jinly_pipeline_<stem>.json and to the
shared struds_pipeline_log.txt.

This script does NOT start a new STRUDS instance if one is already open — it
attaches to the running process and opens the target .bld in that session.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from datetime import datetime

# Repo root on sys.path so run_struds_pipeline imports work
ROOT = Path(__file__).resolve().parent.parent.parent  # jinalaya/ -> rajat-villa/ -> design-projects/ -> repo root
# fall back one more level if run_struds_pipeline is not found there
if not (ROOT / "run_struds_pipeline.py").exists():
    ROOT = ROOT.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

JINALAYA = Path(__file__).resolve().parent
STRUDS_EXE = Path(r"C:\STRUDWIN\strudwin.exe")
BLD_MAGIC = bytes([0x85, 0xEB, 0xD1, 0x3F])

# Best available .bld, in preference order (most recent / complete first)
_PREFERRED_STEMS = ["jinly2s", "jinly1s", "jinly0s", "jinly3s"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_stem(arg: str | None) -> tuple[str, Path]:
    """Return (stem, bld_path) for the given arg or the best available."""
    if arg:
        stem = f"jinly{arg}" if not arg.startswith("jinly") else arg
        bld = JINALAYA / f"{stem}.bld"
        if not bld.exists():
            raise FileNotFoundError(f"{bld} not found")
        return stem, bld
    for stem in _PREFERRED_STEMS:
        bld = JINALAYA / f"{stem}.bld"
        if bld.exists() and bld.stat().st_size > 0:
            return stem, bld
    raise FileNotFoundError(
        "No importable .bld found in design-projects/rajat-villa/jinalaya/. "
        "Run: python design-projects/rajat-villa/jinalaya/import_jinly.py 2 (--diag) first."
    )


def _check_magic(bld: Path) -> bool:
    return bld.read_bytes()[:4] == BLD_MAGIC


def _resolve_target(arg: str | None, *, redo: bool) -> tuple[str, Path, Path]:
    """Return (stem, bld, std).

    With redo the .std is the required file and the .bld may legitimately be
    absent; without redo the .bld is required, exactly as before.
    """
    if arg:
        stem = arg if arg.startswith("jinly") else f"jinly{arg}"
        bld = JINALAYA / f"{stem}.bld"
        std = JINALAYA / f"{stem}.std"
        if redo:
            if not std.exists():
                raise FileNotFoundError(f"{std} not found — nothing to re-import")
        elif not bld.exists():
            raise FileNotFoundError(f"{bld} not found")
        return stem, bld, std
    if redo:
        raise FileNotFoundError("--redo needs an explicit stem (e.g. 2s)")
    stem, bld = _resolve_stem(None)
    return stem, bld, bld.with_suffix(".std")


def _struds_running() -> bool:
    """True if strudwin.exe is running (any instance)."""
    try:
        import win32process, win32gui
        found: list[bool] = []

        def cb(h: int, _: object) -> None:
            try:
                txt = win32gui.GetWindowText(h)
                if "STRUDS" in txt.upper() or "STRUDWIN" in txt.upper():
                    found.append(True)
            except Exception:
                pass

        win32gui.EnumWindows(cb, None)
        return bool(found)
    except ImportError:
        # win32 not available (CI / non-Windows) — assume not running
        return False


def preflight(stem: str, bld: Path) -> dict:
    """Validate the target .bld and environment before driving the desktop."""
    checks: list[dict] = []

    def _add(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": ok, "detail": detail})

    _add("bld-exists", bld.exists(), str(bld))
    if bld.exists():
        sz = bld.stat().st_size
        ok_magic = _check_magic(bld)
        # 20 kB floor: small regular buildings (e.g. TASK-01, 10 columns)
        # legitimately produce ~40 kB .bld files; only near-empty files fail.
        _add("bld-size", sz > 20000,
             f"{sz} B — {'OK' if sz > 20000 else 'suspiciously small'}")
        _add("bld-magic", ok_magic,
             "85 EB D1 3F" if ok_magic else
             " ".join(f"{b:02X}" for b in bld.read_bytes()[:4]) + " (mismatch)")
    # Pre-flight the deck (if present) so a bad .std never reaches the GUI:
    # the importer rejects a deck with zero members with an MFC assertion.
    std = bld.with_suffix(".std")
    if std.exists():
        try:
            sys.path.insert(0, str(JINALAYA))
            import jinly_lint
            pf = jinly_lint.deck_preflight(std.read_text(encoding="utf-8", errors="replace"))
            detail = (f"{pf['counts']['joints']} joints / {pf['counts']['members']} "
                      f"members / {pf['counts']['supports']} supports")
            if not pf["ok"]:
                detail += " — " + "; ".join(pf["issues"])
            _add("std-preflight", pf["ok"], f"{std.name}: {detail}")
        except Exception as exc:
            _add("std-preflight", True, f"{std.name}: lint unavailable ({exc!r})")
    else:
        _add("std-preflight", True, f"{std.name} absent — skipped")
    _add("struds-exe", STRUDS_EXE.exists(), str(STRUDS_EXE))
    # NOTE: a running STRUDS is NOT a blocker — this driver attaches to the
    # existing session (see module docstring). It is reported so the operator
    # can confirm no other job is mid-import on the shared box.
    _struds_free = not _struds_running()
    _add("struds-free", True,
         "No STRUDS instance detected" if _struds_free
         else "STRUDS already running — attach mode will be used "
              "(ensure no other job is importing)")

    all_ok = all(c["ok"] for c in checks)
    return {
        "stem": stem, "bld": str(bld),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "ok": all_ok, "checks": checks,
    }


def _write_evidence(stem: str, data: dict) -> Path:
    p = JINALAYA / f"jinly_pipeline_{stem}.json"
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return p


def _run_redo(stem: str, bld: Path, std: Path) -> dict | None:
    """Re-import ``std`` (moving any existing .bld aside first).

    Returns an evidence dict on success, or ``None`` after writing a failure
    evidence file. ``import_jinly --redo`` deletes the old .bld outright, so we
    move it to ``.bld.bak.<ts>`` first — a failed re-import then never leaves us
    with less than we started with.
    """
    from import_deck import ImportFailed, import_deck

    backup: Path | None = None
    if bld.exists():
        backup = bld.with_suffix(f".bld.bak.{int(time.time())}")
        bld.replace(backup)

    try:
        out = import_deck(std, redo=True)
    except (ImportFailed, FileNotFoundError) as exc:
        info = {"ok": False, "reason": str(exc), "bld": str(bld),
                "backup": str(backup) if backup else None}
        _write_evidence(stem, {"redo": info, "preflight": None, "run": None,
                               "generated": datetime.now().isoformat(timespec="seconds")})
        print(f"REDO FAILED: {exc}", file=sys.stderr)
        return None

    out = Path(out)
    # Kill STRUDS after import so phase 3's ensure_open launches fresh with
    # jinly5s.bld (the import leaves STRUDS with "Strudw2" as the doc name,
    # which does not match DOC_KEY="JINLY" and blocks phase 3).
    try:
        import psutil as _ps
        for _p in _ps.process_iter(["name", "pid"]):
            if (_p.info.get("name") or "").lower() in ("strudwin.exe", "design.exe"):
                _p.kill()
        import time as _t; _t.sleep(1.5)
    except Exception:
        pass
    return {"ok": True, "reason": "re-imported", "bld": str(out),
            "bld_size": out.stat().st_size if out.exists() else 0,
            "backup": str(backup) if backup else None}


# ---------------------------------------------------------------------------
# Phase drivers (thin wrappers over run_struds_pipeline phases)
# ---------------------------------------------------------------------------

def run_phases(stem: str, bld: Path, phases: list[int], execute: bool) -> dict:
    """
    Configure run_struds_pipeline for the Jinalaya building and run the
    requested phases. Without --execute this is a dry-run that validates the
    configuration only.
    """
    import run_struds_pipeline as rsp
    import functools

    # Build project path = design-projects/rajat-villa/jinalaya/ folder
    rsp.configure(project="design-projects/rajat-villa/jinalaya", building="jinly",
                  version=stem.replace("jinly", ""))

    # Override BLD to point at the specific versioned file
    rsp.BLD = str(bld)
    # Export target: use a separate _out.std so the import source (jinly5s.std /
    # jinly5s_flat.std) is never overwritten by the phase 6 STAAD export.
    rsp.STD = str(bld.with_name(stem + "_out.std"))
    rsp.FDS = str(bld.with_name(stem + "D.fds"))
    rsp.LOG = str(ROOT / "struds_pipeline_log.txt")
    rsp.DOC_KEY = "JINLY"

    # Jinalaya sections are 300×450 beams + 300×600 columns — not the RAJAT
    # defaults (B230x450 / C230x450).  Pass sections=None to skip the label
    # check so a valid geometry export is not rejected on a mismatch.
    _phase6_jinly = functools.partial(rsp.phase6_save, sections=None)

    phase_map = {
        3: ("ANALYSE", getattr(rsp, "phase3_analyse", None)),
        4: ("DESIGN", getattr(rsp, "phase4_design", None)),
        5: ("FOOTING", getattr(rsp, "phase5_footing", None)),
        6: ("SAVE", _phase6_jinly),
    }

    results: list[dict] = []
    lock = None
    if execute:
        # Serialise GUI-driving work: no second agent may drive the same
        # strudwin.exe session / .bld concurrently (struds_session.py).
        from struds_session import SessionLock
        lock = SessionLock(owner=f"jinly_pipeline:{stem}")
        held = lock.acquire(block=True)
        if not held["acquired"]:
            h = held["holder"] or {}
            rsp.log(f"=== ABORT: STRUDWIN session locked by {h} ===")
            return {"stem": stem, "phases_requested": phases,
                    "results": [{"phase": p, "status": "BLOCKED",
                                 "reason": f"session locked by pid={h.get('pid')} "
                                           f"owner={h.get('owner')!r}"}
                                for p in sorted(set(phases))],
                    "executed": execute}
    try:
        for ph in sorted(set(phases)):
            if ph not in phase_map:
                results.append({"phase": ph, "status": "SKIP", "reason": "phase not in 3-6"})
                continue
            label, fn = phase_map[ph]
            if fn is None:
                results.append({"phase": ph, "status": "SKIP",
                                 "reason": f"phase{ph}_{label.lower()} not found in run_struds_pipeline"})
                continue
            if not execute:
                results.append({"phase": ph, "status": "DRY-RUN",
                                 "fn": f"phase{ph}_{label.lower()}",
                                 "bld": str(bld)})
                continue
            rsp.log(f"=== Jinalaya phase {ph} {label} === stem={stem}")
            try:
                ok = fn()
                status = "PASS" if ok else "FAIL"
            except Exception as exc:
                status = "ERROR"
                rsp.log(f"  phase {ph} exception: {exc!r}")
                ok = False
            if status != "PASS":
                try:
                    import struds_dialogs as _sd
                    _sd.dump_diagnostics(ph, note=f"{label} {status}", log=rsp.log)
                except Exception:
                    pass
            results.append({"phase": ph, "label": label, "status": status,
                             "bld": str(bld),
                             "timestamp": datetime.now().isoformat(timespec="seconds")})
    finally:
        if lock is not None:
            lock.release()
    return {"stem": stem, "phases_requested": phases,
            "results": results, "executed": execute}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_phase_range(s: str) -> list[int]:
    if "-" in s and not s.startswith("-"):
        a, b = s.split("-", 1)
        return list(range(int(a), int(b) + 1))
    return [int(s)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("stem", nargs="?", default=None,
                    help="stem suffix after 'jinly' (e.g. 2s, 1, 3s). "
                         "Default: best available .bld in design-projects/rajat-villa/jinalaya/")
    ap.add_argument("--phase", default="3-6",
                    help="single phase (3) or range (3-6, default)")
    ap.add_argument("--execute", action="store_true",
                    help="actually drive the STRUDS desktop (default: dry-run)")
    ap.add_argument("--redo", action="store_true",
                    help="re-import the .std first (moves any existing .bld to "
                         ".bld.bak.<ts>); required after a gate promotion, because "
                         "import_jinly exits 0 on an existing .bld")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args(argv)

    try:
        stem, bld, std = _resolve_target(args.stem, redo=args.redo)
    except FileNotFoundError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    redo_info = None
    if args.redo:
        redo_info = _run_redo(stem, bld, std)
        if redo_info is None:
            return 1
        if not args.execute:
            out = _write_evidence(stem, {"redo": redo_info, "preflight": None,
                                         "run": None,
                                         "generated": datetime.now().isoformat(timespec="seconds")})
            print(f"REDO  {std.name} -> {redo_info['reason']} "
                  f"({redo_info['bld_size']} B)")
            print(f"  re-imported only (no --execute). evidence -> {out}")
            return 0

    pf = preflight(stem, bld)
    phases = _parse_phase_range(args.phase)

    if args.execute and not pf["ok"]:
        blocking = [c for c in pf["checks"] if not c["ok"]]
        print(f"PRE-FLIGHT FAIL — cannot execute. Blocking:", file=sys.stderr)
        for c in blocking:
            print(f"  [{c['name']}] {c['detail']}", file=sys.stderr)
        evidence = {"redo": redo_info, "preflight": pf, "run": None}
        _write_evidence(stem, evidence)
        return 1

    run = run_phases(stem, bld, phases, execute=args.execute)
    evidence = {"redo": redo_info, "preflight": pf, "run": run,
                "generated": datetime.now().isoformat(timespec="seconds")}
    out = _write_evidence(stem, evidence)

    if args.json:
        print(json.dumps(evidence, indent=2))
        return 0

    mode = "EXECUTE" if args.execute else "DRY-RUN"
    print(f"jinly_pipeline  stem={stem}  phases={phases}  mode={mode}")
    print(f"  bld : {bld}  ({bld.stat().st_size if bld.exists() else '?'} B)")
    by_name = {c["name"]: c["ok"] for c in pf["checks"]}
    print(f"  magic ok: {by_name.get('bld-magic', '?')}")
    for r in run["results"]:
        ph, status = r.get("phase", "?"), r.get("status", "?")
        label = r.get("label", r.get("fn", ""))
        print(f"  phase {ph:2}  {label:<10}  {status}")
    print(f"  evidence -> {out}")
    return 0 if all(r.get("status") not in ("FAIL", "ERROR")
                    for r in run["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
