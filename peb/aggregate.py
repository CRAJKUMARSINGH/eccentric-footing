# -*- coding: utf-8 -*-
"""Results aggregator: scan the multi-folder output and write 05_report/results.json.

Handles both legacy single-line reaction rows and multi-line STAAD.Pro CONNECT
Edition ``SUPPORT REACTIONS`` / ``MEMBER END FORCES`` tables (where subsequent
load cases omit the repeated joint / member id).
"""
from __future__ import annotations

import json
import os
import re

_FLOAT = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"
_REACT_FIRST = re.compile(
    rf"^\s*(\d+)\s+(\d+)\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
    rf"(?:\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT}))?"
)
_REACT_CONT = re.compile(
    rf"^\s{{6,}}(\d+)\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
    rf"(?:\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT}))?"
)
_MFORCE_FIRST = re.compile(
    rf"^\s*(\d+)\s+(\d+)\s+(\d+)\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
    rf"\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
)
_MFORCE_CASE = re.compile(
    rf"^\s+(\d+)\s+(\d+)\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
    rf"\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
)
_MFORCE_JT = re.compile(
    rf"^\s+(\d+)\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
    rf"\s+({_FLOAT})\s+({_FLOAT})\s+({_FLOAT})"
)
_REACT_BLOCK = re.compile(
    r"SUPPORT REACTIONS(.*?)(?=MEMBER\s+END|MEMBER FORCES|JOINT DISPLACEMENT|"
    r"END OF THE STAAD|\Z)",
    re.S | re.I,
)
_MFORCE_BLOCK = re.compile(
    r"MEMBER END FORCES(.*?)(?=SUPPORT REACTIONS|JOINT DISPLACEMENT|"
    r"END OF THE STAAD|\Z)",
    re.S | re.I,
)
_ERROR_RE = re.compile(r"^\s*\*+\s*(?:ERROR|FATAL)\b.*$", re.M | re.I)
_WARN_RE = re.compile(r"^\s*\*?\s*WARNING[-\s:].*$", re.M | re.I)


def parse_reactions(text: str) -> list:
    """Parse STAAD 'SUPPORT REACTION' rows into dicts (handles continuation lines)."""
    blocks = _REACT_BLOCK.findall(text)
    chunks = blocks if blocks else [text]
    rows = []
    for chunk in chunks:
        cur_node = None
        for ln in chunk.splitlines():
            m = _REACT_FIRST.match(ln)
            if m:
                cur_node = int(m[1])
                rows.append({
                    "node": cur_node,
                    "load": int(m[2]),
                    "fx": float(m[3]),
                    "fy": float(m[4]),
                    "fz": float(m[5]),
                    "mz": float(m[8]) if m[8] is not None else 0.0,
                })
                continue
            if cur_node is not None:
                m2 = _REACT_CONT.match(ln)
                if m2:
                    rows.append({
                        "node": cur_node,
                        "load": int(m2[1]),
                        "fx": float(m2[2]),
                        "fy": float(m2[3]),
                        "fz": float(m2[4]),
                        "mz": float(m2[7]) if m2[7] is not None else 0.0,
                    })
    return rows


def parse_member_forces(text: str) -> list:
    """Parse STAAD 'MEMBER END FORCES' rows into dicts (handles continuation lines)."""
    rows = []
    for chunk in _MFORCE_BLOCK.findall(text):
        cur_mem = None
        cur_load = None
        for ln in chunk.splitlines():
            m = _MFORCE_FIRST.match(ln)
            if m:
                cur_mem = int(m[1])
                cur_load = int(m[2])
                rows.append({
                    "member": cur_mem,
                    "load": cur_load,
                    "joint": int(m[3]),
                    "axial": float(m[4]),
                    "shear_y": float(m[5]),
                    "mom_z": float(m[9]),
                })
                continue
            if cur_mem is not None:
                mc = _MFORCE_CASE.match(ln)
                if mc:
                    cur_load = int(mc[1])
                    rows.append({
                        "member": cur_mem,
                        "load": cur_load,
                        "joint": int(mc[2]),
                        "axial": float(mc[3]),
                        "shear_y": float(mc[4]),
                        "mom_z": float(mc[8]),
                    })
                    continue
            if cur_mem is not None and cur_load is not None:
                mj = _MFORCE_JT.match(ln)
                if mj:
                    rows.append({
                        "member": cur_mem,
                        "load": cur_load,
                        "joint": int(mj[1]),
                        "axial": float(mj[2]),
                        "shear_y": float(mj[3]),
                        "mom_z": float(mj[7]),
                    })
    return rows


def parse_anl_diagnostics(text: str) -> dict:
    """Return error/warning counts, completion flag, and unit header from an .ANL."""
    errors = [ln.strip() for ln in _ERROR_RE.findall(text)]
    warnings = [ln.strip() for ln in _WARN_RE.findall(text)]
    completed = "END OF THE STAAD" in text.upper()
    return {
        "completed": completed,
        "errors": errors,
        "warnings": warnings,
        "n_errors": len(errors),
        "n_warnings": len(warnings),
    }


def aggregate(out: str, status: str) -> dict:
    files = {}
    for d in sorted(os.listdir(out)):
        full = os.path.join(out, d)
        if os.path.isdir(full) and d != "05_report":
            files[d] = sorted(os.listdir(full))
    reactions = []
    member_forces = []
    diagnostics = None
    res_dir = os.path.join(out, "04_staad_results")
    for fn in files.get("04_staad_results", []):
        if fn.lower().endswith((".anl", ".out", ".txt")):
            with open(os.path.join(res_dir, fn), encoding="utf-8", errors="replace") as f:
                body = f.read()
            reactions += parse_reactions(body)
            member_forces += parse_member_forces(body)
            if diagnostics is None:
                diagnostics = parse_anl_diagnostics(body)
    with open(os.path.join(out, "03_summary", "summary.json"), encoding="utf-8") as f:
        summ = json.load(f)
    hold_path = os.path.join(out, "05_report", "hold_register.json")
    hold_summary = None
    if os.path.isfile(hold_path):
        with open(hold_path, encoding="utf-8") as f:
            hr = json.load(f)
        hold_summary = {
            "issue_status": hr.get("issue_status"),
            "force_source": hr.get("force_source"),
            "open_holds": hr.get("open_holds", []),
            "hold_register_markdown": "HOLD_REGISTER.md",
        }
        if hr.get("issue_status") != "FOR-CONSTRUCTION":
            hold_summary["usage"] = (
                "SCREENING / VERIFY ONLY — permitted for study and review. "
                "NOT permitted for construction, procurement, fabrication, "
                "or tendering until every hold is CLEARED and the register is signed off."
            )
        else:
            hold_summary["usage"] = (
                "All engineering holds cleared and register signed off — "
                "issued for construction."
            )
    rep = {
        "status": status,
        "name": summ["input"]["name"],
        "n_files": sum(len(v) for v in files.values()),
        "files": files,
        "support_reactions": reactions,
        "n_member_force_rows": len(member_forces),
        "max_vertical_reaction": max((r["fy"] for r in reactions), default=None),
        "min_vertical_reaction": min((r["fy"] for r in reactions), default=None),
        "max_horizontal_reaction": max((abs(r["fx"]) for r in reactions), default=None),
        "staad_diagnostics": diagnostics,
        "hold_summary": hold_summary,
    }
    with open(os.path.join(out, "05_report", "results.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=2, sort_keys=True)
        f.write("\n")
    return rep
