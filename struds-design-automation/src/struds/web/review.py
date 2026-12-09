"""Review endpoints. Clearance needs the engineer's token, not just an id."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from struds.review.model import Engineer, Request, ReviewError, State
from struds.review.store import Store

router = APIRouter(prefix="/api/review")
STORE = Store(Path("struds.db"))


class EngineerBody(BaseModel):
    id: str
    name: str
    licence: str
    token: str
    discipline: str = "S"


class OpenBody(BaseModel):
    project: str
    rev: str
    discipline: str = "S"
    input_hash: str


class ActionBody(BaseModel):
    project: str
    rev: str
    discipline: str = "S"
    to: str
    engineer: str
    token: str = ""
    note: str = ""


@router.post("/engineers")
def add_engineer(b: EngineerBody) -> dict:
    e = Engineer(b.id, b.name, b.licence, b.discipline, Engineer.hash_token(b.token))
    STORE.add_engineer(e)
    return {"id": e.id}


@router.post("/open")
def open_review(b: OpenBody) -> dict:
    STORE.open(Request(b.project, b.rev, b.discipline, b.input_hash))
    return {"state": State.HOLD.value}


@router.post("/act")
def act(b: ActionBody) -> dict:
    eng = STORE.engineer(b.engineer)
    if not eng:
        raise HTTPException(404, "unknown engineer")
    try:
        req = STORE.act(b.project, b.rev, b.discipline, State(b.to), eng, b.token, b.note)
    except ReviewError as e:
        raise HTTPException(409, str(e)) from None
    return {"state": req.state.value, "closed": req.closed}


@router.get("/list")
def listing(project: str, rev: str) -> dict:
    rows = STORE.blocking(project, rev, "")
    return {"blocking": rows, "audit": [
        {"ts": a[0], "discipline": a[1], "from": a[2], "to": a[3], "actor": a[4], "note": a[5]}
        for a in STORE.audit(project, rev)
    ]}