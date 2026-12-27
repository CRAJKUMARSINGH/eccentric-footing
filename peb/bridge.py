"""Bridge to the repo's STRUDS -> STAAD flow (see STRUDS-INPUT-BRIDGE.md).

Reuses ``struds.staad_generators.StaadFile`` (the container the HTTP API returns for
``POST /staad/generate/<kind>``) so a PEB model can be served the same way. The import is
optional: ``peb`` still runs standalone when ``src/`` is not on ``sys.path``.
The concrete-only ``emit_staad`` is NOT reused: it writes a CONCRETE material block, wrong for steel.
"""
from __future__ import annotations

import dataclasses

from .generator import build_std, build_summary
from .schema import PebInput

try:
    from struds.staad_generators import StaadFile
except ImportError:  # standalone use
    StaadFile = None


def check_std(text: str) -> list:
    """Cheap bridge-contract checks on generated text (SI units, analysis, terminator)."""
    errs = []
    if "UNIT METER KN" not in text:
        errs.append("missing UNIT METER KN")
    if "PERFORM ANALYSIS" not in text:
        errs.append("missing PERFORM ANALYSIS")
    if not text.rstrip().endswith("FINISH"):
        errs.append("must end with FINISH")
    return errs


def as_staad_file(p: PebInput):
    """Repo-native StaadFile for ``p``; returns None when struds is not importable."""
    if StaadFile is None:
        return None
    text = build_std(p)
    s = build_summary(p)
    rows = [("Span (m)", f"{p.span:g}"), ("Eave height (m)", f"{p.eave_height:g}"),
            ("Frames", str(s["n_frames"])), ("Code", p.design_code),
            ("Base shear (kN)", str(s["seismic"]["base_shear_kn"]))]
    return StaadFile(title=f"PEB {p.name}", filename=f"{p.name}.std", text=text, summary=rows)


def reactions_to_footings(best, spec):
    """Best optimised frame -> ``struds.api`` footing ``DesignRequest`` list.

    ``best`` is one ``peb.optimize.optimize(spec)["best"]`` row (its ``_p``
    carries the chosen column/rafter/bay); ``spec`` is the base ``PebInput``
    used when no frame was optimised.

    Base condition: a PEB portal column is **pinned at the base**, so the
    footing takes the axial compression and base shear only.  The portal
    estimate reports the *eave* moment under ``col_moment_kNm`` — a two-hinged
    base carries no base moment — so that internal moment is not passed to the
    pad.  With real STAAD support reactions the same function is used, but
    ``estimate_support_loads`` is the screening source when ``04_staad_results``
    is absent (see ``peb/foundation.py``).
    """
    from .foundation import estimate_support_loads, to_design_requests
    frame = best.get("_p", spec) if isinstance(best, dict) else spec
    reqs = to_design_requests(frame, estimate_support_loads(frame))
    return [dataclasses.replace(r, loads=dataclasses.replace(r.loads, Mx=0.0, My=0.0))
            for r in reqs]
