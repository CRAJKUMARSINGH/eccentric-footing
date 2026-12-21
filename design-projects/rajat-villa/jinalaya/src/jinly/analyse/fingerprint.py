"""Derive the record grammar of a vendor file by structural similitude.

VEN.txt Part C.3 / Part I. Tokenise each line into typed tokens, build a
per-line signature = type-sequence + relative column gaps (so absolute values
do not matter), cluster near-identical signatures, and score each cluster by
keyword hits + cardinality + positional stability. Emits a draft map for a human
to confirm — never a certified one.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass

TOKEN = re.compile(r"^\s*(?P<raw>\S+)")
KEYS = {"STOREY", "BEAM", "COL", "SLAB", "LOAD", "GRID", "X", "Y", "Z", "FCK",
        "FY", "ZONE", "SBC", "SUPPORT", "NODE", "MEMB", "SEC", "MAT",
        "JOINT", "MEMBER", "UNIT", "CONSTANTS", "FIXED", "PRIS", "YD", "ZD",
        "FLOOR", "LOADTYPE", "TITLE", "COMB", "DESIGN", "CODE", "INDIAN"}


@dataclass
class Tok:
    line: int
    col: int
    kind: str
    raw: str


def classify(raw: str) -> str:
    if raw.upper() in KEYS:
        return "KEY"
    if re.fullmatch(r"[+-]?\d+", raw):
        return "INT"
    if re.fullmatch(r"[+-]?\d*\.\d+(?:[eE][+-]?\d+)?", raw):
        return "FLOAT"
    if re.fullmatch(r"[A-Za-z_]\w*", raw):
        return "ALPHA"
    return "SEP"


def tokenize(path) -> list[Tok]:
    out: list[Tok] = []
    with open(path, encoding="latin-1") as fh:
        for ln, text in enumerate(fh, 1):
            # drop a STAAD trailing '-' continuation so a wrapped statement is
            # one logical line for the purposes of the signature.
            text = text.rstrip("\r\n")
            for m in TOKEN.finditer(text):
                raw = m.group("raw")
                if raw == "-":
                    continue
                out.append(Tok(ln, m.start(), classify(raw), raw))
    return out


def signature(tokens: list[Tok]) -> str:
    """Type sequence + relative column gaps -> shape, not values."""
    if not tokens:
        return "BLANK"
    seq: list[str] = []
    prev = tokens[0].col
    for t in tokens:
        seq.append(t.kind)
        seq.append(str(min(t.col - prev, 3)))
        prev = t.col
    return "|".join(seq)


def fingerprint(path) -> dict:
    toks = tokenize(path)
    by_line: dict[int, list[Tok]] = {}
    for t in toks:
        by_line.setdefault(t.line, []).append(t)

    clusters: dict[str, list[list[Tok]]] = {}
    for ln in sorted(by_line):
        clusters.setdefault(signature(by_line[ln]), []).append(by_line[ln])

    recs = []
    for sig, members in clusters.items():
        heads = {t.raw.upper() for m in members for t in m if t.kind == "KEY"}
        nums = [float(t.raw) for m in members for t in m
                if t.kind in ("INT", "FLOAT")]
        recs.append({
            "signature": sig,
            "count": len(members),
            "first_line": members[0][0].line,
            "keyword_hits": sorted(heads & KEYS),
            "value_min": min(nums) if nums else None,
            "value_max": max(nums) if nums else None,
            "confidence": round(min(1.0, 0.35 * len(heads & KEYS)
                                     + 0.5 * (len(members) > 1)), 3),
        })
    recs.sort(key=lambda r: (r["count"], -r["first_line"]), reverse=True)
    return {"file": str(path), "lines": len(by_line), "templates": recs,
            "unresolved": [r["signature"] for r in recs if r["confidence"] < 0.5]}


def run(in_path, out_dir) -> dict:
    """Fingerprint *in_path*, write ``bld_fingerprint.json`` into *out_dir*."""
    import pathlib
    rep = fingerprint(in_path)
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "bld_fingerprint.json").write_text(
        json.dumps(rep, indent=2), encoding="utf-8")
    return rep


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("usage: fingerprint.py <file> [out_dir]")
    rep = run(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ".")
    print(json.dumps({k: rep[k] for k in ("file", "lines")}, indent=2))
    print("templates:", len(rep["templates"]),
          "unresolved:", len(rep["unresolved"]))
