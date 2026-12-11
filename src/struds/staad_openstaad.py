#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenSTAAD COM driver — weave the installed Bentley STAAD.Pro into the workflow.

Bentley STAAD.Pro CONNECT Edition is installed on this PC; the supported
automation path is the OpenSTAAD COM API (ProgID ``StaadPro.OpenSTAAD``), *not*
the headless ``SProStaad.exe`` engine — that engine fails with 0xC0150002
(side-by-side) unless it runs inside the licensed GUI/COM context.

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
import sys
import time
from pathlib import Path

PROG_ID = "StaadPro.OpenSTAAD"
STAAD_ROOT = Path(r"C:\Program Files\Bentley\Engineering\STAAD.Pro CONNECT Edition")
REPO = Path(__file__).resolve().parents[2]
DEFAULT_MODEL = REPO / "RAJAT VILLA" / "RAJAT_FIXED.std"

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
        except OSError as exc:  # COM error — no running STAAD to attach to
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
            except Exception as exc:  # noqa: BLE001
                reactions.append({"node": node, "loadcase": lc, "error": str(exc)})
                continue
            reactions.append({"node": node, "loadcase": lc,
                              **dict(zip(REACTION_FIELDS, (round(v, 3) for v in values)))})
    return {"model": str(model), "counts": counts, "reactions": reactions}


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
    args = parser.parse_args(argv)

    if not args.execute and not args.create:
        report = preflight(args.model)
        print(json.dumps(report, indent=2))
        return 0 if report["ok"] else 1

    loadcases = tuple(int(x) for x in args.loadcases.split(",") if x.strip())
    try:
        result = run(args.model, create=args.create, loadcases=loadcases)
    except StaadError as exc:
        print(f"STAAD error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
