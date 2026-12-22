#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single entry point.

    python -m peb.run --input peb/example_input.json --out out/peb [--dry-run]

Layout written under --out:
    01_input/input.json   02_model/<name>.std   03_summary/summary.json
    04_staad_results/ (filled by STAAD, absent in dry run)   05_report/results.json
    06_optimization/ (only with --optimize): candidates_ranked.csv, best.json, best_<name>.std
    07_drawings/ drawing_index.json, DRAWING_INDEX.md, SVG sheets, combined PDF, DXF sheets
"""
from __future__ import annotations
import argparse, json, os, shutil, subprocess, sys
from .schema import load_file, to_dict
from .bridge import check_std
from .generator import build_std, build_summary
from .aggregate import aggregate
from .checks import evaluate_holds, write_hold_register
from .drawings import write_run_drawings

FOLDERS = ["01_input", "02_model", "03_summary", "04_staad_results", "05_report", "07_drawings"]


def _resolve_staad(staad_cmd: str) -> str | None:
    if not staad_cmd:
        return None
    if os.path.isfile(staad_cmd):
        return staad_cmd
    return shutil.which(staad_cmd)


def _run_staad(exe: str, std_path: str, out_dir: str) -> None:
    """Invoke STAAD (Bentley SProStaad batch syntax) into 04_staad_results."""
    res_dir = os.path.abspath(os.path.join(out_dir, "04_staad_results"))
    os.makedirs(res_dir, exist_ok=True)
    abs_std = os.path.abspath(std_path)
    name = os.path.basename(abs_std)
    if os.path.basename(exe).lower() == "sprostaad.exe":
        work_std = os.path.join(res_dir, name)
        shutil.copyfile(abs_std, work_std)
        proc = subprocess.run([exe, "STAAD", work_std, "/s"], cwd=res_dir,
                              capture_output=True, text=True, errors="replace", timeout=180)
    else:
        proc = subprocess.run([exe, abs_std], cwd=res_dir,
                              capture_output=True, text=True, errors="replace", timeout=180)
    if proc.returncode:
        print(f"WARNING: STAAD exited {proc.returncode}", file=sys.stderr)


def _w(path: str, text: str) -> None:
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--input", help=".json (nested or flat) or .csv (key,value)")
    ap.add_argument("--write-template", metavar="PATH",
                    help="write a blank input sheet (.csv or .json) with SAMPLE defaults, then exit")
    ap.add_argument("--out", default="out/peb")
    ap.add_argument("--dry-run", action="store_true", help="generate files only; never call STAAD")
    ap.add_argument("--optimize", action="store_true",
                    help="search section/haunch/spacing catalog; write 06_optimization (SIMPLIFIED checks)")
    ap.add_argument("--staad-cmd", default=os.environ.get("STAAD_CMD", ""),
                    help="STAAD executable (or env STAAD_CMD); ignored with --dry-run")
    a = ap.parse_args(argv)
    if a.write_template:
        from .schema import flat_template
        t = flat_template()
        with open(a.write_template, "w", encoding="utf-8", newline="\n") as f:
            if a.write_template.lower().endswith(".csv"):
                f.write("key,value\n# SAMPLE defaults - replace with project values\n")
                f.writelines(f"{k},{';'.join(map(str, v)) if isinstance(v, list) else v}\n" for k, v in t.items())
            else:
                json.dump(t, f, indent=2)
                f.write("\n")
        print(f"template written: {a.write_template}")
        return 0
    if not a.input:
        ap.error("--input is required")
    try:
        p = load_file(a.input)
    except (ValueError, OSError, json.JSONDecodeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    for d in FOLDERS:
        os.makedirs(os.path.join(a.out, d), exist_ok=True)
    _w(os.path.join(a.out, "01_input", "input.json"), json.dumps(to_dict(p), indent=2, sort_keys=True) + "\n")
    std = os.path.join(a.out, "02_model", f"{p.name}.std")
    text = build_std(p)
    bad = check_std(text)
    if bad:
        print("ERROR: generated .std failed bridge checks: " + "; ".join(bad), file=sys.stderr)
        return 4
    _w(std, text)
    _w(os.path.join(a.out, "03_summary", "summary.json"),
       json.dumps(build_summary(p), indent=2, sort_keys=True) + "\n")
    status = "dry-run"
    if not a.dry_run:
        exe = _resolve_staad(a.staad_cmd)
        if not exe:
            print("STAAD not available; use --dry-run or set --staad-cmd/STAAD_CMD", file=sys.stderr)
            return 3
        _run_staad(exe, std, a.out)
        status = "staad-run"
    if a.optimize:
        from .optimize import optimize, write_outputs
        res = optimize(p)
        write_outputs(res, os.path.join(a.out, "06_optimization"))
        b = res["best"]
        print(f"OPTIMIZED: {b['column']}/{b['rafter']} haunch x{b['haunch_factor']} "
              f"bay {b['bay_spacing']} m -> {b['steel_kg']} kg, util {b['utilization']} "
              f"({'PASS' if b['passed'] else 'NO PASSING CANDIDATE'}) [simplified; verify in STAAD]")
    reg = evaluate_holds(p, a.out)
    write_hold_register(reg, a.out)
    write_run_drawings(a.out, p, status, hold_register=reg)
    rep = aggregate(a.out, status)
    print(f"OK [{status}] {p.name}: {rep['n_files']} files, "
          f"issue={reg['issue_status']} ({len(reg['open_holds'])} open hold(s)) -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
