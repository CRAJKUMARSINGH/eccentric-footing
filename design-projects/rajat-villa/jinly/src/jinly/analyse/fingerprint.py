"""Derive record grammar of a vendor file by structural similitude."""
from __future__ import annotations
import json, re
from dataclasses import dataclass

TOKEN = re.compile(r"^\s*(?P<raw>\S+)")
KEYS = {"STOREY","BEAM","COL","SLAB","LOAD","GRID","X","Y","Z","FCK","FY",
        "ZONE","SBC","SUPPORT","NODE","MEMB","SEC","MAT","JOINT","MEMBER",
        "PRIS","UNI","FIXED","PIN","START","END","DEFINE","DESIGN","FLOOR"}

@dataclass
class Tok:
    line: int; col: int; kind: str; raw: str

def classify(raw: str) -> str:
    if raw.upper() in KEYS:                    return "KEY"
    if re.fullmatch(r"[+-]?\d+", raw):        return "INT"
    if re.fullmatch(r"[+-]?\d*\.\d+", raw):  return "FLOAT"
    if re.fullmatch(r"[A-Za-z_]\w*", raw):     return "ALPHA"
    return "SEP"

def tokenize(path: str) -> list[Tok]:
    out: list[Tok] = []
    for ln, text in enumerate(open(path, encoding="latin-1"), 1):
        for m in TOKEN.finditer(text):
            out.append(Tok(ln, m.start(), classify(m.group("raw")), m.group("raw")))
    return out

def signature(tokens: list[Tok]) -> str:
    """Type sequence + relative column gaps -> shape, not values."""
    if not tokens: return "BLANK"
    seq, prev = [], tokens[0].col
    for t in tokens:
        seq.append(t.kind); seq.append(str(min(t.col - prev, 3))); prev = t.col
    return "|".join(seq)

def fingerprint(path: str) -> dict:
    toks = tokenize(path)
    by_line: dict[int, list[Tok]] = {}
    for t in toks: by_line.setdefault(t.line, []).append(t)
    clusters: dict[str, list[list[Tok]]] = {}
    for ln in sorted(by_line):
        clusters.setdefault(signature(by_line[ln]), []).append(by_line[ln])

    recs = []
    for sig, members in clusters.items():
        heads = {t.raw.upper() for m in members for t in m if t.kind == "KEY"}
        nums  = [float(t.raw) for m in members for t in m if t.kind in ("INT","FLOAT")]
        recs.append({
            "signature": sig,
            "count": len(members),
            "first_line": members[0][0].line,
            "keyword_hits": sorted(heads & KEYS),
            "value_min": min(nums) if nums else None,
            "value_max": max(nums) if nums else None,
            "confidence": round(min(1.0, 0.35*len(heads & KEYS)
                                     + 0.5*(len(members) > 1)), 3),
        })
    recs.sort(key=lambda r: r["count"], reverse=True)
    return {"file": path, "lines": len(by_line),
            "templates": recs,
            "unresolved": [r["signature"] for r in recs if r["confidence"] < 0.5]}

if __name__ == "__main__":
    import sys
    print(json.dumps(fingerprint(sys.argv[1]), indent=2))
