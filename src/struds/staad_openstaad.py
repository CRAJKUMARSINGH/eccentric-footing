#!/usr/bin/env python3
"""OpenSTAAD COM driver — weave the installed Bentley STAAD.Pro into the workflow.

The default live automation path is OpenSTAAD COM. The explicit --batch
path runs Bentley's batch executable on a temporary copy and requires a
complete reaction report before reporting success.

Design mirrors ``run_struds_pipeline.py``: **preflight by default** (no COM, no
desktop), and ``--execute`` to actually drive STAAD. The confirmed OpenSTAAD
calls used here (Bentley "Write an OpenSTAAD Program in Python" + OpenSTAAD
reference) are::

    os = GetActiveObject("StaadPro.OpenSTAAD")
    os.OpenSTAADFile(path); os.SaveModel(1); os.SetSilentMode(1)
    os.Command.PerformAnalysis(6); os.Analyze(); os.isAnalyzing()
    os.Geometry.GetNodeCount();  os.Geometry.GetMemberCount()
    os.Output.GetSupportReactions(node, loadcase, byref_double[6])

The 6 reactions per support are returned in the STAAD order
``FX, FY, FZ, MX, MY, MZ`` (kN, kN·m).

CLI (also reachable as ``struds staad ...``)::

    python -m struds.staad_openstaad                     # preflight RAJAT_FIXED.std
    python -m struds.staad_openstaad --model <file>
    python -m struds.staad_openstaad --execute           # drive the live STAAD
"""
from __future__ import annotations

import argparse
import ctypes
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from math import isfinite
from pathlib import Path

PROG_ID = "StaadPro.OpenSTAAD"
STAAD_ROOT = Path(r"C:\Program Files\Bentley\Engineering\STAAD.Pro CONNECT Edition")
REPO = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = REPO / "design-projects/rajat-villa/input" / "RAJAT_FIXED.std"

# OpenSTAAD unit codes (NewSTAADFile): 4 = metre, 5 = kiloNewton.
LENGTH_UNIT_M = 4
FORCE_UNIT_KN = 5
# os.Command.PerformAnalysis flag: 6 = static analysis (per OpenSTAAD reference).
ANALYSIS_STATIC = 6

REACTION_FIELDS = ("FX", "FY", "FZ", "MX", "MY", "MZ")


class StaadError(RuntimeError):
    """OpenSTAAD could not be driven (missing install/transport, no live model)."""


# ── Install / transport detection (no COM) ────────────────────────────────────
def transport():
    """Return the COM transport available on this interpreter, or ``None``."""
    try:
        import comtypes  # noqa: F401
        return "comtypes"
    except ImportError:
        pass
    try:
        import win32com.client  # noqa: F401
        return "pywin32"
    except ImportError:
        return None


def detect(root: Path = STAAD_ROOT):
    """Report the STAAD install, the OpenSTAAD typelib and the COM transport."""
    gui = root / "STAAD" / "Bentley.Staad.exe"
    tlb = root / "STAAD" / "OpenSTAADUI.tlb"
    return {
        "installed": gui.is_file(),
        "root": str(root),
        "gui": str(gui) if gui.is_file() else None,
        "typelib": str(tlb) if tlb.is_file() else None,
        "prog_id": PROG_ID,
        "transport": transport(),
    }


# ── Model preflight (no COM) ──────────────────────────────────────────────────
def preflight(model: Path = DEFAULT_MODEL):
    """Parse the ``.std`` for a summary + detect the install — no COM touched."""
    model = Path(model)
    report = detect()
    report["model"] = str(model)
    report["model_exists"] = model.is_file()
    if not model.is_file():
        report["ok"] = False
        report["error"] = f"Model not found: {model}"
        return report

    text = model.read_text(encoding="utf-8-sig", errors="replace")
    joints = re.search(r"^\s*JOINT COORDINATES\b(.*?)^\s*MEMBER INCIDENCES\b",
                       text, re.M | re.S)
    members = re.search(r"^\s*MEMBER INCIDENCES\b(.*?)"
                        r"^\s*(MEMBER\s+PROPERT\w*|CONSTANTS|SUPPORTS|LOAD|START)\b",
                        text, re.M | re.S)

    def _rows(block):
        if not block:
            return 0
        return sum(1 for line in block.splitlines() if line.strip())

    report["joints"] = _rows(joints[1] if joints else "")
    report["members"] = _rows(members[1] if members else "")
    report["supports"] = len(_support_nodes(model))
    report["load_cases"] = len(re.findall(r"^LOAD\s+\d+", text, re.M))
    report["load_combinations"] = len(re.findall(r"^LOAD COMBINATION\s+\d+", text, re.M))
    report["has_analysis"] = "PERFORM ANALYSIS" in text.upper()
    report["units"] = re.findall(r"^UNIT\s+(\w+)\s+(\w+)", text, re.M)
    report["ok"] = report["installed"] and report["transport"] is not None
    if not report["installed"]:
        report["error"] = "STAAD.Pro CONNECT Edition not found at the expected path."
    elif report["transport"] is None:
        report["error"] = ("Install a COM transport to drive OpenSTAAD: "
                           "pip install -e .[desktop]")
    return report


# ── COM connect ───────────────────────────────────────────────────────────────
def _connect(create: bool = False):
    """Attach to (or start) the OpenSTAAD COM object."""
    kind = transport()
    if kind == "comtypes":
        from comtypes import client
        try:
            return client.GetActiveObject(PROG_ID) if not create else client.CreateObject(PROG_ID)
        except Exception as exc:  # noqa: BLE001 - comtypes raises _ctypes.COMError, not OSError
            raise StaadError(
                "No live STAAD.Pro session. Open STAAD.Pro with the model loaded "
                "(or pass --create to start it), then retry."
            ) from exc
    if kind == "pywin32":
        import win32com.client
        try:
            return (win32com.client.Dispatch(PROG_ID) if create
                    else win32com.client.GetActiveObject(PROG_ID))
        except Exception as exc:  # noqa: BLE001 - pywin32 raises pywintypes.com_error
            raise StaadError(
                "No live STAAD.Pro session. Open STAAD.Pro with the model loaded "
                "(or pass --create to start it), then retry."
            ) from exc
    raise StaadError("Install pywin32 or comtypes to drive OpenSTAAD "
                     "(pip install -e .[desktop]).")


def _read_reactions(os_obj, node: int, loadcase: int):
    """Return the 6 support reactions at ``node`` for ``loadcase`` (needs COM)."""
    if transport() == "comtypes":
        from comtypes import automation
        os_obj.Output._FlagAsMethod("GetSupportReactions")
        safe = automation._midlSAFEARRAY(ctypes.c_double).create([0.0] * 6)
        var = automation.VARIANT()
        var._.c_void_p = ctypes.addressof(safe)
        var.vt = automation.VT_ARRAY | automation.VT_R8 | automation.VT_BYREF
        os_obj.Output.GetSupportReactions(node, loadcase, var)
        return [float(v) for v in safe]
    # pywin32 fallback
    import pythoncom
    import win32com.client
    arr = win32com.client.VARIANT(
        pythoncom.VT_BYREF | pythoncom.VT_ARRAY | pythoncom.VT_R8, [0.0] * 6)
    os_obj.Output.GetSupportReactions(node, loadcase, arr)
    return [float(v) for v in arr.value]


def _support_nodes(model: Path):
    """Support node numbers parsed straight from the ``.std`` (no COM)."""
    text = Path(model).read_text(encoding="utf-8-sig", errors="replace")
    block = re.search(r"^\s*SUPPORTS\b(.*?)^\s*LOAD\s+\d+", text, re.M | re.S)
    nodes = []
    for line in (block[1].splitlines() if block else []):
        m = re.match(r"\s*(\d+)(?:\s+TO\s+(\d+))?\s+FIXED", line)
        if m:
            nodes.extend(range(int(m[1]), int(m[2] or m[1]) + 1))
    return nodes


# ── Live run ──────────────────────────────────────────────────────────────────
def run(model: Path = DEFAULT_MODEL, create: bool = False, silent: bool = True,
        loadcases=(1,), timeout_s: float = 60.0):
    """Open ``model`` in a live STAAD, analyse it and read support reactions.

    Only called with ``--execute``; everything here needs a licensed STAAD GUI.
    """
    model = Path(model).resolve()
    if not model.is_file():
        raise StaadError(f"Model not found: {model}")
    os_obj = _connect(create=create)

    os_obj.OpenSTAADFile(str(model))
    time.sleep(2.0)
    if silent:
        try:
            os_obj.SetSilentMode(1)
        except Exception:  # noqa: BLE001 - silent mode is a nicety, not required
            pass
    if transport() == "comtypes":
        os_obj.Command._FlagAsMethod("PerformAnalysis")
    os_obj.Command.PerformAnalysis(ANALYSIS_STATIC)
    os_obj.Analyze()

    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            if not os_obj.isAnalyzing():
                break
        except Exception:  # noqa: BLE001
            break
        time.sleep(1.0)

    counts = {
        "joints": int(os_obj.Geometry.GetNodeCount()),
        "members": int(os_obj.Geometry.GetMemberCount()),
    }
    reactions = []
    for node in _support_nodes(model):
        for lc in loadcases:
            try:
                values = _read_reactions(os_obj, node, lc)
                fields = dict(zip(REACTION_FIELDS, (round(v, 3) for v in values), strict=True))
            except Exception as exc:  # noqa: BLE001
                reactions.append({"node": node, "loadcase": lc, "error": str(exc)})
                continue
            reactions.append({"node": node, "loadcase": lc,
                              **fields})
    return {"model": str(model), "counts": counts, "reactions": reactions}


def parse_batch_reactions(report):
    """Read completed reaction tables in kN and m, including shared joint rows."""
    results = {}
    for block in re.finditer(
        r"(?ims)^\s*SUPPORT REACTIONS\s*-\s*UNIT\s+(\S+)\s+(\S+)[^\r\n]*"
        r"(.*?)^\s*\*+\s*END OF LATEST ANALYSIS RESULT",
        report,
    ):
        force_unit, length_unit, table = block.groups()
        force_ok = force_unit.upper() in {"KN", "KNS"}
        length_ok = length_unit.upper() in {"METER", "METERS", "M"}
        if not (force_ok and length_ok):
            raise StaadError(
                f"Reaction table must use kN and m, found {force_unit} {length_unit}."
            )
        joint = None
        for line in table.splitlines():
            fields = line.split()
            if len(fields) not in (7, 8):
                continue
            try:
                if len(fields) == 8:
                    joint = int(fields.pop(0))
                if joint is None:
                    continue
                case = int(fields[0].rstrip("*"))
                numbers = [float(value.replace("D", "E").replace("d", "e")) for value in fields[1:]]
            except ValueError:
                continue
            if not all(isfinite(value) for value in numbers):
                raise StaadError("STAAD reported a nonfinite support reaction.")
            results[joint, case] = {"node": joint, "loadcase": case,
                                    **dict(zip(REACTION_FIELDS, numbers, strict=False))}
    if not results:
        raise StaadError("No completed support-reaction table in the STAAD analysis report.")
    return list(results.values())


def run_batch(model, loadcases=(1,), timeout_s=60):
    """Run Bentley's batch engine on an isolated copy and require report evidence."""
    model = Path(model).resolve()
    if not model.is_file():
        raise StaadError(f"Model not found: {model}")
    engine = STAAD_ROOT / "STAAD" / "SProStaad" / "SProStaad.exe"
    if not engine.is_file():
        raise StaadError(f"STAAD batch engine not found: {engine}")
    with tempfile.TemporaryDirectory(prefix="struds-batch-") as folder:
        work = Path(folder)
        copied = work / model.name
        shutil.copyfile(model, copied)
        try:
            process = subprocess.run([str(engine), "STAAD", str(copied), "/s"],
                                     cwd=work, capture_output=True, text=True,
                                     errors="replace", timeout=timeout_s)
        except subprocess.TimeoutExpired as exc:
            raise StaadError(
                f"STAAD batch analysis timed out after {timeout_s:g} seconds."
            ) from exc
        except OSError as exc:
            raise StaadError(f"Could not launch STAAD batch analysis: {exc}") from exc
        if process.returncode:
            detail = (process.stderr or process.stdout).strip()
            raise StaadError(f"STAAD batch engine exited {process.returncode}. {detail}".strip())
        report = next(
            (file for file in work.iterdir()
             if file.stem.casefold() == model.stem.casefold()
             and file.suffix.lower() == ".anl"),
            None,
        )
        if report is None or not report.stat().st_size:
            raise StaadError("STAAD exited 0 but produced no nonempty .ANL report.")
        contents = report.read_text(encoding="cp1252", errors="replace")
        if re.search(r"(?im)^\s*\*+\s*(?:FATAL|ERROR)\b", contents):
            raise StaadError("STAAD reported an analysis error in the .ANL output.")
        reactions = parse_batch_reactions(contents)
    chosen = [row for row in reactions if row["loadcase"] in loadcases]
    expected = {(node, case) for node in _support_nodes(model) for case in loadcases}
    found = {(row["node"], row["loadcase"]) for row in chosen}
    if not found or expected - found or set(loadcases) - {row["loadcase"] for row in chosen}:
        raise StaadError("STAAD report is missing requested support reactions.")
    return {"model": str(model), "backend": "Bentley batch engine", "reactions": chosen}


# ── CLI ───────────────────────────────────────────────────────────────────────
def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="struds staad",
        description="Weave the installed Bentley STAAD.Pro (OpenSTAAD COM) into the workflow.")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--execute", action="store_true",
                        help="drive the live STAAD.Pro GUI (default: offline preflight only)")
    parser.add_argument("--create", action="store_true",
                        help="start STAAD.Pro if no session is running (implies --execute)")
    parser.add_argument("--loadcases", default="1",
                        help="comma-separated load cases to read reactions for (default 1)")
    parser.add_argument(
        "--batch", action="store_true",
        help="run the Bentley batch engine on a copy",
    )
    parser.add_argument("--expect-fy", nargs=3, metavar=("JOINT", "CASE", "KN"),
                        help="verify one expected vertical reaction to within 0.01 kN")
    args = parser.parse_args(argv)
    if args.batch and (args.create or args.execute):
        parser.error("--batch is separate from --execute and --create")
    if args.expect_fy and not (args.batch or args.execute or args.create):
        parser.error("--expect-fy requires a solver run")

    if not args.execute and not args.create and not args.batch:
        report = preflight(args.model)
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1

    loadcases = tuple(int(x) for x in args.loadcases.split(",") if x.strip())
    try:
        result = (run_batch(args.model, loadcases=loadcases) if args.batch
                  else run(args.model, create=args.create, loadcases=loadcases))
    except StaadError as exc:
        print(f"STAAD error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    if args.expect_fy:
        joint, case = int(args.expect_fy[0]), int(args.expect_fy[1])
        expected = float(args.expect_fy[2])
        actual = next(
            (row.get("FY") for row in result.get("reactions", [])
             if row.get("node") == joint and row.get("loadcase") == case),
            None,
        )
        if actual is None or abs(actual - expected) > 0.01:
            print(f"STAAD benchmark failed: joint {joint} case {case} "
                  f"expected FY {expected:g} kN, got {actual}", file=sys.stderr)
            return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
