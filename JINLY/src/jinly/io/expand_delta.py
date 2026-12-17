"""Expand a delta .STD (with '<a TO b IDENTICAL TO JINLY0>' placeholders)
into a full standalone .STD by merging records from the parent revision."""
from __future__ import annotations
import re
import pathlib


def _records(block_lines):
    recs = {}
    for l in block_lines:
        for part in l.split(";"):
            t = part.split()
            if t and t[0].lstrip("-").isdigit():
                recs[int(t[0])] = " ".join(t)
    return recs


def _block(lines, start_pat, end_pat):
    s = next(i for i, l in enumerate(lines) if re.match(start_pat, l))
    e = next(i for i in range(s + 1, len(lines)) if re.match(end_pat, lines[i]))
    return lines[s + 1:e]


def _emit_block(recs, per_line=6):
    out, cur, n = [], "", 0
    for k in sorted(recs):
        cur += (" " if cur else "") + recs[k] + ";"
        n += 1
        if n % per_line == 0:
            out.append(cur.rstrip())
            cur = ""
    if cur:
        out.append(cur.rstrip())
    return out


BLOCK_END = re.compile(
    r"MEMBER INCIDENCES|START GROUP|MEMBER PROPERTY|SUPPORTS|CONSTANTS|"
    r"LOAD\b|PERFORM|START CONCRETE|DEFINE|END GROUP")


def expand(delta_path, parent_path, out_path):
    d = pathlib.Path(delta_path).read_text(encoding="latin-1").splitlines()
    p = pathlib.Path(parent_path).read_text(encoding="latin-1").splitlines()

    p_joints = _records(_block(p, r"JOINT COORDINATES", r"MEMBER INCIDENCES"))
    p_members = _records(_block(
        p, r"MEMBER INCIDENCES",
        r"START GROUP DEFINITION|MEMBER PROPERTY|SUPPORTS|CONSTANTS|LOAD\b|PERFORM|START CONCRETE"))

    out, i = [], 0
    mode = None  # 'joints' | 'members' | None
    while i < len(d):
        l = d[i]
        if l.startswith("JOINT COORDINATES"):
            mode = "joints"
            out.append(l); i += 1; continue
        if l.startswith("MEMBER INCIDENCES"):
            mode = "members"
            out.append(l); i += 1; continue
        if mode == "joints" and l.startswith("MEMBER INCIDENCES"):
            mode = "members"; out.append(l); i += 1; continue
        if mode and BLOCK_END.match(l) and not (
                mode == "members" and l.startswith("MEMBER INCIDENCES")):
            if not (mode == "joints" and l.startswith("MEMBER INCIDENCES")):
                mode = None
        if "IDENTICAL TO" in l and mode in ("joints", "members"):
            out += _emit_block(p_joints if mode == "joints" else p_members)
            i += 1
            # emit the delta's own records in this block until block end
            while i < len(d) and not BLOCK_END.match(d[i]):
                rec = _records([d[i]])
                if rec:
                    out += _emit_block(rec)
                i += 1
            continue
        out.append(l)
        i += 1

    pathlib.Path(out_path).write_text("\r\n".join(out) + "\r\n",
                                      encoding="latin-1")
    return out_path


if __name__ == "__main__":
    import sys
    expand(sys.argv[1], sys.argv[2], sys.argv[3])
    print("expanded ->", sys.argv[3])
