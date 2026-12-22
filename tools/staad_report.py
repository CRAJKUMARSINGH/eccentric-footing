"""Parse a STAAD.Pro analysis + concrete-design report PDF into structured data.

The report is the text echo STAAD writes into its output (.anl PDF export):
model input (joints, members, PRIS sections, supports, loads), support
reactions, and per-member concrete design results (IS 456 / CODE INDIAN).

Only the STAAD report carries a text layer — drawings in the same folder are
image PDFs and are skipped by ``find_staad_report``.

Usage:
    python tools/staad_report.py "DESIGN REPORT 01.pdf" [-o out.json]
    python tools/staad_report.py "F:/PADAMPRABHU JINALAY"   # auto-detect
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    import pymupdf
except ImportError:  # older installs ship fitz
    import fitz as pymupdf  # type: ignore


# ---------------------------------------------------------------------------
# text extraction
# ---------------------------------------------------------------------------

def pdf_text(path) -> str:
    """Extract the text layer of every page, page-break separated."""
    doc = pymupdf.open(str(path))
    try:
        return "\n".join(page.get_text() for page in doc)
    finally:
        doc.close()


def find_staad_report(folder) -> Path | None:
    """Pick the STAAD design report inside a sample folder.

    Drawings are image PDFs (no text layer); the report is the only PDF with
    a substantial text layer containing 'STAAD' and 'CONCRETE DESIGN'.
    """
    folder = Path(folder)
    candidates = []
    for pdf in sorted(folder.glob("*.pdf")) + sorted(folder.glob("*.PDF")):
        try:
            text = pdf_text(pdf)
        except Exception:
            continue
        if len(text) > 20000 and "STAAD" in text.upper() \
                and "CONCRETE DESIGN" in text.upper():
            candidates.append((len(text), pdf))
    if not candidates:
        return None
    return max(candidates)[1]


# ---------------------------------------------------------------------------
# member-list expansion  ('1 TO 12 19 TO 30 37 ...')
# ---------------------------------------------------------------------------

def _expand_members(spec: str) -> list[int]:
    tokens = spec.split()
    ids: list[int] = []
    i = 0
    while i < len(tokens):
        if i + 2 < len(tokens) and tokens[i + 1].upper() == "TO" \
                and tokens[i].isdigit() and tokens[i + 2].isdigit():
            ids.extend(range(int(tokens[i]), int(tokens[i + 2]) + 1))
            i += 3
        elif tokens[i].isdigit():
            ids.append(int(tokens[i]))
            i += 1
        else:
            i += 1
    return sorted(set(ids))


_MEMBER_SPEC = r"((?:\d+\s+TO\s+\d+|\d+)(?:\s+(?:\d+\s+TO\s+\d+|\d+))*)"


def parse_member_properties(text: str) -> dict[int, dict]:
    """'<members> PRIS YD <d> ZD <b>' lines -> per-member plan dims (m)."""
    props: dict[int, dict] = {}
    for m in re.finditer(
            _MEMBER_SPEC + r"\s+PRIS\s+YD\s+([\d.]+)\s+ZD\s+([\d.]+)", text):
        spec, yd, zd = m.group(1), float(m.group(2)), float(m.group(3))
        for mid in _expand_members(spec):
            props[mid] = {"yd_m": yd, "zd_m": zd}
    for m in re.finditer(_MEMBER_SPEC + r"\s+PRIS\s+YD\s+([\d.]+)(?!\s+ZD)",
                         text):
        spec, yd = m.group(1), float(m.group(2))
        for mid in _expand_members(spec):
            props.setdefault(mid, {"yd_m": yd, "zd_m": yd})
    return props


def parse_model(text: str) -> dict:
    model: dict = {}
    m = re.search(r"UNIT\s+(\w+)\s+(\w+)", text)
    if m:
        model["units"] = {"length": m.group(1), "force": m.group(2)}
    m = re.search(r"NUMBER OF JOINTS\s+(\d+).*?NUMBER OF MEMBERS\s+(\d+)",
                  text, re.S)
    if m:
        model["joints"] = int(m.group(1))
        model["members"] = int(m.group(2))
    m = re.search(r"START CONCRETE DESIGN(.*?)END CONCRETE DESIGN", text, re.S)
    design_block = m.group(1) if m else ""
    if design_block:
        fc = re.search(r"FC\s+(-?[\d.]+)\s+MEMB", design_block)
        if fc:
            model["concrete_fc_kNm2"] = float(fc.group(1))
        for key, pat in (("fy_main", r"FYMAIN\s+(-?[\d.]+)"),
                         ("fy_sec", r"FYSEC\s+(-?[\d.]+)")):
            mm = re.search(pat, design_block)
            if mm:
                model[key] = float(mm.group(1))
        for kind in ("BEAM", "COLUMN"):
            dm = re.search(rf"DESIGN\s+{kind}\s+({_MEMBER_SPEC})",
                           design_block)
            if dm:
                model[f"design_{kind.lower()}_members"] = _expand_members(
                    dm.group(1))
    model["member_properties"] = parse_member_properties(text)
    return model


# ---------------------------------------------------------------------------
# concrete design results
# ---------------------------------------------------------------------------

# Spaced-letter headers, e.g. 'B E A M  N O.      73   D E S I G N  R E S U L T S'
def _design_header(kind: str) -> re.Pattern:
    letters = r"\s*".join(re.escape(ch) for ch in kind)
    return re.compile(
        letters + r"\s*N\s*O\s*\.\s*(\d+)\s*D\s*E\s*S\s*I\s*G\s*N\s*R\s*E\s*S\s*U\s*L\s*T\s*S",
        re.I)


def _blocks(text: str, kind: str):
    """Yield (member_no, block_text) for each design-result block."""
    pat = _design_header(kind)
    ends = list(pat.finditer(text))
    all_heads = sorted(
        list(_design_header("B E A M").finditer(text))
        + list(_design_header("C O L U M N").finditer(text)),
        key=lambda m: m.start())
    for _i, m in enumerate(ends):
        start = m.start()
        nxt = next((h for h in all_heads if h.start() > start), None)
        end = nxt.start() if nxt else len(text)
        # stop at the END OF ... DESIGN RESULTS banner or next section
        tail = text[m.end():end]
        stop = re.search(r"END OF \w+ DESIGN RESULTS|={20,}\s*\n\s*\d+\.", tail)
        yield int(m.group(1)), text[start:m.end() + (stop.start() if stop else len(tail))]


def _first(pattern: str, text: str, cast=str):
    m = re.search(pattern, text, re.S)
    return cast(m.group(1)) if m else None


def parse_beam_designs(text: str) -> list[dict]:
    beams = []
    for no, block in _blocks(text, "B E A M"):
        b = {"member": no, "kind": "beam"}
        b["grade"] = _first(r"\b(M\d+)\b", block)
        b["length_mm"] = _first(r"LENGTH:\s*([\d.]+)\s*mm", block, float)
        m = re.search(r"SIZE:\s*([\d.]+)\s*mm\s*X\s*([\d.]+)\s*mm\s*"
                      r"COVER:\s*([\d.]+)\s*mm", block)
        if m:
            b["b_mm"], b["d_mm"], b["cover_mm"] = map(float, m.groups())
        # reinforcement-area table: TOP/BOTTOM rows of Sq.mm at 5 sections
        for face in ("TOP", "BOTTOM"):
            fm = re.search(rf"\b{face}\s+((?:-?[\d.]+\s*){{1,6}})\n", block)
            if fm:
                b[f"{face.lower()}_area_sqmm"] = [
                    float(x) for x in fm.group(1).split()]
        # provided bars '3-10Ø' and shear '2 legged 8Ø @ 135 mm c/c'
        prov = re.findall(r"(\d+)-(\d+)\s*\S", block)
        b["provided_bars"] = [{"count": int(c), "dia": float(d)}
                              for c, d in prov]
        shear = re.search(r"(\d+)\s*legged\s*(\d+)\s*\S\s*@\s*([\d.]+)\s*mm\s*c/c",
                          block)
        if shear:
            b["shear"] = {"legs": int(shear.group(1)),
                          "dia": float(shear.group(2)),
                          "spacing_mm": float(shear.group(3))}
        vy = re.findall(r"VY\s*=\s*(-?[\d.]+)", block)
        mx = re.findall(r"MX\s*=\s*(-?[\d.]+)", block)
        if vy:
            b["vy_max_kN"] = max(abs(float(v)) for v in vy)
        if mx:
            b["mx_max_kNm"] = max(abs(float(v)) for v in mx)
        beams.append(b)
    return beams


def parse_column_designs(text: str) -> list[dict]:
    cols = []
    for no, block in _blocks(text, "C O L U M N"):
        c = {"member": no, "kind": "column"}
        c["grade"] = _first(r"\b(M\d+)\b", block)
        c["length_mm"] = _first(r"LENGTH:\s*([\d.]+)\s*mm", block, float)
        m = re.search(r"CROSS SECTION:\s*([\d.]+)\s*mm\s*X\s*([\d.]+)\s*mm\s*"
                      r"COVER:\s*([\d.]+)\s*mm", block)
        if m:
            c["b_mm"], c["d_mm"], c["cover_mm"] = map(float, m.groups())
        c["column_type"] = _first(r"(SHORT|LONG)\s+COLUMN", block)
        c["guiding_load_case"] = _first(r"GUIDING LOAD CASE:\s*(\d+)", block, int)
        m = re.search(r"Provide\s+(\d+)\s*-\s*(\d+)\s*dia", block)
        if m:
            c["main_bars"] = {"count": int(m.group(1)), "dia": float(m.group(2))}
        m = re.search(r"ties\s*@\s*([\d.]+)\s*mm\s*c/c", block)
        if m:
            c["tie_spacing_mm"] = float(m.group(1))
        m = re.search(r"Provide\s+(\d+)\s*mm\s*dia", block)
        if m:
            c["tie_dia_mm"] = float(m.group(1))
        m = re.search(r"\(([\d.]+)%", block)
        if m:
            c["steel_pct"] = float(m.group(1))
        caps = re.findall(r"Puz\s*:\s*([\d.]+)\s*Muz\w*\s*:\s*([\d.]+)\s*"
                          r"Muy\w*\s*:\s*([\d.]+)", block)
        if caps:
            c["capacity_knm"] = [{"puz": float(p), "muz": float(mu),
                                  "muy": float(mv)} for p, mu, mv in caps]
        irs = re.findall(r"IR:\s*([\d.]+)", block)
        req_ir = _first(r"INTERACTION RATIO:\s*([\d.]+)", block, float)
        c["interaction_ratios"] = [float(x) for x in irs]
        if req_ir is not None:
            c["reqd_ir"] = req_ir
        cols.append(c)
    return cols


def parse_reactions(text: str) -> list[dict]:
    """SUPPORT REACTIONS rows: JOINT LOAD FORCE-X/Y/Z."""
    reactions = []
    m = re.search(r"SUPPORT REACTIONS(.*?)(?:MEMBER END FORCES|"
                  r"JOINT DISPLACEMENTS|$)", text, re.S)
    if not m:
        return reactions
    for line in m.group(1).splitlines():
        parts = line.split()
        # JOINT LOAD FX FY FZ MX MY MZ
        if len(parts) >= 8 and parts[0].isdigit() and parts[1].isdigit():
            try:
                reactions.append({
                    "joint": int(parts[0]), "load": int(parts[1]),
                    "fx": float(parts[2]), "fy": float(parts[3]),
                    "fz": float(parts[4]), "mx": float(parts[5]),
                    "my": float(parts[6]), "mz": float(parts[7]),
                })
            except ValueError:
                continue
    return reactions


def parse_report(path) -> dict:
    text = pdf_text(path)
    return {
        "source": str(path),
        "model": parse_model(text),
        "beams": parse_beam_designs(text),
        "columns": parse_column_designs(text),
        "reactions": parse_reactions(text),
        "pages": len(pymupdf.open(str(path))),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("pdf", help="STAAD report PDF (or a folder to auto-detect)")
    ap.add_argument("-o", "--out", help="write JSON here (default: stdout)")
    args = ap.parse_args(argv)
    src = Path(args.pdf)
    pdf = find_staad_report(src) if src.is_dir() else src
    if pdf is None:
        print(f"no STAAD report PDF found in {src}", file=sys.stderr)
        return 2
    data = parse_report(pdf)
    out = json.dumps(data, indent=2)
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
        print(f"wrote {args.out} "
              f"(beams={len(data['beams'])} columns={len(data['columns'])} "
              f"reactions={len(data['reactions'])})")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
