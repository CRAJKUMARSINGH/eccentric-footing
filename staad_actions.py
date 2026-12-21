#!/usr/bin/env python3
"""Extract per-mark wall actions from a STAAD analysis output file.

`staad_assess.py` screens a *finished design report* and yields findings. It has
no forces. The forces live in the analysis output (MEMBER END FORCES), so this
module parses those, reduces them per member, and aggregates them per mark
through an explicit member map.

Reduction is deliberately conservative: Pu is the largest |FY|, Vu the largest
|FX|, Mu the largest |MZ| across every load case for the member. Sign is
discarded — the wall designer sizes for magnitude.

Units follow the deck (`UNIT METER KN`): forces kN, moments kN·m.

Usage:
    python staad_actions.py --out "design-projects/rajat-villa/jinalaya/jinly2.out" \\
        --map output/jinalaya/wall_marks.json -o output/jinalaya
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

BLOCK = re.compile(r"MEMBER END FORCES(.*?)(?=MEMBER\s+END|MEMBER FORCES|JOINT "
                   r"DISPLACEMENT|SUPPORT REACTIONS|DESIGN RESULTS|\Z)", re.S | re.I)
ROW = re.compile(r"^\s*(\d+)\s+(\d+)\s+((?:-?\d*\.?\d+(?:[eE][-+]?\d+)?[ \t]*)+)$", re.M)

# Column layout of the end-force rows. STAAD 2009 prints FX FY FZ MX MY MZ; any
# other print configuration must declare its order with --columns.
DEFAULT_COLUMNS = ("FX", "FY", "FZ", "MX", "MY", "MZ")
KNOWN_LABELS = {"FX", "FY", "FZ", "MX", "MY", "MZ", "AX", "AY", "AZ",
                "TX", "TY", "TZ"}
# label -> the action it feeds
NEEDED = {"FY": "Pu_kN", "FX": "Vu_kN", "MZ": "Mu_kNm"}
# governing action -> the reduced field it is selected on
GOVERNING = {"moment": "Mu_kNm", "shear": "Vu_kN", "axial": "Pu_kN"}
# auto thresholds, both on envelope magnitudes
AXIAL_DOMINANT = 3.0     # Pu / Vu above this -> axial governs
SHEAR_DOMINANT = 1.0     # Mu / Vu (m) below this -> shear governs


def _digest(rows: dict) -> str:
    """SHA-256 over the canonical marks payload; mirrors wall_marks.digest."""
    payload = json.dumps(rows, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def parse_columns(spec: str | None) -> tuple[str, ...]:
    """Validate a comma list of force labels; default when None."""
    if not spec:
        return DEFAULT_COLUMNS
    columns = tuple(part.strip().upper() for part in spec.split(",") if part.strip())
    unknown = [c for c in columns if c not in KNOWN_LABELS]
    if unknown:
        raise SystemExit(f"unknown force label(s): {', '.join(unknown)}; "
                         f"known: {', '.join(sorted(KNOWN_LABELS))}")
    absent = [c for c in NEEDED if c not in columns]
    if absent:
        raise SystemExit(f"layout must contain {', '.join(absent)} "
                         f"(Pu from FY, Vu from FX, Mu from MZ)")
    if len(columns) < len(set(columns)):
        raise SystemExit("duplicate force label in --columns")
    return columns


def parse_end_forces(text: str, columns: tuple[str, ...] = DEFAULT_COLUMNS,
                     govern: str = "moment") -> dict[int, dict]:
    """member -> the worst single row, selected on ``govern``.

    ``govern`` is one of moment / shear / axial (one consistent case per
    member) or ``envelope`` (per-component maxima, which may mix cases).
    """
    index = {label: columns.index(label) for label in NEEDED}
    metric = GOVERNING.get(govern)
    forces: dict[int, dict] = {}
    for block in BLOCK.findall(text):
        for match in ROW.finditer(block):
            values = [float(v) for v in match.group(3).split()]
            if len(values) < len(columns):
                continue
            member = int(match.group(1))
            candidate = {key: abs(values[index[label]]) for label, key in NEEDED.items()}
            current = forces.get(member)

            if metric is None:                                  # envelope
                row = current or {"Pu_kN": 0.0, "Vu_kN": 0.0, "Mu_kNm": 0.0,
                                  "case": None, "governing": "envelope"}
                for key, value in candidate.items():
                    row[key] = max(row[key], value)
                forces[member] = row
            elif current is None or candidate[metric] > current[metric]:
                forces[member] = {**candidate, "case": int(match.group(2)),
                                  "governing": govern}
    return forces


def sample_rows(text: str, columns: tuple[str, ...] = DEFAULT_COLUMNS,
                limit: int = 3) -> list[str]:
    """First few rows rendered with their labels, for a human eyeball check."""
    index = {label: columns.index(label) for label in NEEDED}
    lines = [f"layout: {' '.join(columns)}"]
    shown = 0
    for block in BLOCK.findall(text):
        for match in ROW.finditer(block):
            values = [float(v) for v in match.group(3).split()]
            if len(values) < len(columns):
                continue
            pairs = " ".join(f"{label}={values[index[label]]:.3f}" for label in NEEDED)
            lines.append(f"  member {match.group(1)} case {match.group(2)} -> {pairs}")
            shown += 1
            if shown >= limit:
                return lines
    if not shown:
        lines.append("  (no rows matched — wrong layout, or not an analysis output)")
    return lines


def load_map(path: Path) -> tuple[dict[str, list[int]], dict]:
    """(mark -> member ids, metadata). Accepts plain and confirmed shapes."""
    data = json.loads(path.read_text(encoding="utf-8"))
    meta = data.get("_meta", {}) if isinstance(data, dict) else {}
    rows = data.get("marks", data) if isinstance(data, dict) else data
    out: dict[str, list[int]] = {}
    for mark, value in rows.items():
        if str(mark).startswith("_"):
            continue
        ids = value.get("members", []) if isinstance(value, dict) else value
        if not isinstance(ids, list):
            ids = [ids]
        out[mark] = [int(i) for i in ids]
    return out, meta


def aggregate(forces: dict[int, dict], marks: dict[str, list[int]],
              govern: str = "moment") -> dict:
    """One governing member per mark; its single row becomes the mark's action."""
    metric = GOVERNING.get(govern, "Mu_kNm")
    actions, missing = {}, []
    for mark, members in marks.items():
        present = [m for m in members if m in forces]
        missing += [m for m in members if m not in forces]
        if not present:
            continue
        worst = max(present, key=lambda m: forces[m][metric])
        row = forces[worst]
        actions[mark] = {
            "Pu_kN": round(row["Pu_kN"], 1),
            "Vu_kN": round(row["Vu_kN"], 1),
            "Mu_kNm": round(row["Mu_kNm"], 1),
            "governing": row.get("governing", govern),
            "case": row.get("case"),
            "member": worst,
            "members": present,
        }
    return {"actions": actions, "missing_members": sorted(missing)}


def aggregate_auto(reductions: dict[str, dict[int, dict]], marks: dict[str, list[int]]) -> dict:
    """Pick the governing action per mark, then reduce on it.

    Shear governs a short lever arm (Mu/Vu under 1 m); axial governs a heavily
    loaded wall (Pu over 3x Vu); moment otherwise. Chosen per mark from the
    envelope, then applied as a single-case reduction so the row stays real.
    """
    envelope = reductions["envelope"]
    out, missing, choices = {}, [], {}
    for mark, members in marks.items():
        present = [m for m in members if m in envelope]
        if not present:
            missing += members
            continue
        vu = max(envelope[m]["Vu_kN"] for m in present)
        mu = max(envelope[m]["Mu_kNm"] for m in present)
        pu = max(envelope[m]["Pu_kN"] for m in present)
        if pu / max(vu, 1.0) > AXIAL_DOMINANT:
            choice = "axial"
        elif mu / max(vu, 1.0) < SHEAR_DOMINANT:
            choice = "shear"
        else:
            choice = "moment"
        choices[mark] = choice
        result = aggregate(reductions[choice], {mark: members}, choice)
        if mark in result["actions"]:
            out[mark] = {**result["actions"][mark], "govern": choice}
    return {"actions": out, "missing_members": sorted(missing), "choices": choices}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="STAAD analysis output file")
    ap.add_argument("--map", type=Path, required=True, help="mark -> member ids JSON")
    ap.add_argument("-o", "--outdir", type=Path, default=Path("output/jinalaya"))
    ap.add_argument("--columns", default=None,
                    help="force label order, e.g. 'FX,FY,FZ,MX,MY,MZ' (default)")
    ap.add_argument("--check-layout", action="store_true",
                    help="print sampled rows against the layout and stop")
    ap.add_argument("--sample", type=int, default=3,
                    help="rows to print with --check-layout")
    ap.add_argument("--govern", choices=(*GOVERNING, "envelope", "auto"),
                    default="moment",
                    help="action the worst case is selected on (default: moment); "
                         "auto chooses per mark from slenderness")
    ap.add_argument("--require-confirmed", action="store_true",
                    help="refuse a wall_marks.json whose review hash is unconfirmed")
    ap.add_argument("--allow-proposed", action="store_true",
                    help="proceed with an unconfirmed wall map")
    ap.add_argument("--allow-edited", action="store_true",
                    help="proceed when the map changed after confirmation")
    args = ap.parse_args(argv)

    columns = parse_columns(args.columns)
    text = args.out.read_text(encoding="utf-8", errors="ignore")

    if args.check_layout:
        print("\n".join(sample_rows(text, columns, args.sample)))
        return 0

    forces = parse_end_forces(text, columns, args.govern)
    if not forces:
        print("no MEMBER END FORCES block found — is this an analysis output, "
              "not a command deck?", file=sys.stderr)
        return 2

    marks, meta = load_map(args.map)
    warnings: list[str] = []

    if not meta.get("confirmed"):
        if args.require_confirmed or not args.allow_proposed:
            print("wall map is unconfirmed — confirm it with 'python wall_marks.py "
                  "review', or pass --allow-proposed", file=sys.stderr)
            return 2
        warnings.append("UNCONFIRMED map — wall identity is a proposal, not a decision")

    recorded = meta.get("sha256")
    if recorded:
        raw = json.loads(args.map.read_text(encoding="utf-8"))
        rows = raw.get("marks", raw) if isinstance(raw, dict) else raw
        rows = {k: v for k, v in rows.items() if not str(k).startswith("_")}
        if recorded != _digest(rows):
            if not args.allow_edited:
                print("wall map was edited after confirmation (hash mismatch) — "
                      "re-run 'wall_marks.py review', or pass --allow-edited",
                      file=sys.stderr)
                return 2
            warnings.append("EDITED after confirmation — hash mismatch, provenance broken")
    elif meta.get("confirmed"):
        warnings.append("confirmed map carries no hash — edits cannot be detected")

    if args.govern == "auto":
        reductions = {g: parse_end_forces(text, columns, g)
                      for g in (*GOVERNING, "envelope")}
        result = aggregate_auto(reductions, marks)
    else:
        result = aggregate(forces, marks, args.govern)
    if not result["actions"]:
        print("no mapped member appeared in the output", file=sys.stderr)
        return 2

    args.outdir.mkdir(parents=True, exist_ok=True)
    (args.outdir / "actions.json").write_text(
        json.dumps(result["actions"], indent=2) + "\n", encoding="utf-8")
    header = [
        "# Wall actions from analysis", "",
        f"- layout: {' '.join(columns)}",
        f"- governing: {args.govern}",
        f"- map: {args.map}",
        f"- map state: {'confirmed' if meta.get('confirmed') else 'UNCONFIRMED'}"
        + (f", sha256 {recorded[:12]}" if recorded else ", no hash"),
        "",
    ]
    if warnings:
        header += ["## Warnings", ""] + [f"- {w}" for w in warnings] + [""]
    body = [f"- {mark}: Pu {a['Pu_kN']} kN, Mu {a['Mu_kNm']} kN·m, "
            f"Vu {a['Vu_kN']} kN, governs {a.get('govern', args.govern)}, "
            f"case {a.get('case')}, member {a.get('member')} (members {a['members']})"
            for mark, a in result["actions"].items()]
    footer = (["", f"Missing members: {result['missing_members']}"]
              if result["missing_members"] else [])
    (args.outdir / "ACTIONS.md").write_text(
        "\n".join(header + body + footer) + "\n", encoding="utf-8")

    print(f"layout: {' '.join(columns)}")
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    for mark, action in result["actions"].items():
        print(f"{mark}: Pu {action['Pu_kN']} kN, Mu {action['Mu_kNm']} kN·m, "
              f"Vu {action['Vu_kN']} kN"
              + (f" [governs {action['govern']}]" if "govern" in action else ""))
    if result["missing_members"]:
        print(f"  {len(result['missing_members'])} mapped member(s) absent from "
              f"the output")
    print(f"written to {args.outdir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
