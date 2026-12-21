# -*- coding: utf-8 -*-
"""Results aggregator: scan the multi-folder output and write 05_report/results.json."""
from __future__ import annotations
import json, os, re

_REACT = re.compile(r"^\s*(\d+)\s+\d+\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)")


def parse_reactions(text: str) -> list:
    """Parse STAAD 'SUPPORT REACTION' rows: node load FX FY FZ ..."""
    rows = []
    for ln in text.splitlines():
        m = _REACT.match(ln)
        if m:
            rows.append({"node": int(m[1]), "fx": float(m[2]), "fy": float(m[3]), "fz": float(m[4])})
    return rows


def aggregate(out: str, status: str) -> dict:
    files = {}
    for d in sorted(os.listdir(out)):
        full = os.path.join(out, d)
        if os.path.isdir(full) and d != "05_report":
            files[d] = sorted(os.listdir(full))
    reactions = []
    res_dir = os.path.join(out, "04_staad_results")
    for fn in files.get("04_staad_results", []):
        if fn.lower().endswith((".anl", ".out", ".txt")):
            with open(os.path.join(res_dir, fn), encoding="utf-8", errors="replace") as f:
                reactions += parse_reactions(f.read())
    with open(os.path.join(out, "03_summary", "summary.json"), encoding="utf-8") as f:
        summ = json.load(f)
    rep = {
        "status": status,
        "name": summ["input"]["name"],
        "n_files": sum(len(v) for v in files.values()),
        "files": files,
        "support_reactions": reactions,
        "max_vertical_reaction": max((r["fy"] for r in reactions), default=None),
    }
    with open(os.path.join(out, "05_report", "results.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(rep, f, indent=2, sort_keys=True)
        f.write("\n")
    return rep
