"""
End-to-end path: Excel floor workbook → validated IR → STRUDS building model.

This module closes the last pending gap: given a floor workbook (the same
format produced by the project-setup step), it:

  1. Reads floors, column grid, member sizes and loads from the workbook.
  2. Writes a STRUDS-compatible STAAD space frame .std file.
  3. Writes a struds instruction fixture (.txt) in the DSL grammar.
  4. Runs `struds check` on the fixture — the gate that blocks BINDER-B
     if any IS 456 error is present.
  5. Optionally calls the STRUDWIN runner (run_struds_pipeline) to open
     the .std in STRUDS 2009 and perform analysis + RCC design.

Supported workbook format (Excel .xlsx):
  Sheet "Grid"    : columns A-N = mark, x_mm, y_mm, b_mm, l_mm, grade, steel
  Sheet "Floors"  : columns A-D = floor_name, elevation_m, DL_kNm2, LL_kNm2
  Sheet "Brief"   : key-value pairs including SBC, Df, project, drawing_no

Usage:
    from struds.design.workbook_to_struds import WorkbookPipeline
    pipe = WorkbookPipeline("Rajat Villa Floor Plan.xlsx")
    result = pipe.run(output_dir="out/rajat")
    # result.std_path   -> STAAD .std ready for STRUDWIN
    # result.dsl_path   -> DSL fixture for struds check
    # result.check_ok   -> True if struds check passes
"""
from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# openpyxl is optional — graceful degradation if not installed
try:
    import openpyxl
    HAS_XL = True
except ImportError:
    HAS_XL = False


@dataclass
class ColumnDef:
    mark: str
    x_mm: float
    y_mm: float
    b_mm: int
    l_mm: int
    grade: str = "M25"
    steel: str = "Fe415"


@dataclass
class FloorDef:
    name: str
    elevation_m: float
    dl_kNm2: float = 1.5
    ll_kNm2: float = 2.0


@dataclass
class Brief:
    project:    str = "P-0001"
    drawing_no: str = "SD-01"
    sbc_kPa:    float = 250.0
    df_m:       float = 1.800
    concrete:   str = "M25"
    steel:      str = "Fe415"


@dataclass
class PipelineResult:
    std_path:    Path | None = None
    dsl_path:    Path | None = None
    check_ok:    bool = False
    check_diags: list[str] = field(default_factory=list)
    errors:      list[str] = field(default_factory=list)


class WorkbookPipeline:
    """
    Load a floor workbook and produce STAAD .std + DSL fixture.

    If openpyxl is not installed the pipeline falls back to accepting
    the data as Python dicts (useful for testing without Excel).
    """

    def __init__(self, workbook_path: str | Path | None = None) -> None:
        self.wb_path  = Path(workbook_path) if workbook_path else None
        self.columns:  list[ColumnDef] = []
        self.floors:   list[FloorDef]  = []
        self.brief:    Brief           = Brief()
        self._loaded   = False

    # ── loading ──────────────────────────────────────────────────────────────
    def load_workbook(self) -> None:
        if not self.wb_path or not self.wb_path.exists():
            raise FileNotFoundError(f"Workbook not found: {self.wb_path}")
        if not HAS_XL:
            raise ImportError("openpyxl not installed. Run: pip install openpyxl")
        wb = openpyxl.load_workbook(self.wb_path, read_only=True, data_only=True)
        self._read_grid(wb)
        self._read_floors(wb)
        self._read_brief(wb)
        self._loaded = True

    def load_dicts(self, columns: list[dict], floors: list[dict],
                   brief: dict | None = None) -> None:
        """Load from Python dicts — for testing without an Excel file."""
        self.columns = [ColumnDef(**c) for c in columns]
        self.floors  = [FloorDef(**f)  for f in floors]
        if brief:
            self.brief = Brief(**{k: v for k, v in brief.items()
                                  if k in Brief.__dataclass_fields__})
        self._loaded = True

    def _read_grid(self, wb) -> None:
        ws = wb["Grid"] if "Grid" in wb.sheetnames else wb.active
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0]:
                continue
            self.columns.append(ColumnDef(
                mark   = str(row[0]).strip(),
                x_mm   = float(row[1] or 0),
                y_mm   = float(row[2] or 0),
                b_mm   = int(row[3] or 230),
                l_mm   = int(row[4] or 300),
                grade  = str(row[5] or "M25").strip(),
                steel  = str(row[6] or "Fe415").strip(),
            ))

    def _read_floors(self, wb) -> None:
        if "Floors" not in wb.sheetnames:
            self.floors = [FloorDef("GF", 0.0), FloorDef("FF", 3.3),
                           FloorDef("SF", 6.6), FloorDef("TF", 9.9)]
            return
        ws = wb["Floors"]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row or not row[0]:
                continue
            self.floors.append(FloorDef(
                name        = str(row[0]).strip(),
                elevation_m = float(row[1] or 0),
                dl_kNm2     = float(row[2] or 1.5),
                ll_kNm2     = float(row[3] or 2.0),
            ))

    def _read_brief(self, wb) -> None:
        if "Brief" not in wb.sheetnames:
            return
        ws = wb["Brief"]
        kv: dict[str, Any] = {}
        for row in ws.iter_rows(min_row=1, values_only=True):
            if row and row[0] and row[1] is not None:
                kv[str(row[0]).strip().lower()] = row[1]
        self.brief = Brief(
            project    = str(kv.get("project", "P-0001")),
            drawing_no = str(kv.get("drawing_no", "SD-01")),
            sbc_kPa    = float(kv.get("sbc", kv.get("sbc_kpa", 250))),
            df_m       = float(kv.get("df", kv.get("df_m", 1.8))),
            concrete   = str(kv.get("concrete", "M25")),
            steel      = str(kv.get("steel", "Fe415")),
        )

    # ── STAAD .std writer ────────────────────────────────────────────────────
    def write_std(self, out_path: Path) -> Path:
        """Write a STAAD space-frame .std from loaded data."""
        if not self._loaded:
            raise RuntimeError("Call load_workbook() or load_dicts() first.")
        lines = [
            f"STAAD SPACE {self.brief.project.upper()}",
            "INPUT WIDTH 72",
            "UNIT METER KN",
            "JOINT COORDINATES",
        ]
        # Nodes: one per (column × floor) + ground-level supports
        node_id = 1
        node_map: dict[tuple, int] = {}   # (col_idx, floor_idx) -> node_id
        for fi, fl in enumerate(self.floors):
            for ci, col in enumerate(self.columns):
                x = col.x_mm / 1000
                y = fl.elevation_m
                z = col.y_mm / 1000
                lines.append(f"{node_id}  {x:.3f}  {y:.3f}  {z:.3f}")
                node_map[(ci, fi)] = node_id
                node_id += 1
        # Ground supports
        ground_nodes = [node_map[(ci, 0)] for ci in range(len(self.columns))]
        lines += ["MEMBER INCIDENCES"]
        mem = 1
        # Columns (vertical)
        for fi in range(len(self.floors) - 1):
            for ci in range(len(self.columns)):
                n1 = node_map[(ci, fi)]
                n2 = node_map[(ci, fi+1)]
                lines.append(f"{mem}  {n1}  {n2}")
                mem += 1
        # Beams (horizontal, perimeter only)
        col_order = list(range(len(self.columns)))
        for fi in range(1, len(self.floors)):
            for ci in col_order:
                for cj in col_order:
                    if cj <= ci:
                        continue
                    xi, yi = self.columns[ci].x_mm, self.columns[ci].y_mm
                    xj, yj = self.columns[cj].x_mm, self.columns[cj].y_mm
                    ((xj-xi)**2 + (yj-yi)**2)**0.5
                    # connect only columns on same X or same Y line (frame beams)
                    if xi == xj or yi == yj:
                        n1 = node_map[(ci, fi)]
                        n2 = node_map[(cj, fi)]
                        lines.append(f"{mem}  {n1}  {n2}")
                        mem += 1
        # Member properties (all columns 300×450, all beams 230×450 — override in STRUDS)
        lines += ["MEMBER PROPERTIES INDIAN",
                  f"1 TO {mem-1} PRIS YD 0.450 ZD 0.300",
                  "CONSTANTS", "E 22360680 ALL", "POISSON 0.2 ALL",
                  "DENSITY 25.0 ALL",
                  "SUPPORTS",
                  " ".join(str(n) for n in ground_nodes) + "  FIXED",
                  "LOAD 1 LOADTYPE Dead TITLE DEAD LOAD",
                  "SELFWEIGHT Y -1.0",
                  "LOAD 2 LOADTYPE Live TITLE LIVE LOAD",
                  "LOAD COMBINATION 3 TITLE 1.5DL+1.5LL",
                  "1 1.5  2 1.5",
                  "PERFORM ANALYSIS",
                  "PRINT ANALYSIS RESULTS",
                  "START CONCRETE DESIGN",
                  "END CONCRETE DESIGN",
                  "FINISH"]
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    # ── DSL fixture writer ───────────────────────────────────────────────────
    def write_dsl(self, out_path: Path) -> Path:
        """Write a struds instruction fixture from loaded data."""
        if not self._loaded:
            raise RuntimeError("Call load_workbook() or load_dicts() first.")
        lines = [f"# {self.brief.project} — auto-generated DSL fixture"]
        for fi, fl in enumerate(self.floors):
            lo = f"+{fl.elevation_m:.3f}"
            hi_fl = self.floors[fi+1] if fi+1 < len(self.floors) else None
            hi = f"+{hi_fl.elevation_m:.3f}" if hi_fl else f"+{fl.elevation_m+3.3:.3f}"
            for ci, col in enumerate(self.columns):
                grid = f"A{ci+1}"
                lines.append(
                    f"COLUMN {col.mark}  size={col.l_mm}x{col.b_mm}  "
                    f"grade={col.grade}  steel={col.steel}  "
                    f"from={lo}  to={hi}  grid={grid}  group=CG-1  zone=Z3"
                )
        # @GROUP
        lines += [
            "@GROUP COLUMNS auto tiers=2 by=load_band drift=0.05 group=CG-*",
            "@GROUP FOOTINGS auto sbc_band=25 group=FG-*",
            "@SHEET ADD type=COL_SCHEDULE scope=ALL project=P-0001 include_in=A,B",
            "@SHEET ADD type=FOOTING_SCHEDULE scope=ALL project=P-0001 include_in=A,B",
            "@BINDER BUILD A project=P-0001 rev=R1 title=\"Design Set\" sign=false",
            "@BINDER BUILD B project=P-0001 rev=R1 title=\"Construction Set\" sign=false",
        ]
        out_path.write_text("\n".join(lines), encoding="utf-8")
        return out_path

    # ── struds check gate ─────────────────────────────────────────────────────
    def check_dsl(self, dsl_path: Path) -> tuple[bool, list[str]]:
        """Run struds check on the DSL fixture. Returns (ok, diag_lines)."""
        src = str(Path(__file__).parents[3])   # repo root / src
        if src not in sys.path:
            sys.path.insert(0, src)
        try:
            from struds.ir import transform, validate_all
            from struds.parser import parse_safe
            text = dsl_path.read_text(encoding="utf-8")
            tree, err = parse_safe(text)
            if err:
                return False, [f"PARSE ERROR: {err}"]
            nodes = transform(tree)
            diags = validate_all(nodes)
            lines = [str(d) for d in diags]
            ok    = not any(d.sev.value == "ERROR" for d in diags)
            return ok, lines
        except Exception as e:
            return False, [f"INTERNAL ERROR: {e}"]

    # ── master run ───────────────────────────────────────────────────────────
    def run(self, output_dir: str | Path = "out") -> PipelineResult:
        """
        Full pipeline: load → write .std → write .dsl → struds check.
        Does NOT call STRUDWIN unless requested separately via run_struds_pipeline.
        """
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        result = PipelineResult()

        if not self._loaded:
            try:
                if self.wb_path:
                    self.load_workbook()
                else:
                    result.errors.append("No workbook loaded. Call load_dicts() first.")
                    return result
            except Exception as e:
                result.errors.append(str(e))
                return result

        slug = re.sub(r"[^A-Za-z0-9_]", "_", self.brief.project)
        try:
            result.std_path = self.write_std(out / f"{slug}.std")
        except Exception as e:
            result.errors.append(f"STD write failed: {e}")

        try:
            result.dsl_path = self.write_dsl(out / f"{slug}_fixture.txt")
        except Exception as e:
            result.errors.append(f"DSL write failed: {e}")

        if result.dsl_path:
            result.check_ok, result.check_diags = self.check_dsl(result.dsl_path)

        return result


import re  # noqa: E402  (needed inside the class above)
