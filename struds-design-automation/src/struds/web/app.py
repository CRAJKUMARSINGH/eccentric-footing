"""Local console + landing page. Binds 127.0.0.1 only.

Run:  python -m struds.web.app        (or: uvicorn struds.web.app:app)
Open: http://127.0.0.1:8000
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from struds import parser, pipeline
from struds.gate import Gate, GateError
from struds.rules import engine
from struds.web.jobs import Queue

app = FastAPI(title="STRUDS console")
DB = Path("struds.db")
OUT = Path("out")
QUEUE = Queue()
STATIC = Path(__file__).parent / "static"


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
        nodes = parser.parse(b.text)
    except parser.ParseError as e:
        raise HTTPException(422, str(e.diag)) from None
    h = engine.input_hash(nodes, b.project, b.rev)
    try:
        Gate(DB).require(b.project, b.rev, h)
    except GateError as e:
        raise HTTPException(409, str(e)) from None
    codes = tuple(c for c in b.code if c in "AB") or ("A", "B")
    job = QUEUE.submit("build", lambda j: _run_build(j, nodes, b, codes),
                       total=4 + len(codes))
    return {"job": job.id}


def _run_build(job, nodes, b, codes) -> dict:
    job.step("design model")
    res = pipeline.run(nodes, b.project, b.rev, b.title, b.approver, OUT,
                       codes=codes, pdfa=b.pdfa)
    job.step("sheets rendered")
    out = {"sheets": len(res["sheets"]), "binders": {}}
    for code in codes:
        r = res["binders"][code]
        job.step(f"BINDER-{code}")
        out["binders"][code] = {
            "binder": r["binder"].name, "manifest": r["manifest"].name,
            "pages": r["pages"], "sheets": r["sheets"],
        }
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


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
