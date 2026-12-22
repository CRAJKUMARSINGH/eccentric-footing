"""Local console + landing page. Binds 127.0.0.1 only.

Run:  python -m struds.web.app        (or: uvicorn struds.web.app:app)
Open: http://127.0.0.1:8000
"""
from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from struds import parser, pipeline
from struds.gate import Gate, GateError
from struds.rules import engine
from struds.web import workflow
from struds.web.jobs import Queue

app = FastAPI(title="STRUDS console")
DB = Path("struds.db")
OUT = Path("out")
QUEUE = Queue()
STATIC = Path(__file__).parent / "static"


@app.get("/workflow", include_in_schema=False)
def workflow_page() -> FileResponse:
    return FileResponse(STATIC / "workflow.html")


@app.get("/drafting/eccentric", include_in_schema=False)
def eccentric_page() -> FileResponse:
    return FileResponse(STATIC / "eccentric.html")


@app.post("/api/eccentric/{fmt}")
def eccentric_export(fmt: str, records: list[dict]) -> Response:
    from struds.web.footing_views import render
    if fmt not in ("pdf", "zip"):
        raise HTTPException(400, "Choose pdf or zip.")
    try:
        data = render(records, package=fmt == "zip")
    except ImportError:
        raise HTTPException(503, "Install PyMuPDF for PDF and ezdxf for the CAD package.") from None
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return Response(content=data, media_type="application/" + fmt,
                    headers={"Content-Disposition": f"attachment; filename=ECCENTRIC-A4.{fmt}"})


@app.get("/api/workflow")
def workflow_guide() -> dict:
    return {"guide": workflow.GUIDE, "modes": workflow.MODES,
            "components": workflow.COMPONENTS, "engine": "console"}


@app.post("/api/workflow")
def workflow_action(data: dict) -> dict:
    try:
        return workflow.register(data)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None


class ParseBody(BaseModel):
    text: str


class CheckBody(BaseModel):
    text: str
    project: str
    rev: str


class BuildBody(BaseModel):
    text: str
    project: str
    rev: str
    title: str
    approver: str
    code: str = "AB"          # "A", "B" or "AB" (both — the standard output)
    pdfa: str = "2b"


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/sample")
def api_sample() -> FileResponse:
    root = Path(__file__).parents[3]
    for cand in (root / "fixtures/demo.txt", Path("fixtures/demo.txt"),
                 root / "fixtures/valid.txt", Path("fixtures/valid.txt")):
        if cand.is_file():
            return FileResponse(cand, media_type="text/plain")
    raise HTTPException(404, "no sample fixture")


@app.post("/api/parse")
def api_parse(b: ParseBody) -> dict:
    try:
        nodes = parser.parse(b.text)
    except parser.ParseError as e:
        raise HTTPException(422, str(e.diag)) from None
    diags = [str(d) for d in parser.validate(nodes)]
    return {"ok": not any(d.startswith("ERROR") for d in diags), "diags": diags,
            "count": len(nodes)}


@app.post("/api/check")
def api_check(b: CheckBody) -> dict:
    try:
        nodes = parser.parse(b.text)
    except parser.ParseError as e:
        raise HTTPException(422, str(e.diag)) from None
    job = QUEUE.submit("check", lambda j: _run_check(j, nodes, b), total=3)
    return {"job": job.id}


def _run_check(job, nodes, b) -> dict:
    job.step("parsing")
    job.step("rules")
    rep = engine.run(nodes, b.project, b.rev, ["IS456"])
    engine.write(rep, OUT / "checks")
    job.step("recording")
    v = Gate(DB).record_check(b.project, b.rev, rep)
    return {"verdict": v, "errors": len(rep.errors), "warns": len(rep.warns),
            "report": rep.to_text()}


@app.post("/api/build")
def api_build(b: BuildBody) -> dict:
    try:
        version = workflow.require_binder(b.project, b.rev, instructions=b.text)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from None
    try:
        nodes = parser.parse(b.text)
    except parser.ParseError as e:
        raise HTTPException(422, str(e.diag)) from None
    h = engine.input_hash(nodes, b.project, b.rev)
    try:
        Gate(DB).require(b.project, b.rev, h)
    except GateError as e:
        raise HTTPException(409, str(e)) from None
    codes = tuple(c for c in b.code if c in "AB") or ("A", "B")
    job = QUEUE.submit("build", lambda j: _run_build(j, nodes, b, codes, version),
                       total=2 + len(codes))
    return {"job": job.id}


def _run_build(job, nodes, b, codes, version) -> dict:
    job.step("design model")
    res = pipeline.run(nodes, b.project, b.rev, b.title, b.approver, OUT,
                       codes=codes, pdfa=b.pdfa)
    job.step("sheets rendered")
    out = {"sheets": res["sheets"], "binders": {},
           "optimisation": res.get("optimisation", {})}
    for code in codes:
        r = res["binders"][code]
        job.step(f"BINDER-{code}")
        out["binders"][code] = {
            "binder": r["binder"].name, "manifest": r["manifest"].name,
            "pages": r["pages"], "sheets": r["sheets"],
        }
    workflow.record_binders(b.project, b.rev, version,
                            {c: Path(res["binders"][c]["binder"]) for c in codes}, "console")
    out["status"] = "draft"
    return out


@app.get("/api/jobs/{jid}")
def api_job(jid: str) -> dict:
    job = QUEUE.get(jid)
    if not job:
        raise HTTPException(404, "no job")
    return job.as_dict()


@app.get("/api/status")
def api_status(project: str, rev: str) -> dict:
    return Gate(DB).status(project, rev)


@app.get("/api/download/{name}")
def api_download(name: str) -> FileResponse:
    p = (OUT / name).resolve()
    if not p.is_file() or OUT.resolve() not in p.parents:
        raise HTTPException(404, "not found")
    return FileResponse(p, filename=name)


@app.get("/api/download/sheet/{name}")
def api_download_sheet(name: str) -> FileResponse:
    p = (OUT / "sheets" / name).resolve()
    if not p.is_file() or (OUT / "sheets").resolve() not in p.parents:
        raise HTTPException(404, "not found")
    return FileResponse(p, filename=name)


# ═══════════════════════════════════════════════════════════════════════════════
# NEW ENDPOINTS — four pending capabilities now wired
# ═══════════════════════════════════════════════════════════════════════════════

# ── 1. Saved-design library ────────────────────────────────────────────────────
class SaveBody(BaseModel):
    project: str; rev: str; mark: str; kind: str; payload: dict

class DiffBody(BaseModel):
    project: str; mark: str; rev_a: str; rev_b: str

@app.post("/api/library/save")
def lib_save(b: SaveBody) -> dict:
    from struds.design.saved_library import Library
    rid = Library(DB).save(b.project, b.rev, b.mark, b.kind, b.payload)
    return {"saved": True, "id": rid}

@app.get("/api/library/{project}")
def lib_list(project: str) -> list:
    from struds.design.saved_library import Library
    recs = Library(DB).list_project(project)
    return [{"project":r.project,"rev":r.rev,"mark":r.mark,
             "kind":r.kind,"saved_at":r.saved_at} for r in recs]

@app.get("/api/library/{project}/{rev}/{mark}")
def lib_fetch(project: str, rev: str, mark: str) -> dict:
    from struds.design.saved_library import Library
    rec = Library(DB).fetch(project, rev, mark)
    if not rec:
        raise HTTPException(404, f"{mark} not in library")
    return {"mark":rec.mark,"kind":rec.kind,
            "payload":rec.payload,"saved_at":rec.saved_at}

@app.post("/api/library/diff")
def lib_diff(b: DiffBody) -> dict:
    from struds.design.saved_library import Library
    changes = Library(DB).diff(b.project, b.mark, b.rev_a, b.rev_b)
    return {"mark":b.mark,"changes":
            {k:{"a":v[0],"b":v[1]} for k,v in changes.items()}}


# ── 2. Strap / combined footing calculator ────────────────────────────────────
class StrapBody(BaseModel):
    from_mark: str; to_mark: str; axis: str
    span_cc_mm: int; P1_kN: float; e_mm: int; WM_kNm: float
    col_perp_mm: int; fck: int = 25; fy: int = 415

class PadBody(BaseModel):
    col_b: int; col_l: int; P1_kN: float
    WMx_kNm: float; WMy_kNm: float; pos: str
    sbc_kPa: float = 300.0
    fck: int = 25; fy: int = 415
    span_to_next_mm: int = 0

@app.post("/api/footing/pad")
def calc_pad(b: PadBody) -> dict:
    from struds.design.strap_footing import auto_arrange
    name, res = auto_arrange(**b.model_dump())
    if hasattr(res, '__dataclass_fields__'):
        import dataclasses
        return {"arrangement": name, **dataclasses.asdict(res)}
    return {"arrangement": name, **res}

@app.post("/api/footing/strap")
def calc_strap(b: StrapBody) -> dict:
    from struds.design.strap_footing import design_strap
    import dataclasses
    res = design_strap(**b.model_dump())
    return dataclasses.asdict(res)


# ── 5. IS 456 Cl 39.6 biaxial column check ────────────────────────────────────
class BiaxialBody(BaseModel):
    Pu_kN: float
    Mux_kNm: float = 0.0
    Muy_kNm: float = 0.0
    b_mm: int
    h_mm: int
    Asc_mm2: float = 0.0
    n_bars: int = 0            # optional: derive Asc from n_bars x dia
    bar_dia: int = 16
    fck: float = 25.0
    fy: float = 415.0
    cover_mm: int = 40


@app.post("/api/column/biaxial")
def check_biaxial_column(b: BiaxialBody) -> dict:
    """Bresler load-contour check per IS 456:2000 Cl 39.6."""
    from struds.design.biaxial_column import check_biaxial_column as _check
    asc = b.Asc_mm2
    if asc <= 0 and b.n_bars > 0:
        import math
        asc = b.n_bars * math.pi * b.bar_dia ** 2 / 4.0
    if asc <= 0:
        raise HTTPException(422, "Asc_mm2 or n_bars/bar_dia must define the steel")
    try:
        return _check(Pu_kN=b.Pu_kN, Mux_kNm=b.Mux_kNm, Muy_kNm=b.Muy_kNm,
                      b_mm=b.b_mm, h_mm=b.h_mm, Asc_mm2=asc,
                      fck=b.fck, fy=b.fy, cover_mm=b.cover_mm,
                      bar_dia=b.bar_dia)
    except ValueError as e:
        raise HTTPException(422, str(e)) from None


# ── 5. Per-floor STAAD column loads ──────────────────────────────────────────
@app.get("/api/perfloor/rajat")
def api_per_floor_rajat() -> dict:
    """Return STRUDS-verified per-floor column loads for RAJAT VILLA."""
    from struds.design.per_floor_loads import floor_loads_for_rajat
    return floor_loads_for_rajat()


@app.post("/api/perfloor/extract")
async def api_per_floor_extract(file: UploadFile) -> dict:
    """Upload a STAAD .std / .ANL and extract support reactions."""
    from struds.design.per_floor_loads import extract_support_reactions
    suffix = Path(file.filename or "upload.std").suffix
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)
    try:
        rows = extract_support_reactions(tmp_path)
        return {"count": len(rows) - (1 if "_source" in rows else 0),
                "source": rows.pop("_source", "unknown"),
                "reactions": rows}
    except Exception as e:
        raise HTTPException(422, str(e))
    finally:
        tmp_path.unlink(missing_ok=True)


@app.post("/api/import/dxf")
async def import_dxf(file: UploadFile) -> dict:
    """Accept a DXF file or coordinate JSON; return column list + DSL instructions."""
    from struds.draw.dxf_import import load, to_dsl
    suffix = Path(file.filename or "upload.dxf").suffix
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)
    try:
        cols = load(tmp_path)
        dsl  = to_dsl(cols)
        return {"columns": cols, "count": len(cols), "dsl": dsl}
    except Exception as e:
        raise HTTPException(422, str(e))
    finally:
        tmp_path.unlink(missing_ok=True)


# ── 4. Workbook → STAAD .std end-to-end ──────────────────────────────────────
@app.post("/api/workbook/to_std")
async def workbook_to_std(file: UploadFile) -> dict:
    """
    Upload an Excel floor workbook (.xlsx); returns .std text + DSL fixture
    + struds check verdict.  This closes the end-to-end path from new workbook
    to analysed STRUDS building model.
    """
    from struds.design.workbook_to_struds import WorkbookPipeline
    suffix = Path(file.filename or "upload.xlsx").suffix
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)
    out_dir = OUT / "workbook_import"
    try:
        pipe   = WorkbookPipeline(tmp_path)
        result = pipe.run(out_dir)
        resp   = {
            "check_ok":    result.check_ok,
            "check_diags": result.check_diags,
            "errors":      result.errors,
        }
        if result.std_path:
            resp["std_text"] = result.std_path.read_text(encoding="utf-8")
            resp["std_file"] = result.std_path.name
        if result.dsl_path:
            resp["dsl_text"] = result.dsl_path.read_text(encoding="utf-8")
            resp["dsl_file"] = result.dsl_path.name
        return resp
    except Exception as e:
        raise HTTPException(422, str(e))
    finally:
        tmp_path.unlink(missing_ok=True)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)

