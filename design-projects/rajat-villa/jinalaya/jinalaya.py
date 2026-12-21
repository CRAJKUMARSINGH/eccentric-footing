"""Jinalaya (Jain Mandir) versioned design-file manager + .std reviser.

Naming (STRUDS 8.3-style, 5-letter building name JINLY):
    jinly0.std / jinly0.bld / jinly0D.fds ...  submitted (as-found) design
    jinly1.* ...                              revision 1
    jinly2.* ...                              revision 2, ...

Workstream 1 (review submitted design):  revise_std_from_assessment()
    reads staad_assess findings, upsizes the failing columns' PRIS
    sections and writes the next jinlyN.std for STRUDWIN re-analysis.
Workstream 2 (design afresh):           jinly0.std is the derived deck;
    import into strudwin -> jinly0.bld -> pipeline phases.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent          # design-projects/rajat-villa/jinalaya/
BUILDING = "jinly"                              # 5-letter STRUDS name

STD_EXTS = ("std", "bld", "fds", "cds", "esr", "eea", "otr", "rea", "dsp")


def paths(version: int, ext: str) -> Path:
    return BASE / f"{BUILDING}{version}.{ext}"


def current_version() -> int:
    vs = []
    for p in BASE.glob(f"{BUILDING}*.std"):
        m = re.fullmatch(re.escape(BUILDING) + r"(\d+)\.std", p.name)
        if m:
            vs.append(int(m.group(1)))
    return max(vs) if vs else -1


def next_version() -> int:
    return current_version() + 1


# ---------------------------------------------------------------- .std revise
_RANGE = re.compile(r"(\d+)\s+TO\s+(\d+)")
_ID = re.compile(r"\d+")


def _member_list(tokens: list[str]) -> list[int]:
    """Expand STAAD member lists ('1 TO 12 19 25 TO 30') to member ids."""
    out: list[int] = []
    i = 0
    while i < len(tokens):
        m = _RANGE.match(tokens[i] + " " + (tokens[i + 1] if i + 1 < len(tokens) else ""))
        if m and i + 2 < len(tokens) and tokens[i + 2].upper() == "TO":
            # tokens arrive pre-joined; handle 'A TO B' as three tokens
            pass
        i += 1
    # simpler: operate on the raw string
    return out


def expand_members(spec: str) -> list[int]:
    """Expand '1 TO 12 19 25 TO 30 -' style member specs to ids."""
    spec = spec.replace("-", " ")
    toks = spec.split()
    out: list[int] = []
    i = 0
    while i < len(toks):
        if i + 2 < len(toks) and toks[i + 1].upper() == "TO" and toks[i].isdigit() and toks[i + 2].isdigit():
            out.extend(range(int(toks[i]), int(toks[i + 2]) + 1))
            i += 3
        elif toks[i].isdigit():
            out.append(int(toks[i]))
            i += 1
        else:
            i += 1
    return out


def member_properties(std_text: str) -> dict[int, tuple[float, float]]:
    """Replay MEMBER PROPERTY blocks -> {member: (YD, ZD)} in metres.

    ZD defaults to YD when a statement gives ``PRIS YD`` only. The member list
    is matched strictly (digits / ``TO``) so a section is never grabbed across
    into the following statement.
    """
    props: dict[int, tuple[float, float]] = {}
    pat = re.compile(
        r"((?:\d+\s+TO\s+\d+|\d+)(?:\s+(?:\d+\s+TO\s+\d+|\d+))*)"
        r"\s+PRIS\s+YD\s+([\d.eE+-]+)(?:\s+ZD\s+([\d.eE+-]+))?")
    text = re.sub(r"\s-\s*\n", " ", std_text)   # STAAD '-' line continuation
    for m in pat.finditer(text):
        yd = float(m.group(2))
        zd = float(m.group(3)) if m.group(3) else yd
        for mem in expand_members(m.group(1)):
            props[mem] = (yd, zd)
    return props


def revise_std(src: Path, dst: Path, overrides: dict[int, tuple[float, float]],
               note: str = "") -> dict:
    """Write dst = src + a MEMBER PROPERTY override block before CONSTANTS."""
    text = src.read_text(encoding="utf-8", errors="replace")
    props = member_properties(text)
    applied, missing = {}, []
    for mem, dims in overrides.items():
        if mem in props:
            applied[mem] = (props[mem], dims)
        else:
            missing.append(mem)
    # group override members by identical new dims to keep the block compact
    groups: dict[tuple[float, float], list[int]] = {}
    for mem, dims in overrides.items():
        if mem in props:
            groups.setdefault(dims, []).append(mem)
    pre = [l.strip() for l in text.splitlines() if l.strip()]
    idx = pre.index("CONSTANTS") if "CONSTANTS" in pre else len(pre)
    block_lines = []
    if idx == 0 or pre[idx - 1] != "UNIT METER KN":
        block_lines.append("UNIT METER KN")
    block_lines.append("MEMBER PROPERTY AMERICAN")
    for (yd, zd), mems in sorted(groups.items()):
        mems_sorted = sorted(mems)
        # chunk member ids, wrapping with STAAD '-' continuation
        spec = " ".join(map(str, mems_sorted))
        block_lines.append(f"{spec} PRIS YD {yd:.3f} ZD {zd:.3f}")
    block = "\n".join(block_lines) + "\n"
    if "\nCONSTANTS" in text:
        text = text.replace("\nCONSTANTS", "\n" + block + "CONSTANTS", 1)
    else:
        text = text.rstrip() + "\n" + block
    dst.write_text(text, encoding="utf-8")
    return {"applied": {str(k): {"was": list(v[0]), "now": list(v[1])}
                       for k, v in applied.items()},
            "missing": missing, "note": note}


_HEADER_RE = re.compile(r"^\s*STAAD\s+(SPACE|PLANE)\b", re.I | re.M)


def ensure_staad_header(text: str, name: str = "JINLY") -> str:
    """Prepend ``STAAD SPACE <name>`` when the deck has no analysis-type header.

    STAAD's input grammar requires the analysis-type command (``STAAD SPACE``)
    as the very first line. Decks reconstructed from a STAAD *report* echo
    (``tools.staad_std_extract``) start at ``JOINT COORDINATES`` and drop it.
    STRUDS' STAAD importer then rejects the first structural block it cannot
    place — ``MEMBER INCIDENCES`` -> ``Error, Invalid command!`` — so no member
    is created and every downstream section/group statement cascades to
    ``Beam # N is not found in structure`` (see ``jinly0.err``).
    """
    if _HEADER_RE.search(text):
        return text
    return f"STAAD SPACE {name}\n" + text


def struds_ready(text: str, y_shift: float = 3.0) -> str:
    """Patch a derived .std so STRUDS 2009's STAAD importer accepts it.

    Fixes observed in 'STAAD Import Error' dialogs:
      * missing analysis-type header   -> prepend 'STAAD SPACE <name>'
        (without it the importer rejects MEMBER INCIDENCES and loses every
        member -> the jinly0.err cascade)
      * negative joint Y coordinates  -> shift whole model +y_shift in Y
      * 'UNIT METER MTON' block        -> METER KN (importer requires KN)
      * missing analysis results       -> append PRINT ANALYSIS RESULTS
    """
    lines = text.splitlines()
    out = []
    in_jc = False
    for ln in lines:
        u = ln.strip().upper()
        if u == "JOINT COORDINATES":
            in_jc = True
            out.append(ln)
            continue
        if in_jc:
            head = u.split()[0] if u.split() else ""
            if head and not head[0].isdigit():
                in_jc = False
            else:
                # data line: 'id x y z; id x y z; ...'
                parts = ln.split(";")
                newparts = []
                for p in parts:
                    toks = p.split()
                    if len(toks) == 4 and toks[0].isdigit():
                        try:
                            y = float(toks[2]) + y_shift
                            toks[2] = f"{y:.3f}".rstrip("0").rstrip(".")
                            p = " ".join(toks)
                        except ValueError:
                            pass
                    newparts.append(p)
                out.append(";".join(newparts))
                continue
        if u == "UNIT METER MTON":
            out.append("UNIT METER KN")
            continue
        out.append(ln)
    text = "\n".join(out) + "\n"
    if "PRINT ANALYSIS RESULTS" not in text.upper():
        text = text.replace("FINISH", "PRINT ANALYSIS RESULTS\nFINISH", 1)
    return ensure_staad_header(text)


def struds_ready_file(version: int) -> Path:
    p = paths(version, "std")
    p.write_text(struds_ready(p.read_text(encoding="utf-8", errors="replace")),
                 encoding="utf-8")
    return p


def failing_columns(assessment_json: Path) -> dict[int, float]:
    """{member: interaction_ratio} for FAIL-severity column findings."""
    data = json.loads(assessment_json.read_text(encoding="utf-8"))
    out = {}
    for f in data.get("findings", []):
        if f.get("severity") == "FAIL" and f.get("kind") == "column":
            m = re.search(r"([\d.]+)\s*>", f.get("issue", ""))
            out[int(f["member"])] = float(m.group(1)) if m else 1.0
    return out


def scale_dims(dims: tuple[float, float], factor: float) -> tuple[float, float]:
    return (round(dims[0] * factor, 3), round(dims[1] * factor, 3))


def revise_from_assessment(assessment_json: Path, factor: float = 1.10,
                           version: int | None = None) -> dict:
    """Build the next jinlyN.std upsizing FAIL columns by `factor` (linear)."""
    v = version if version is not None else next_version()
    src = paths(v - 1 if version is None else v - 1, "std")
    if not src.exists():
        # fall back: newest existing jinly*.std
        cands = sorted(BASE.glob(f"{BUILDING}*.std"))
        src = cands[-1]
    fails = failing_columns(assessment_json)
    props = member_properties(src.read_text(encoding="utf-8", errors="replace"))
    overrides = {}
    for mem, ir in fails.items():
        if mem in props:
            # extra margin for higher IR: factor grows ~2% per 0.01 IR over 1.0
            f = factor + max(0.0, ir - 1.0) * 2.0
            overrides[mem] = scale_dims(props[mem], f)
    dst = paths(v, "std")
    report = revise_std(src, dst, overrides,
                        note=f"upsized {len(overrides)} FAIL columns "
                             f"(IR>1.0) by ~{factor:.0%}+margin")
    report["version"] = v
    report["src"] = str(src)
    report["dst"] = str(dst)
    (BASE / f"jinly{v}_revision.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    import sys
    aj = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        BASE / "DESIGN_REPORT_01.assessment.json"
    rep = revise_from_assessment(aj)
    print(json.dumps({k: rep[k] for k in ("version", "src", "dst")}, indent=1))
    print("applied:", len(rep["applied"]), "missing:", rep["missing"])
    for m, d in rep["applied"].items():
        print(f"  member {m}: {d['was']} -> {d['now']}")
