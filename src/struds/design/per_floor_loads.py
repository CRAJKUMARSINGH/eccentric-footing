"""
Per-floor column load extraction.

Reads a STAAD .std file (or the RAJAT_FIXED.std) and extracts
support reactions for each load combination, giving per-floor
Pu, Mx, My for each column node.

This replaces the 60/40 GF/FF load split estimate.
The extracted data feeds directly into column_design() in design_data.py.

Sources, in order of preference:
  1. `<model>.ANL` / `<model>.anl` sitting next to the .std — the STAAD
     analysis-output file carrying the printed SUPPORT REACTIONS tables.
  2. Reaction tables embedded in the .std itself (some STRUDS exports
     append PRINT SUPPORT REACTION output; rare).
  3. Nothing available -> the caller gets the legacy 60/40 estimate back
     with a Python warning, so downstream design never crashes.
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

# ── STRUDS-verified RAJAT VILLA schedule (RAJATFDR.html + STAAD report) ──────
# P1 = service load incl. self-weight; Pu1 = ultimate (1.5 DL + 1.5 LL).
RAJAT_VERIFIED = {
    "FG1": {"node": "C1", "P1_kN": 694.227, "Pu_kN": 1019.858,
            "Mx_kNm": 7.330, "My_kNm": 5.814, "col_b": 230, "col_l": 300,
            "pos": "corner"},
    "FG3": {"node": "C3", "P1_kN": 694.227, "Pu_kN": 1019.858,
            "Mx_kNm": 7.330, "My_kNm": 5.814, "col_b": 230, "col_l": 300,
            "pos": "corner"},
    "FG2": {"node": "C2", "P1_kN": 1611.517, "Pu_kN": None,
            "Mx_kNm": 25.237, "My_kNm": 0.000, "col_b": 300, "col_l": 450,
            "pos": "interior"},
    "FG4": {"node": "C4", "P1_kN": 1250.567, "Pu_kN": 1917.451,
            "Mx_kNm": 6.611, "My_kNm": 35.502, "col_b": 300, "col_l": 450,
            "pos": "edge"},
    "FG5": {"node": "C5", "P1_kN": 1250.567, "Pu_kN": 1917.451,
            "Mx_kNm": 6.611, "My_kNm": 35.502, "col_b": 300, "col_l": 450,
            "pos": "edge"},
    "FG6": {"node": "C6", "P1_kN": 1283.881, "Pu_kN": 1984.881,
            "Mx_kNm": 3.200, "My_kNm": 36.533, "col_b": 300, "col_l": 525,
            "pos": "edge"},
    "FG7": {"node": "C7", "P1_kN": 1283.881, "Pu_kN": 1984.881,
            "Mx_kNm": 3.200, "My_kNm": 36.533, "col_b": 300, "col_l": 525,
            "pos": "edge"},
    "FG8": {"node": "C8", "P1_kN": 409.442, "Pu_kN": 603.863,
            "Mx_kNm": 3.433, "My_kNm": 5.492, "col_b": 230, "col_l": 300,
            "pos": "corner"},
    "FG9": {"node": "C9", "P1_kN": 1079.369, "Pu_kN": 1628.669,
            "Mx_kNm": 35.684, "My_kNm": 0.000, "col_b": 230, "col_l": 450,
            "pos": "interior"},
    "FG10": {"node": "C10", "P1_kN": 409.442, "Pu_kN": 603.863,
             "Mx_kNm": 3.433, "My_kNm": 5.492, "col_b": 230, "col_l": 300,
             "pos": "corner"},
}

# Column design groups (design_data.py _GROUP_DEF mirror).
GROUP_OF_FG = {
    "FG1": "A", "FG3": "A", "FG4": "B", "FG5": "B",
    "FG6": "C", "FG7": "C", "FG8": "D", "FG10": "D", "FG9": "E",
}

_COMBO_RE = re.compile(r"(?:LOAD\s+COMBINATION|COMBINATION|LOAD\s+CASE)\s+(.+?)\s*$",
                       re.IGNORECASE)
_HEADER_RE = re.compile(r"SUPPORT\s+REACTION", re.IGNORECASE)
_COLNAME_RE = re.compile(r"\b(JOINT|NODE|FX|FY|FZ|MX|MY|MZ)\b", re.IGNORECASE)
_NUM_RE = re.compile(r"^-?\d+(\.\d+)?([Ee][+-]?\d+)?$")


def _anl_candidates(std_path: Path) -> list[Path]:
    stem = std_path.with_suffix("")
    return [stem.with_suffix(".anl"), stem.with_suffix(".ANL"),
            std_path.parent / (std_path.stem + ".anl"),
            std_path.parent / (std_path.stem + ".ANL"),
            std_path.with_suffix(".1.ANL")]


def _parse_reaction_text(text: str) -> dict[str, dict]:
    """Parse SUPPORT REACTIONS blocks out of STAAD output text.

    Rows are token rows whose first token is a numeric joint/node id; the
    column order is taken from the preceding header row when present
    (JOINT/FX/FY/FZ/MX/MY/MZ style), else assumed to be the STAAD default.
    """
    out: dict[str, dict] = {}
    lines = text.splitlines()
    combo = "unknown"
    i = 0
    while i < len(lines):
        m = _COMBO_RE.search(lines[i])
        if m:
            combo = m.group(1).strip()
        if _HEADER_RE.search(lines[i]):
            order: list[str] = []
            j = i
            while j < min(i + 8, len(lines)) and not order:
                names = _COLNAME_RE.findall(lines[j])
                if {"FX", "FY", "MX", "MY"} <= {n.upper() for n in names}:
                    order = [n.upper() for n in names]
                j += 1
            keys = order if order else ["JOINT", "FX", "FY", "FZ", "MX", "MY", "MZ"]
            j = (j if order else i + 1)
            for line in lines[j:j + 400]:
                toks = line.split()
                if len(toks) < 4 or not all(_NUM_RE.match(t) for t in toks):
                    if toks and not _NUM_RE.match(toks[0]):
                        break
                    continue
                vals = dict(zip(keys, toks[:len(keys)], strict=False))
                node = vals.get("JOINT") or vals.get("NODE")
                if node is None:
                    continue
                try:
                    out[str(int(float(node)))] = {
                        "Pu": float(vals.get("FY", 0.0)),
                        "Mx": float(vals.get("MX", 0.0)),
                        "My": float(vals.get("MY", 0.0)),
                        "combo": combo,
                    }
                except ValueError:
                    continue
            i = j + 400
            continue
        i += 1
    return out


def extract_support_reactions(std_path) -> dict[str, dict]:
    """Return {node_id: {"Pu": float, "Mx": float, "My": float, "combo": str}}.

    Falls back to the legacy GF/FF estimate (with a warning) when neither an
    .ANL file nor embedded reaction output exists — never raises for missing
    analysis data.
    """
    std_path = Path(std_path)
    texts: list[tuple[str, str]] = []
    for cand in _anl_candidates(std_path):
        if cand.is_file():
            try:
                texts.append((str(cand), cand.read_text(encoding="utf-8",
                                                        errors="replace")))
            except OSError:
                pass
    if std_path.is_file() and not texts:
        texts.append((str(std_path), std_path.read_text(encoding="utf-8",
                                                        errors="replace")))

    for src, text in texts:
        rows = _parse_reaction_text(text)
        if rows:
            rows["_source"] = src  # type: ignore[assignment]
            return rows

    warnings.warn(
        f"no support-reaction output found for {std_path} "
        f"(looked for .ANL next to the .std and PRINT SUPPORT REACTION "
        f"blocks inside it) — returning the legacy 60/40 GF/FF estimate",
        RuntimeWarning, stacklevel=2)
    est = fallback_estimate()
    est["_source"] = "fallback-60/40-estimate"  # type: ignore[assignment]
    return est


def fallback_estimate() -> dict[str, dict]:
    """Legacy GF/FF split estimate, kept only as the parse failure fallback."""
    rows: dict[str, dict] = {}
    for _fg, d in RAJAT_VERIFIED.items():
        pu = d["Pu_kN"] if d["Pu_kN"] is not None else 1.5 * d["P1_kN"]
        rows[d["node"]] = {"Pu": pu, "Mx": d["Mx_kNm"], "My": d["My_kNm"],
                           "combo": "estimate"}
    return rows


def floor_loads_for_rajat() -> dict:
    """Per-floor column loads for RAJAT VILLA.

    The analysis .ANL for RAJAT_FIXED.std is not available in the repo, so
    this returns the STRUDS-verified schedule values directly instead of a
    percentage split. GF column Pu = verified total Pu for the group; FF
    column Pu is carried at the same verified total as a conservative bound
    until a per-floor .ANL exists — flagged in ``ff_basis``.
    """
    groups: dict[str, dict] = {}
    for fg, gid in GROUP_OF_FG.items():
        d = RAJAT_VERIFIED[fg]
        pu = d["Pu_kN"] if d["Pu_kN"] is not None else round(1.5 * d["P1_kN"], 3)
        g = groups.setdefault(gid, {"FGs": [], "col_b_mm": d["col_b"],
                                    "col_l_mm": d["col_l"]})
        g["FGs"].append(fg)
        g["Pu_kN"] = max(pu, g.get("Pu_kN", 0.0))
        g["Mx_kNm"] = max(d["Mx_kNm"], g.get("Mx_kNm", 0.0))
        g["My_kNm"] = max(d["My_kNm"], g.get("My_kNm", 0.0))
    return {
        "project": "design-projects/rajat-villa/input",
        "source": "STRUDS footing schedule (design-projects/rajat-villa/input/RAJATFDR.html; "
                  "1.50 DL + 1.50 LL)",
        "load_basis": "STRUDS-verified values — not a 60/40 percentage estimate",
        "ff_basis": "FF column carried at the verified group total Pu "
                    "(conservative) — replace with per-floor Pu once "
                    "RAJAT_FIXED.ANL is produced",
        "gf_ff_split": None,
        "groups": groups,
    }
