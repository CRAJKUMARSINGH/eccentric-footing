#!/usr/bin/env python3
"""Propose wall_marks.json from the member/element groups in a STAAD deck.

A deck has no "this is a wall" flag. The closest honest signal is a contiguous
id run inside one property or incidence block: plate walls are meshed as runs,
whereas frame members are interleaved with beams and columns. This clusters
those runs, scores confidence by contiguity and section slenderness, and writes
a review sheet — candidates, not answers.

Usage:
    python wall_marks.py --deck "design-projects/rajat-villa/jinalaya/jinly2.std" -o output/jinalaya
    # review WALL-MARKS.md, edit wall_marks.json, then:
    python staad_actions.py --out ... --map output/jinalaya/wall_marks.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ELEMENT_BLOCK = re.compile(r"ELEMENT INCIDENCES(.*?)(?=ELEMENT PROPERTY|MEMBER|"
                           r"SUPPORTS|END STRUCTURE|LOAD|\Z)", re.S | re.I)
MEMBER_BLOCK = re.compile(r"MEMBER INCIDENCES(.*?)(?=MEMBER PROPERTY|ELEMENT|"
                          r"SUPPORTS|END STRUCTURE|LOAD|\Z)", re.S | re.I)
PROPERTY = re.compile(r"^\s*([\d\sTO]+?)\s+(?:PRI|TH)\s+([\d.]+)(?:\s+([\d.]+))?\s*$",
                      re.M | re.I)
ID_ROW = re.compile(r"^\s*(\d+)\s+(.*)$", re.M)


def parse_range(text: str) -> list[int]:
    """'1 TO 3 5' -> [1, 2, 3, 5]."""
    ids: list[int] = []
    tokens = text.replace("TO", " TO ").split()
    i = 0
    while i < len(tokens):
        if tokens[i] == "TO" and ids and i + 1 < len(tokens):
            start, end = ids.pop(), int(tokens[i + 1])
            ids.extend(range(start, end + 1))
            i += 2
            continue
        ids.append(int(tokens[i]))
        i += 1
    return ids


def blocks(text: str, pattern: re.Pattern) -> list[list[int]]:
    """Every contiguous id run in a block, in file order."""
    runs = []
    for block in pattern.findall(text):
        ids = [int(match.group(1)) for match in ID_ROW.finditer(block)]
        ids += [i for match in re.finditer(r"(\d+)\s+TO\s+(\d+)", block)
                for i in range(int(match.group(1)), int(match.group(2)) + 1)]
        run: list[int] = []
        for member_id in sorted(set(ids)):
            if run and member_id != run[-1] + 1:
                runs.append(run)
                run = []
            run.append(member_id)
        if run:
            runs.append(run)
    return runs


def sections(text: str) -> dict[int, tuple[float, float | None]]:
    """member -> (b, d) from property lines."""
    out = {}
    for match in PROPERTY.finditer(text):
        b = float(match.group(2))
        d = float(match.group(3)) if match.group(3) else None
        for member in parse_range(match.group(1)):
            out[member] = (b, d)
    return out


def score(ids: list[int], section: tuple[float, float | None] | None) -> tuple[str, str]:
    """Confidence plus the reason, from contiguity and slenderness."""
    contiguous = ids == list(range(ids[0], ids[-1] + 1))
    if section and section[1]:
        b, d = section
        slender = d / b >= 3.0
        if contiguous and slender:
            return "high", f"contiguous {len(ids)} ids, section {b:g}x{d:g} (slender)"
        if contiguous:
            return "medium", f"contiguous {len(ids)} ids, section {b:g}x{d:g}"
        return "low", f"scattered ids, section {b:g}x{d:g}"
    if section and contiguous and len(ids) >= 3:
        return "high", f"contiguous {len(ids)}-id plate run, thickness {section[0]:g}"
    return ("medium" if contiguous else "low",
            "contiguous ids" if contiguous else "scattered ids, no section")


def propose(deck: str, source: str, min_size: int, max_size: int) -> dict:
    found = []
    if source in ("elements", "both"):
        found += [(run, "elements") for run in blocks(deck, ELEMENT_BLOCK)]
    if source in ("members", "both"):
        found += [(run, "members") for run in blocks(deck, MEMBER_BLOCK)]

    sections_map = sections(deck)
    marks = {}
    for run, origin in found:
        if not (min_size <= len(run) <= max_size):
            continue
        confidence, reason = score(run, sections_map.get(run[0]))
        mark = f"W-{len(marks) + 1:02d}"
        marks[mark] = {"members": run, "source": origin,
                       "confidence": confidence, "reason": reason,
                       "status": "proposed"}
    return marks


def digest(marks: dict) -> str:
    """SHA-256 over the canonical marks payload.

    The same algorithm is duplicated in staad_actions._digest; both must stay
    identical or every confirmed map reads as edited.
    """
    payload = json.dumps(marks, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def review(path: Path, accept: list[str], reject: list[str],
           rename: list[str], min_confidence: str) -> tuple[dict, dict]:
    """Apply the accept/reject/rename pass to a proposals file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    marks = {m: d for m, d in data.items() if not str(m).startswith("_")}
    order = {"low": 0, "medium": 1, "high": 2}
    floor = order[min_confidence]

    renamed = dict(item.split("=", 1) for item in rename)
    out = {}
    for mark, entry in marks.items():
        target = renamed.get(mark, mark)
        if mark in reject:
            continue
        if mark in accept or order[entry["confidence"]] >= floor:
            out[target] = {**entry, "status": "confirmed"}
        else:
            out[target] = {**entry, "status": "proposed"}
    meta = {"confirmed": bool(out) and all(d["status"] == "confirmed"
                                           for d in out.values()),
            "accepted": accept, "rejected": reject, "renamed": renamed,
            "min_confidence": min_confidence, "sha256": digest(out)}
    return out, meta


def to_review(marks: dict) -> str:
    lines = ["# Proposed wall marks", "",
             "Confirm or rename before passing this file to staad_actions.py.", "",
             "| Mark | Members | Source | Confidence | Reason |",
             "|---|---|---|---|---|"]
    for mark, data in marks.items():
        members = f"{data['members'][0]}-{data['members'][-1]}" if len(data["members"]) > 3 \
            else " ".join(map(str, data["members"]))
        lines.append(f"| {mark} | {members} | {data['source']} | "
                     f"{data['confidence']} | {data['reason']} |")
    lines += ["", "Delete rows that are not walls. Low-confidence rows are guesses."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)

    p_prop = sub.add_parser("propose", help="cluster candidate walls from a deck")
    p_prop.add_argument("--deck", type=Path, required=True)
    p_prop.add_argument("-o", "--outdir", type=Path, default=Path("output/jinalaya"))
    p_prop.add_argument("--source", choices=("elements", "members", "both"),
                        default="elements")
    p_prop.add_argument("--min-size", type=int, default=2)
    p_prop.add_argument("--max-size", type=int, default=40)

    p_rev = sub.add_parser("review", help="accept, reject or rename proposals")
    p_rev.add_argument("-o", "--outdir", type=Path, default=Path("output/jinalaya"))
    p_rev.add_argument("--accept", action="append", default=[])
    p_rev.add_argument("--reject", action="append", default=[])
    p_rev.add_argument("--rename", action="append", default=[],
                       help="W-03=SW-1; repeatable")
    p_rev.add_argument("--min-confidence", choices=("low", "medium", "high"),
                       default="high",
                       help="auto-accept at or above this confidence (default: high)")

    args = ap.parse_args(argv)

    if args.action == "propose":
        marks = propose(args.deck.read_text(encoding="utf-8", errors="ignore"),
                        args.source, args.min_size, args.max_size)
        if not marks:
            print("no id run matched — widen --min-size/--max-size or try --source both")
            return 1
        args.outdir.mkdir(parents=True, exist_ok=True)
        (args.outdir / "wall_marks.proposed.json").write_text(
            json.dumps(marks, indent=2) + "\n", encoding="utf-8")
        (args.outdir / "wall_marks.json").write_text(
            json.dumps({m: d["members"] for m, d in marks.items()}, indent=2) + "\n",
            encoding="utf-8")
        (args.outdir / "WALL-MARKS.md").write_text(to_review(marks), encoding="utf-8")
        high = sum(1 for d in marks.values() if d["confidence"] == "high")
        print(f"{len(marks)} candidate(s), {high} high confidence — unconfirmed")
        print(f"review {args.outdir / 'WALL-MARKS.md'}, then run "
              f"'wall_marks.py review --accept ... --rename ...'")
        return 0

    source = args.outdir / "wall_marks.proposed.json"
    if not source.exists():
        print(f"{source} missing — run 'wall_marks.py propose' first", file=sys.stderr)
        return 2
    marks, meta = review(source, args.accept, args.reject, args.rename,
                         args.min_confidence)
    (args.outdir / "wall_marks.confirmed.json").write_text(
        json.dumps({"_meta": meta, "marks": marks}, indent=2) + "\n", encoding="utf-8")
    confirmed = sum(1 for d in marks.values() if d["status"] == "confirmed")
    print(f"{confirmed}/{len(marks)} confirmed; meta.confirmed={meta['confirmed']}")
    if not meta["confirmed"]:
        print("some marks are still proposals — confirm or reject them, or lower "
              "--min-confidence")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
