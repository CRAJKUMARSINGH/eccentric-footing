"""Structural-similitude fingerprint of a vendor file (jinly Part C.3 port).

Typed-token signatures per line, clustered by shape, cross-matched against a
seeded keyword dictionary.  Used on ``RAJAT.std`` (text) and, read-tolerantly
in ``latin-1``, on the STRUDS binaries ``RAJATD.fds`` / ``RAJATD.cds`` so the
review can state honestly how much of the vendor design data is parsed
(``none`` today) and how much is still signature-only.
"""
from __future__ import annotations

import re

TOKEN = re.compile(r"\S+")
KEYS = {"STOREY", "BEAM", "COL", "SLAB", "LOAD", "GRID", "X", "Y", "Z", "FCK",
        "FY", "ZONE", "SBC", "SUPPORT", "NODE", "MEMB", "SEC", "MAT",
        "FOOT", "GROUP", "COLUMN", "DEPTH", "COVER", "BAR"}


def classify(raw: str) -> str:
    if raw.upper() in KEYS:
        return "KEY"
    if re.fullmatch(r"[+-]?\d+", raw):
        return "INT"
    if re.fullmatch(r"[+-]?\d*\.\d+", raw):
        return "FLOAT"
    if re.fullmatch(r"[A-Za-z_]\w*", raw):
        return "ALPHA"
    return "SEP"


def signature(tokens: list[tuple[int, str]]) -> str:
    if not tokens:
        return "BLANK"
    seq, prev = [], tokens[0][0]
    for col, kind in tokens:
        seq.append(kind)
        seq.append(str(min(col - prev, 3)))
        prev = col
    return "|".join(seq)


def fingerprint_text(text: str) -> dict:
    clusters: dict[str, list[list[tuple[int, str]]]] = {}
    lines = 0
    for ln, line in enumerate(text.splitlines(), 1):
        toks = [(m.start(), classify(m.group(0)))
                for m in TOKEN.finditer(line)]
        if toks:
            lines += 1
        clusters.setdefault(signature(toks), []).append(toks)
    recs = []
    for sig, members in clusters.items():
        heads = {t.upper() for toks in members for _, t in toks}
        recs.append({
            "signature": sig[:96],
            "count": len(members),
            "keyword_hits": sorted(h for h in heads if h in KEYS)[:12],
        })
    recs.sort(key=lambda r: r["count"], reverse=True)
    return {"non_blank_lines": lines,
            "record_kinds": len(recs),
            "templates": recs[:40],
            "text_parsable": True}


def fingerprint_binary(path) -> dict:
    """Signature-only probe of a vendor binary (never treated as a parse)."""
    data = path.read_bytes()
    printable = sum(1 for b in data[:65536] if 32 <= b < 127 or b in (9, 10, 13))
    sample = data[:65536].decode("latin-1", errors="replace")
    fp = fingerprint_text(sample)
    return {
        "bytes": len(data),
        "printable_ratio_64k": round(printable / max(1, min(len(data), 65536)), 3),
        "ascii_signature_probe": fp,
        "text_parsable": False,
        "note": ("vendor binary; STRUDWIN TLV object graph — class names "
                 "CIndvFootInfoData / CFootGroup / CColGroup; schedule fields "
                 "decoded as LE floats (see 04_review/fds_cds_decode.md)"),
    }
