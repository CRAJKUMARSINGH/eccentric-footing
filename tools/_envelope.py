"""Emit a design envelope for a PEB sample from the pads the runner designed.

SCREENING ONLY. The envelope carries the PEB sample name, one row per designed
pad and nothing else; it is a summary a human reads, not a signed calculation.
``tools/design_envelope_run.py`` is the only caller.
"""
from __future__ import annotations

import json
from pathlib import Path


def emit(*, sample: str, footings: list[dict], out_dir) -> dict:
    """Write ``envelope.json`` under ``out_dir``; return the envelope dict."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    envelope = {
        "sample": sample,
        "n_footings": len(footings),
        "footings": footings,
        "screening_only": True,
        "note": "SCREENING ONLY — confirm every pad in STAAD before construction.",
    }
    (out / "envelope.json").write_text(
        json.dumps(envelope, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return envelope
