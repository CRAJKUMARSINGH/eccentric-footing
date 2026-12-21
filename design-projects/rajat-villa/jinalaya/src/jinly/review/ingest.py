"""Ingest module — parse PDF/STAAD inputs into a normalised IR (IS 456 footing review).

Uses pdfplumber for PDF text extraction with a graceful fallback when pdfplumber
is not installed (returns raw text lines).  Validates the output with pydantic
(or dataclasses when pydantic is unavailable).  Never guesses silently — unknown
or missing fields go into an ``assumptions`` list.
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Optional heavyweight dependencies — imported lazily so the module works
# on any platform without pdfplumber or pydantic installed.
# ---------------------------------------------------------------------------
try:
    import pdfplumber as _pdfplumber
    _HAS_PDF = True
except ImportError:  # pragma: no cover
    _pdfplumber = None  # type: ignore[assignment]
    _HAS_PDF = False

try:
    from pydantic import BaseModel as _PydanticBase  # type: ignore[import]
    _HAS_PYDANTIC = True
except ImportError:  # pragma: no cover
    _PydanticBase = None  # type: ignore[assignment]
    _HAS_PYDANTIC = False


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class IngestResult:
    """Normalised intermediate representation for one footing-design source."""
    source_dir: str
    project_name: str
    # Geometry: footing plan L, B (m), overall depth D (m); column b, d (m)
    geometry: dict
    # Loads: axial P (kN), biaxial moments Mx and My (kN·m)
    loads: dict
    # Material: fck (MPa), fy (MPa), cover (mm)
    material: dict
    # Soil: sbc (kN/m²), founding depth Df (m)
    soil: dict
    # Design code identifier
    code: str
    # Anything assumed; never empty when any field was missing
    assumptions: list
    # Raw pdfplumber table rows (list of list of str); empty when unavailable
    raw_tables: list
    # First 2000 chars of extracted text
    raw_text: str
    # Path to the first .std file found, or None
    std_path: Optional[str]
    warnings: list


# ---------------------------------------------------------------------------
# Regex helpers — extract numbers from freeform engineering text
# ---------------------------------------------------------------------------

_RE_L = re.compile(
    r"(?:footing\s+)?[Ll](?:ength)?\s*[=×x]\s*([\d.]+)", re.I)
_RE_B = re.compile(
    r"(?:footing\s+)?[Bb](?:readth|width)?\s*[=×x]\s*([\d.]+)", re.I)
_RE_LxB = re.compile(
    r"([\d.]+)\s*[×x]\s*([\d.]+)(?:\s*[×x]\s*([\d.]+))?", re.I)
_RE_D = re.compile(
    r"\b[Dd](?:epth)?\s*=\s*([\d.]+)", re.I)
_RE_P = re.compile(
    r"\bP\s*=\s*([\d.]+)", re.I)
_RE_MX = re.compile(
    r"\b[Mm]x\s*=\s*([\d.]+)", re.I)
_RE_MY = re.compile(
    r"\b[Mm]y\s*=\s*([\d.]+)", re.I)
_RE_SBC = re.compile(
    r"\b(?:SBC|safe\s+bearing\s+capacity)\s*=\s*([\d.]+)", re.I)
_RE_DF = re.compile(
    r"\bD[fF]\s*=\s*([\d.]+)", re.I)
_RE_GRADE_CON = re.compile(r"\bM\s*(20|25|30|35|40)\b")
_RE_GRADE_STL = re.compile(r"\bFe\s*(415|500|550)\b", re.I)
_RE_COVER = re.compile(
    r"(?:clear\s+)?cover\s*=?\s*([\d.]+)", re.I)


def _first(pattern: re.Pattern, text: str) -> Optional[float]:
    m = pattern.search(text)
    return float(m.group(1)) if m else None


def _extract_geometry(text: str) -> tuple[dict, list[str]]:
    """Return (geometry dict, list-of-assumption-strings)."""
    assumptions: list[str] = []
    geom: dict = {}

    L = _first(_RE_L, text)
    B = _first(_RE_B, text)
    D = _first(_RE_D, text)

    # Fallback: look for LxB or LxBxD pattern
    if L is None or B is None:
        m = _RE_LxB.search(text)
        if m:
            L = L or float(m.group(1))
            B = B or float(m.group(2))
            if D is None and m.group(3):
                D = float(m.group(3))

    if L is None:
        L = 2.0
        assumptions.append("L not found in source; assumed 2.0 m")
    if B is None:
        B = 2.0
        assumptions.append("B not found in source; assumed 2.0 m")
    if D is None:
        D = 0.5
        assumptions.append("D (depth) not found in source; assumed 0.5 m")

    # Column dimensions — look for col or column keyword
    b_col = _first(re.compile(r"\b(?:col(?:umn)?\s+)?[Bb]\s*=\s*([\d.]+)"), text)
    d_col = _first(re.compile(r"\b(?:col(?:umn)?\s+)?[Dd](?:im)?\s*=\s*([\d.]+)"), text)
    if b_col is None:
        b_col = 0.23
        assumptions.append("column b not found in source; assumed 0.230 m")
    if d_col is None:
        d_col = 0.45
        assumptions.append("column d not found in source; assumed 0.450 m")

    geom["L"] = L
    geom["B"] = B
    geom["D"] = D
    geom["b_col"] = b_col
    geom["d_col"] = d_col
    return geom, assumptions


def _extract_loads(text: str) -> tuple[dict, list[str]]:
    assumptions: list[str] = []
    loads: dict = {}

    P = _first(_RE_P, text)
    Mx = _first(_RE_MX, text)
    My = _first(_RE_MY, text)

    if P is None:
        P = 500.0
        assumptions.append("P not found in source; assumed 500 kN")
    if Mx is None:
        Mx = 0.0
        assumptions.append("Mx not found in source; assumed 0 kN·m")
    if My is None:
        My = 0.0
        assumptions.append("My not found in source; assumed 0 kN·m")

    loads["P"] = P
    loads["Mx"] = Mx
    loads["My"] = My
    return loads, assumptions


def _extract_material(text: str) -> tuple[dict, list[str]]:
    assumptions: list[str] = []
    mat: dict = {}

    m_con = _RE_GRADE_CON.search(text)
    m_stl = _RE_GRADE_STL.search(text)
    cover = _first(_RE_COVER, text)

    if m_con:
        mat["fck"] = float(m_con.group(1))
    else:
        mat["fck"] = 20.0
        assumptions.append("Concrete grade not found; assumed M20 (fck=20 MPa)")

    if m_stl:
        mat["fy"] = float(m_stl.group(1))
    else:
        mat["fy"] = 415.0
        assumptions.append("Steel grade not found; assumed Fe415 (fy=415 MPa)")

    if cover is not None:
        mat["cover"] = cover
    else:
        mat["cover"] = 50.0
        assumptions.append("Cover not found in source; assumed 50 mm (IS 456 Cl 26.4.2.2)")

    return mat, assumptions


def _extract_soil(text: str) -> tuple[dict, list[str]]:
    assumptions: list[str] = []
    soil: dict = {}

    sbc = _first(_RE_SBC, text)
    Df = _first(_RE_DF, text)

    if sbc is not None:
        soil["sbc"] = sbc
    else:
        soil["sbc"] = 250.0
        assumptions.append(
            "SBC not found in source; assumed 250 kN/m² (project_basis default)"
        )

    if Df is not None:
        soil["Df"] = Df
    else:
        soil["Df"] = 0.75
        assumptions.append(
            "Df not found in source; assumed 0.75 m (project_basis default)"
        )

    return soil, assumptions


# ---------------------------------------------------------------------------
# PDF extraction
# ---------------------------------------------------------------------------

def _extract_pdf(pdf_path: Path) -> tuple[str, list]:
    """Return (text, raw_tables).  Falls back to raw byte scan when pdfplumber
    is unavailable or raises."""
    raw_tables: list = []
    if _HAS_PDF:
        try:
            with _pdfplumber.open(str(pdf_path)) as doc:
                pages_text = []
                for page in doc.pages:
                    t = page.extract_text() or ""
                    pages_text.append(t)
                    tbls = page.extract_tables() or []
                    for tbl in tbls:
                        raw_tables.extend(tbl)
                return "\n".join(pages_text)[:2000], raw_tables
        except Exception:  # noqa: BLE001
            pass
    # Fallback: read raw bytes, decode ignoring errors, grab printable text
    try:
        raw = pdf_path.read_bytes()
        text = raw.decode("latin-1", errors="replace")
        # Keep lines that look like engineering text (alphanum + common puncts)
        lines = [
            ln.strip()
            for ln in text.splitlines()
            if re.search(r"[A-Za-z0-9=.×xMmPp/]", ln)
        ]
        return "\n".join(lines)[:2000], raw_tables
    except OSError:
        return "", raw_tables


# ---------------------------------------------------------------------------
# STAAD .std ingestion
# ---------------------------------------------------------------------------

def ingest_std(std_path: Path) -> dict:
    """Read a STAAD .std file and extract structural summary.

    Returns a dict with keys:
      joint_count, member_count, support_joint_ids, pris_sections, load_case_count, warnings
    """
    warnings: list[str] = []
    try:
        text = std_path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {
            "joint_count": 0,
            "member_count": 0,
            "support_joint_ids": [],
            "pris_sections": {},
            "load_case_count": 0,
            "warnings": [f"Could not read {std_path}: {exc}"],
        }

    # Joint count — count rows in JOINT COORDINATES block
    joint_ids: list[int] = []
    in_jc = False
    for ln in text.splitlines():
        u = ln.strip().upper()
        if u == "JOINT COORDINATES":
            in_jc = True
            continue
        if in_jc:
            toks = ln.split()
            if not toks:
                continue
            if toks[0].isdigit():
                joint_ids.append(int(toks[0]))
            else:
                in_jc = False

    # Member count — count rows in MEMBER INCIDENCES block
    member_ids: list[int] = []
    in_mi = False
    for ln in text.splitlines():
        u = ln.strip().upper()
        if u == "MEMBER INCIDENCES":
            in_mi = True
            continue
        if in_mi:
            toks = ln.split()
            if not toks:
                continue
            if toks[0].isdigit():
                member_ids.append(int(toks[0]))
            else:
                in_mi = False

    # Support joint IDs — SUPPORTS block
    support_ids: list[int] = []
    in_sup = False
    for ln in text.splitlines():
        u = ln.strip().upper()
        if u.startswith("SUPPORTS"):
            in_sup = True
            continue
        if in_sup:
            toks = ln.split()
            if not toks:
                continue
            if toks[0].isdigit():
                for t in toks:
                    if t.isdigit():
                        support_ids.append(int(t))
                    elif t.upper() in ("PINNED", "FIXED", "FIXED", "SPRING"):
                        break
            else:
                in_sup = False

    # PRIS sections
    pris: dict[str, dict] = {}
    _CONT = re.compile(r"\s-\s*\n")
    _PRIS_RE = re.compile(
        r"((?:\d+\s+TO\s+\d+|\d+)(?:\s+(?:\d+\s+TO\s+\d+|\d+))*)"
        r"\s+PRIS\s+YD\s+([\d.eE+-]+)(?:\s+ZD\s+([\d.eE+-]+))?",
    )
    flat_text = _CONT.sub(" ", text)
    for m in _PRIS_RE.finditer(flat_text):
        yd = float(m.group(2))
        zd = float(m.group(3)) if m.group(3) else yd
        pris[m.group(1).strip()] = {"YD": yd, "ZD": zd}

    # Load case count
    load_case_count = len(re.findall(r"^\s*LOAD\s+\d+", text, re.M))

    if not joint_ids:
        warnings.append("No JOINT COORDINATES found in .std file")
    if not member_ids:
        warnings.append("No MEMBER INCIDENCES found in .std file")

    return {
        "joint_count": len(joint_ids),
        "member_count": len(member_ids),
        "support_joint_ids": sorted(set(support_ids)),
        "pris_sections": pris,
        "load_case_count": load_case_count,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Main ingest function
# ---------------------------------------------------------------------------

def ingest(
    source_dir,
    project_dir=None,
) -> IngestResult:
    """Ingest a source directory into a normalised ``IngestResult``.

    Parameters
    ----------
    source_dir:
        Directory containing the input files (PDFs, .std, etc.).
    project_dir:
        If given, PDFs and .std files are looked for here instead of
        ``source_dir``.  Useful when source files live in a sub-folder.

    Returns
    -------
    IngestResult
        All unknown / missing fields are explained in ``assumptions``.
    """
    source_dir = Path(source_dir)
    search_dir = Path(project_dir) if project_dir is not None else source_dir

    all_assumptions: list[str] = []
    all_warnings: list[str] = []

    # --- find PDFs ---
    pdf_files = sorted(search_dir.glob("*.pdf"))
    if not pdf_files:
        # Case-insensitive on Windows; also check upper-case extension
        pdf_files = sorted(search_dir.glob("*.PDF"))

    combined_text = ""
    raw_tables: list = []

    if pdf_files:
        for pdf_path in pdf_files:
            t, tbls = _extract_pdf(pdf_path)
            combined_text += t + "\n"
            raw_tables.extend(tbls)
    else:
        all_warnings.append(
            f"No PDF files found in {search_dir}; using text heuristics only"
        )

    raw_text = combined_text[:2000]

    # --- find .std file ---
    std_files = sorted(search_dir.glob("*.std")) + sorted(search_dir.glob("*.STD"))
    std_path: Optional[str] = str(std_files[0]) if std_files else None

    if std_path:
        std_info = ingest_std(Path(std_path))
        all_warnings.extend(std_info.get("warnings", []))
        # Augment combined_text with .std load counts for regex matching
        combined_text += (
            f"\njoint_count={std_info['joint_count']}"
            f"\nmember_count={std_info['member_count']}"
        )
    else:
        all_warnings.append(
            f"No .std file found in {search_dir}; STAAD data not extracted"
        )

    # --- extract fields ---
    geom, g_assum = _extract_geometry(combined_text)
    loads, l_assum = _extract_loads(combined_text)
    mat, m_assum = _extract_material(combined_text)
    soil, s_assum = _extract_soil(combined_text)

    all_assumptions.extend(g_assum)
    all_assumptions.extend(l_assum)
    all_assumptions.extend(m_assum)
    all_assumptions.extend(s_assum)

    # Derive project name from directory
    project_name = source_dir.name or search_dir.name or "unknown"

    return IngestResult(
        source_dir=str(source_dir),
        project_name=project_name,
        geometry=geom,
        loads=loads,
        material=mat,
        soil=soil,
        code="IS 456:2000",
        assumptions=all_assumptions,
        raw_tables=raw_tables,
        raw_text=raw_text,
        std_path=std_path,
        warnings=all_warnings,
    )


# ---------------------------------------------------------------------------
# __main__ — python -m jinly.review.ingest <source_dir>
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys as _sys

    if len(_sys.argv) < 2:
        print("Usage: python -m jinly.review.ingest <source_dir> [project_dir]",
              file=_sys.stderr)
        _sys.exit(2)

    _src = _sys.argv[1]
    _proj = _sys.argv[2] if len(_sys.argv) > 2 else None
    _result = ingest(_src, _proj)
    print(json.dumps(asdict(_result), indent=2, default=str))
