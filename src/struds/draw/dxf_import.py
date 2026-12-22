"""
DXF-to-calculator import.

Reads a DXF file (or DXF-like coordinate JSON exported from the drawing-
intake module) and produces a list of column-candidate dicts that the
footing-pressure calculator and the instruction DSL can consume directly.

Supported inputs:
  1. DXF r12/r2000+ — extracts INSERT entities (block references at plan
     level) and LINE/POLYLINE perimeter rectangles as column outlines.
  2. Coordinate JSON  — format exported by the drawing-intake "Export JSON"
     button: {"columns": [{"mark":"C1","x":0,"y":0,"b":230,"l":300}, ...]}
  3. Plain text brief — tab/comma separated: mark, x_mm, y_mm, b_mm, l_mm

Output: list of dicts, one per column:
    {"mark": "C1", "x_mm": 0, "y_mm": 0, "b_mm": 230, "l_mm": 300,
     "source": "dxf|json|txt"}

Usage:
    from struds.draw.dxf_import import load
    cols = load("drawing.dxf")
    cols = load("coords.json")
    cols = load("brief.txt")
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path


class ImportError(Exception):
    pass


def load(path: str | Path) -> list[dict]:
    """Auto-detect format and return column list."""
    p = Path(path)
    if not p.exists():
        raise ImportError(f"File not found: {p}")
    suffix = p.suffix.lower()
    if suffix == ".dxf":
        return _from_dxf(p)
    if suffix == ".json":
        return _from_json(p)
    if suffix in (".txt", ".csv"):
        return _from_text(p)
    # Try JSON first, then text
    try:
        return _from_json(p)
    except (json.JSONDecodeError, KeyError):
        return _from_text(p)


# ── DXF parser (no external deps — pure regex on ASCII DXF) ──────────────────
def _from_dxf(p: Path) -> list[dict]:
    """
    Extract INSERT entities from an ASCII DXF.
    Each INSERT block reference is treated as a column.
    Block name used as mark if it starts with 'C'; otherwise auto-numbered.
    INSERT coords are in the DXF drawing units (assumed mm).
    For block size we look for BLOCK definitions with two LINE entities
    forming the rectangle — if not found, use a 300×300 default.
    """
    text = p.read_text(encoding="utf-8", errors="replace")

    # Parse block definitions -> dimensions
    block_dims: dict[str, tuple[int, int]] = {}
    for blk_match in re.finditer(
        r"BLOCK\b.*?ENDBLK", text, re.DOTALL
    ):
        blk = blk_match.group()
        bname = _dxf_value(blk, "2")
        if not bname:
            continue
        pts = re.findall(r"10\s*\n\s*([\-\d\.]+)\s*\n\s*20\s*\n\s*([\-\d\.]+)", blk)
        if len(pts) >= 2:
            xs = [float(x) for x, _ in pts]
            ys = [float(y) for _, y in pts]
            w  = abs(max(xs) - min(xs))
            h  = abs(max(ys) - min(ys))
            if w > 0 and h > 0:
                block_dims[bname] = (int(round(w)), int(round(h)))

    # Parse INSERT entities
    cols: list[dict] = []
    counter = 1
    for ins_match in re.finditer(
            r"INSERT\b.*?(?=\nENTITIES|\nEOF|\nINSERT|\nSECTION)", text, re.DOTALL):
        ins = ins_match.group()
        bname = _dxf_value(ins, "2") or ""
        x_str = _dxf_value(ins, "10")
        y_str = _dxf_value(ins, "20")
        if x_str is None or y_str is None:
            continue
        x = float(x_str)
        y = float(y_str)
        b, lmm = block_dims.get(bname, (300, 300))
        mark = bname if re.match(r"C\d+", bname, re.I) else f"C{counter}"
        cols.append({"mark": mark.upper(), "x_mm": int(round(x)),
                     "y_mm": int(round(y)), "b_mm": b, "l_mm": lmm,
                     "source": "dxf"})
        counter += 1

    if not cols:
        raise ImportError("No INSERT entities found in DXF. "
                          "Ensure the drawing has block references for columns.")
    return _deduplicate(cols)


def _dxf_value(text: str, code: str) -> str | None:
    """Return the value following a group code line."""
    m = re.search(rf"^\s*{re.escape(code)}\s*\n\s*(.*?)\s*$", text, re.MULTILINE)
    return m.group(1) if m else None


# ── JSON parser ───────────────────────────────────────────────────────────────
def _from_json(p: Path) -> list[dict]:
    """Parse column data from a JSON file.

    Accepts three shapes that the drawing-intake / geometry-handoff pipeline
    produces:

    1. **Handoff list** (geometry_handoff / /api/import/dxf output):
       ``{"columns": [{"mark":"C1","x_mm":5569,"y_mm":9734,"b_mm":230,"l_mm":300}, ...]}``
       Also accepts the ``x/y/b/l`` short-key aliases.

    2. **Preview map** (Flask /drafting preview response):
       ``{"columns": {"C1": [cx, cy, w_pts, h_pts], ...}}``
       The tuple values are PDF-point coordinates; ``w_pts`` and ``h_pts`` are
       treated as column dimensions in mm when they are in the plausible column
       range (50–2000 mm).  Coordinates default to 0 because the preview frame
       has no world-coordinate origin; callers should prefer the handoff format.

    3. **Candidates map** (column_candidates from geometry_handoff):
       ``{"column_candidates": {"C1": [x_m, z_m], ...}}``
       Metre coordinates are converted to mm; dimensions default to 230×300.
       Useful when only position, not section size, is available.
    """
    data = json.loads(p.read_text(encoding="utf-8"))
    raw = data.get("columns") or data.get("nodes")

    # Shape 2: preview map — {"columns": {"C1": [cx, cy, w, h], ...}}
    if isinstance(raw, dict):
        out = []
        for mark, val in raw.items():
            if isinstance(val, (list, tuple)) and len(val) >= 2:
                # val = (cx, cy, w_pts, h_pts) — treat w/h as mm if plausible
                b = (int(round(float(val[2])))
                     if len(val) >= 3 and 50 <= float(val[2]) <= 2000 else 230)
                lmm = (int(round(float(val[3])))
                       if len(val) >= 4 and 50 <= float(val[3]) <= 2000 else 300)
                out.append({"mark": str(mark), "x_mm": 0, "y_mm": 0,
                            "b_mm": b, "l_mm": lmm, "source": "json-preview"})
            else:
                out.append({"mark": str(mark), "x_mm": 0, "y_mm": 0,
                            "b_mm": 230, "l_mm": 300, "source": "json-preview"})
        if out:
            return out
        raise ImportError("JSON 'columns' map is empty.")

    # Shape 3: column_candidates fallback — {"column_candidates": {"C1": [x_m, z_m]}}
    if not raw:
        candidates = data.get("column_candidates")
        if isinstance(candidates, dict) and candidates:
            out = []
            for mark, coords in candidates.items():
                if isinstance(coords, (list, tuple)) and len(coords) >= 2:
                    x_mm = int(round(float(coords[0]) * 1000))
                    y_mm = int(round(float(coords[1]) * 1000))
                else:
                    x_mm = y_mm = 0
                out.append({"mark": str(mark), "x_mm": x_mm, "y_mm": y_mm,
                            "b_mm": 230, "l_mm": 300, "source": "json-candidates"})
            return out
        raise ImportError(
            "JSON must have a 'columns' list, a 'columns' map, "
            "or a 'column_candidates' map."
        )

    # Shape 1: handoff list — [{"mark","x_mm","y_mm","b_mm","l_mm"}, ...]
    out = []
    for item in raw:
        mark = str(item.get("mark") or item.get("id") or "C?")
        x    = int(float(item.get("x", item.get("x_mm", 0))))
        y    = int(float(item.get("y", item.get("y_mm", 0))))
        b    = int(float(item.get("b", item.get("b_mm", 230))))
        lmm  = int(float(item.get("l", item.get("l_mm", 300))))
        out.append({"mark": mark, "x_mm": x, "y_mm": y,
                    "b_mm": b, "l_mm": lmm, "source": "json"})
    return _deduplicate(out)


# ── Plain text / CSV parser ───────────────────────────────────────────────────
def _from_text(p: Path) -> list[dict]:
    """
    Expected columns (header optional): mark, x, y, b, l
    Delimiter: tab or comma.
    """
    text = p.read_text(encoding="utf-8", errors="replace")
    delim = "\t" if "\t" in text else ","
    reader = csv.reader(text.splitlines(), delimiter=delim)
    out = []
    for i, row in enumerate(reader):
        row = [c.strip() for c in row]
        if not row or not row[0]:
            continue
        if i == 0 and not re.match(r"^C\d+$", row[0], re.I):
            continue   # skip header
        try:
            mark = row[0].upper()
            x    = int(float(row[1])) if len(row) > 1 else 0
            y    = int(float(row[2])) if len(row) > 2 else 0
            b    = int(float(row[3])) if len(row) > 3 else 230
            lmm  = int(float(row[4])) if len(row) > 4 else 300
        except (ValueError, IndexError):
            continue
        out.append({"mark": mark, "x_mm": x, "y_mm": y,
                    "b_mm": b, "l_mm": lmm, "source": "txt"})
    if not out:
        raise ImportError("Could not parse any column rows from text file.")
    return out


def _deduplicate(cols: list[dict]) -> list[dict]:
    """Remove duplicates by mark; keep first occurrence."""
    seen: set[str] = set()
    out  = []
    for c in cols:
        if c["mark"] not in seen:
            seen.add(c["mark"])
            out.append(c)
    return out


# ── Export to DSL instructions ────────────────────────────────────────────────
def to_dsl(cols: list[dict], project: str = "P-1001",
           grade: str = "M25", steel: str = "Fe415",
           floor_from: str = "+0.000", floor_to: str = "+3.300",
           group_prefix: str = "CG") -> str:
    """
    Convert imported columns to struds instruction DSL text.
    Each column gets a COLUMN line; a simple @GROUP follows.
    """
    lines = [f"# Auto-generated from DXF/JSON import — {project}"]
    for i, c in enumerate(cols):
        mark   = c["mark"]
        grid   = f"A{i+1}"   # placeholder grid ref
        f"{group_prefix}-{(i//4)+1}"
        lines.append(
            f"COLUMN {mark}  size={c['l_mm']}x{c['b_mm']}  grade={grade}  "
            f"steel={steel}  from={floor_from}  to={floor_to}  "
            f"grid={grid}  group=CG-1  zone=Z3"
        )
    lines.append("@GROUP COLUMNS auto tiers=2 by=load_band drift=0.05 group=CG-*")
    return "\n".join(lines)
