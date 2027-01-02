# -*- coding: utf-8 -*-
"""Record the drawing selection and manifest in the run receipt.

The receipt is the only place a run states what it issued, so the drawing
block carries the selection, every skipped slug with its reason, and a digest
that ``gate_repo`` rule R24 checks against ``07_drawings/drawing_index.json``.
"""
from __future__ import annotations

import hashlib
import json
import os

from .drawing_catalog import resolve_selection
from .schema import PebInput


def canonical(p: PebInput, selection: str) -> dict:
    chosen, skipped, unknown = resolve_selection(p, selection)
    sheets = [{"index": i, "slug": d.slug, "title": d.title, "tier": d.tier}
              for i, d in enumerate(chosen, 1)]
    return {"selection": selection, "sheets": sheets, "skipped": skipped,
            "unknown": unknown, "count": len(sheets),
            "core_count": sum(d.tier == "core" for d in chosen)}


def digest(manifest: dict) -> str:
    payload = json.dumps({k: manifest[k] for k in ("selection", "sheets", "skipped")},
                         sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def record(out_dir: str, p: PebInput, selection: str) -> dict | None:
    """Merge a drawing block into an existing receipt; no-op when there is none."""
    path = os.path.join(out_dir, "receipt.json")
    if not os.path.isfile(path):
        return None
    manifest = canonical(p, selection)
    manifest["manifest_digest"] = digest(manifest)
    manifest["index_file"] = "07_drawings/drawing_index.json"
    with open(path, encoding="utf-8") as f:
        receipt = json.load(f)
    receipt["drawings"] = manifest
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(receipt, f, indent=2, sort_keys=True)
        f.write("\n")
    return manifest
