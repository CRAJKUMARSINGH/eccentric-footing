"""SHA-256 manifest. Written next to the binder, verified on demand."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write(binder: Path, sheets: list[tuple[str, Path]], provenance: dict) -> Path:
    doc = {
        "binder": binder.name,
        "binder_sha256": sha256(binder),
        "sheets": [{"number": n, "sha256": sha256(p)} for n, p in sheets],
        "provenance": provenance,
    }
    out = binder.with_suffix(".manifest.json")
    out.write_text(json.dumps(doc, indent=2))
    return out


def verify(binder: Path) -> tuple[bool, list[str]]:
    man = binder.with_suffix(".manifest.json")
    if not man.exists():
        return False, ["manifest missing"]
    doc = json.loads(man.read_text())
    bad = [] if sha256(binder) == doc["binder_sha256"] else ["binder hash mismatch"]
    for s in doc["sheets"]:
        p = binder.parent / s["number"]
        if p.exists() and sha256(p) != s["sha256"]:
            bad.append(f"{s['number']} tampered")
    return not bad, bad