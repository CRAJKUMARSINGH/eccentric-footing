"""Local console. Binds 127.0.0.1 only."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from struds import parser
from struds.binder import compile as binder_build
from struds.binder.registry import Registry, SheetRecord
from struds.gate import Gate, GateError
from struds.rules import engine
from struds.web.jobs import Queue

app = FastAPI(title="STRUDS console")
DB = Path("struds.db")
OUT = Path("out")
QUEUE = Queue()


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
    code: str
    title: str
    approver: str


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
    nodes = parser.parse(b.text)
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
    nodes = parser.parse(b.text)
    h = engine.input_hash(nodes, b.project, b.rev)
    try:
        Gate(DB).require(b.project, b.rev, h)
    except GateError as e:
        raise HTTPException(409, str(e)) from None
    job = QUEUE.submit("build", lambda j: _run_build(j, b), total=4)
    return {"job": job.id}


def _run_build(job, b) -> dict:
    reg = Registry()
    for t, scope in (("GEN_NOTES", "ALL"), ("COL_SCHEDULE", "ALL"), ("COL_PLAN", "ALL"),
                     ("COL_SECTION", "ALL"), ("COL_DETAIL", "ALL")):
        inc = ("A", "B") if t != "GEN_NOTES" else ("A",)
        reg.add(SheetRecord(t, scope, b.project, inc, "1:100", 0, b.rev,
                            str(OUT / "sheets" / f"{t}-{scope}.pdf")))
    job.step("registry")
    job.step("ordering")
    res = binder_build.build(binder_build.BuildRequest(
        code=b.code, project=b.project, rev=b.rev, title=b.title,
        approver=b.approver, out_dir=OUT), reg)
    job.step("assembling")
    job.step("manifest")
    return {"binder": res["binder"].name, "manifest": res["manifest"].name,
            "pages": res["pages"]}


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