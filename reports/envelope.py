"""Unified Design Envelope for PEB + Eccentric Footing projects."""
from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TEMPLATE = Path(__file__).resolve().parents[1] / "docs" / "templates" / "DESIGN_ENVELOPE.md"


def _yn(flag: bool) -> str:
    return "Yes" if flag else "No"


def _enrich_holds(hold_register: dict) -> list[dict]:
    """Normalise open_holds to dicts with id/severity/message."""
    holds_detail = hold_register.get("holds", {}) or {}
    out = []
    for h in hold_register.get("open_holds") or []:
        if isinstance(h, dict):
            out.append(h)
        else:
            info = holds_detail.get(h, {}) if isinstance(holds_detail, dict) else {}
            out.append({
                "id": str(h),
                "severity": info.get("status", ""),
                "message": info.get("detail", ""),
            })
    return out


def _hold_id(h: Any) -> str:
    if isinstance(h, dict):
        return str(h.get("id") or h.get("hold_id") or h.get("name") or "?")
    return str(getattr(h, "id", getattr(h, "name", h)))


def _hold_msg(h: Any) -> str:
    if isinstance(h, dict):
        return str(h.get("message") or h.get("detail") or h.get("status") or "")
    return str(getattr(h, "message", getattr(h, "detail", "")))


def _hold_sev(h: Any) -> str:
    if isinstance(h, dict):
        return str(h.get("severity") or h.get("status") or "")
    return str(getattr(h, "severity", getattr(h, "status", "")))


def build_envelope(
    peb_input: Any,
    hold_register: dict,
    footings: Sequence[Any],
    *,
    project_name: str = "Untitled",
    reactions: Sequence[dict] | None = None,
    summary: dict | None = None,
    optimize_best: dict | None = None,
) -> str:
    """Return markdown Design Envelope.

    Parameters
    ----------
    peb_input : PebInput or dict-like
    hold_register : dict from peb.checks.evaluate_holds
    footings : sequence of DesignResult (struds.api) or dicts with L,B,D,pressure,...
    reactions : optional list of {node, N, Mx, My}
    summary : optional peb.generator.build_summary result
    optimize_best : optional optimize()['best']
    """
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    # --- PEB fields -------------------------------------------------------
    if hasattr(peb_input, "name"):
        name = peb_input.name
        location = getattr(peb_input, "location", "") or "–"
        span = getattr(peb_input, "span", 0)
        n_bays = getattr(peb_input, "n_bays", 0)
        bay = getattr(peb_input, "bay_spacing", 0)
        eave = getattr(peb_input, "eave_height", 0)
        slope = getattr(peb_input, "roof_slope_deg", 0)
        column = getattr(peb_input, "column", "–")
        rafter = getattr(peb_input, "rafter", "–")
        code = getattr(peb_input, "design_code", "IS")
        fn = getattr(peb_input, "foundation", None)
    else:
        name = peb_input.get("name", "PEB")
        location = peb_input.get("location", "–")
        span = peb_input.get("span", 0)
        n_bays = peb_input.get("n_bays", 0)
        bay = peb_input.get("bay_spacing", 0)
        eave = peb_input.get("eave_height", 0)
        slope = peb_input.get("roof_slope_deg", 0)
        column = peb_input.get("column", "–")
        rafter = peb_input.get("rafter", "–")
        code = peb_input.get("design_code", "IS")
        fn = peb_input.get("foundation") or {}

    sbc = "–"
    sbc_basis = "–"
    founding = "–"
    geotech = "–"
    if fn is not None:
        if hasattr(fn, "sbc_kpa"):
            sbc = fn.sbc_kpa if fn.sbc_kpa is not None else "–"
            sbc_basis = getattr(fn, "sbc_basis", "net")
            founding = fn.founding_depth_m if fn.founding_depth_m is not None else "–"
            geotech = getattr(fn, "source_ref", "") or "–"
        elif isinstance(fn, dict):
            sbc = fn.get("sbc_kpa") or "–"
            sbc_basis = fn.get("sbc_basis", "net")
            founding = fn.get("founding_depth_m") or "–"
            geotech = fn.get("source_ref") or "–"

    summary = summary or {}
    n_frames = summary.get("n_frames", n_bays + 1 if n_bays else "–")
    base_shear = "–"
    if "seismic" in summary and isinstance(summary["seismic"], dict):
        base_shear = summary["seismic"].get("base_shear_kn", "–")

    steel_kg = "–"
    max_util = "–"
    if optimize_best:
        steel_kg = optimize_best.get("steel_kg", "–")
        max_util = optimize_best.get("utilization", "–")
        column = optimize_best.get("column", column)
        rafter = optimize_best.get("rafter", rafter)

    # reactions table
    reactions = reactions or []
    if reactions:
        reaction_rows = "\n".join(
            f"| {r.get('node', i+1)} | {r.get('N', 0):.1f} | "
            f"{r.get('Mx', 0):.1f} | {r.get('My', 0):.1f} |"
            for i, r in enumerate(reactions)
        )
    else:
        reaction_rows = "| – | – | – | – |"

    # --- Footings ---------------------------------------------------------
    pad_rows: list[str] = []
    straps_needed = False
    all_ok = True
    max_pad = "–"
    max_size = 0.0

    for i, f in enumerate(footings):
        if hasattr(f, "L"):
            L, B, D = f.L, f.B, f.D
            qmax = getattr(f.pressure, "q_max_kpa", 0.0)
            contact = getattr(f.pressure.status, "name", str(f.pressure.status))
            single = bool(f.single_pad_ok)
            strap = bool(f.strap_recommended)
            node = f"P{i+1}"
        else:
            # dict fallback
            L = float(f.get("L") or f.get("length_mm") or 0)
            B = float(f.get("B") or f.get("width_mm") or 0)
            D = float(f.get("D") or f.get("depth_mm") or 0)
            pr = f.get("pressure") or f.get("checks") or {}
            qmax = float(pr.get("q_max_kpa") or pr.get("qmax_kpa") or pr.get("qmax") or 0)
            contact = str(pr.get("status") or f.get("mode") or "–")
            single = bool(f.get("single_pad_ok", True))
            strap = bool(f.get("strap_recommended", False))
            node = str(f.get("name") or f.get("node") or f"P{i+1}")

        if strap:
            straps_needed = True
        if not single and not strap:
            all_ok = False

        pad_rows.append(
            f"| {node} | {L:.0f} | {B:.0f} | {D:.0f} | {contact} | "
            f"{qmax:.1f} | {_yn(single)} | {_yn(strap)} |"
        )
        size = L * B
        if size > max_size:
            max_size = size
            max_pad = f"{L:.0f}×{B:.0f}×{D:.0f}"

    pad_table = "\n".join(pad_rows) if pad_rows else "| – | – | – | – | – | – | – | – |"

    # --- Holds ------------------------------------------------------------
    enriched_holds = _enrich_holds(hold_register)
    hold_rows = "\n".join(
        f"| {_hold_id(h)} | {_hold_sev(h)} | {_hold_msg(h)} |"
        for h in enriched_holds
    ) or "| – | – | None |"

    issue = hold_register.get("issue_status", "SCREENING-ONLY")
    n_open = len(enriched_holds)
    overall = "IFC-READY" if issue == "FOR-CONSTRUCTION" and all_ok else "HOLDS OPEN"
    release = "RELEASED" if overall == "IFC-READY" else "NOT FOR CONSTRUCTION"

    text = TEMPLATE.read_text(encoding="utf-8")
    replacements = {
        "project_name": project_name,
        "timestamp": now,
        "overall_status": overall,
        "peb_issue_status": issue,
        "footings_ok": _yn(all_ok and len(footings) > 0),
        "n_open_holds": str(n_open),
        "straps_required": _yn(straps_needed),
        "max_pad": max_pad,
        "max_util": str(max_util),
        "peb_name": name,
        "location": location,
        "span": f"{span:g}",
        "n_bays": str(n_bays),
        "bay_spacing": f"{bay:g}",
        "eave_height": f"{eave:g}",
        "roof_slope": f"{slope:g}",
        "column": column,
        "rafter": rafter,
        "design_code": code,
        "n_frames": str(n_frames),
        "base_shear": str(base_shear),
        "steel_kg": str(steel_kg),
        "reaction_rows": reaction_rows,
        "sbc": str(sbc),
        "sbc_basis": str(sbc_basis),
        "founding_depth": str(founding),
        "geotech_ref": str(geotech),
        "pad_rows": pad_table,
        "hold_rows": hold_rows,
        "release_status": release,
    }
    for key, val in replacements.items():
        text = text.replace("{{ " + key + " }}", str(val))
    return text


def write_envelope(
    peb_input: Any,
    hold_register: dict,
    footings: Sequence[Any],
    path: str | Path,
    **kwargs,
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        build_envelope(peb_input, hold_register, footings, **kwargs),
        encoding="utf-8",
    )
    return path
