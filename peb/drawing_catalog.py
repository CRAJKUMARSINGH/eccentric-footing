# -*- coding: utf-8 -*-
"""Drawing catalogue: every sheet the engine can emit, with tier and gates.

Core sheets always ship.  Optional sheets ship only when requested *and*
applicable — an inapplicable request is skipped with a reason recorded in
``drawing_index.json`` instead of failing the run.

Selection grammar (``--drawings``, API ``selection``):
    core                  core set only (default)
    all                   every applicable sheet
    knee_connection,ridge named slugs
    group:crane           every sheet in a group
    -bolt_schedule        remove one, also after ``all``

Every entry references a sheet body that exists in ``peb/drawings.py``; slugs
that are proposed but not yet drawn are listed in :data:`PENDING` so the
catalogue never claims a sheet it cannot render.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from . import drawings as d
from .schema import PebInput


def _crane(p: PebInput) -> bool:
    return p.crane.capacity_kn >= 20


@dataclass(frozen=True, slots=True)
class Drawing:
    slug: str
    title: str
    fn: Callable[..., str]
    group: str
    tier: str                                   # "core" | "optional"
    applies: Callable[[PebInput], bool] = lambda p: True
    why: str = ""                               # why it may be skipped
    needs_records: bool = False                 # fn(records) instead of fn(p)


CATALOG: tuple[Drawing, ...] = (
    # ── core: the set a fabricator cannot set out without ───────────────────
    Drawing("general_arrangement", "General arrangement", d.general_arrangement, "layout", "core"),
    Drawing("portal_elevation", "Portal frame elevation", d.portal_elevation, "layout", "core"),
    Drawing("foundation_layout", "Column & footing setting-out", d.foundation_layout, "foundation", "core"),
    Drawing("footing_detail", "Footing detail", d.footing_detail, "foundation", "core"),
    Drawing("base_plate", "Base plate & anchors", d.base_plate, "connections", "core"),
    Drawing("purlin_layout", "Purlin layout", d.purlin_layout, "members", "core"),
    Drawing("material_schedule", "Material schedule", d.material_schedule, "schedules", "core"),
    Drawing("sheet_register", "Drawing register", d.sheet_register, "schedules", "core",
            needs_records=True),

    # ── optional: real content, emitted on request ──────────────────────────
    Drawing("column_detail", "Column detail", d.column_detail, "members", "optional"),
    Drawing("rafter_detail", "Rafter detail", d.rafter_detail, "members", "optional"),
    Drawing("knee_connection", "Knee connection", d.knee_connection, "connections", "optional"),
    Drawing("ridge_connection", "Ridge connection", d.ridge_connection, "connections", "optional"),
    Drawing("girt_layout", "Girt layout", d.girt_layout, "members", "optional"),
    Drawing("roof_bracing", "Roof bracing plan", d.roof_bracing, "stability", "optional"),
    Drawing("wall_bracing", "Wall bracing elevation", d.wall_bracing, "stability", "optional"),
    Drawing("crane_runway", "Crane runway", d.crane_runway, "crane", "optional",
            _crane, "EOT crane below 20 kN — runway is nominal"),
    Drawing("foundation_pedestal", "Foundation & pedestal schematic",
            d.foundation_pedestal, "foundation", "optional"),
    Drawing("bolt_schedule", "Bolt, weld & anchor schedule", d.bolt_schedule, "schedules", "optional"),
)

#: Proposed sheets whose bodies are not yet implemented.  They are deliberately
#: absent from CATALOG: an entry there must render.  Each lands with its sheet
#: body, its gate and its tests (source: CODE-JUNCTION/Vendra.txt).
PENDING: tuple[tuple[str, str], ...] = (
    ("column_splice", "two-piece column splice detail (gated: span >= 30 m)"),
    ("bracing_connection", "bracing gusset connection detail"),
    ("purlin_sag_rod", "purlin sag rod detail"),
    ("crane_girder_splice", "runway girder splice detail (gated: crane >= 20 kN)"),
    ("footing_schedule", "footing schedule table"),
    ("pedestal_reinforcement", "pedestal reinforcement detail"),
    ("anchor_template", "anchor bolt template"),
    ("strap_beam", "strap beam detail (gated: boundary position)"),
    ("roof_slope_drainage", "roof slope & drainage plan (gated: span >= 30 m)"),
    ("expansion_joint", "expansion joint detail (gated: length >= 90 m)"),
    ("wall_opening_framing", "wall opening framing detail"),
    ("hold_register_sheet", "open-holds sheet"),
    ("isometric", "isometric view"),
)

BY_SLUG = {d_.slug: d_ for d_ in CATALOG}
GROUPS = tuple(sorted({d_.group for d_ in CATALOG}))
CORE = tuple(d_.slug for d_ in CATALOG if d_.tier == "core")


def resolve_selection(p: PebInput, spec: str = "core") -> tuple[list[Drawing], list[dict], list[str]]:
    """Resolve a selection spec into (selected, skipped, unknown_slugs)."""
    tokens = [t.strip() for t in str(spec or "core").split(",") if t.strip()]
    chosen = set(CORE)
    if "all" in tokens:
        chosen = set(BY_SLUG)
    for tok in tokens:
        if tok in ("all", "core", "none"):
            continue
        if tok.startswith("group:"):
            chosen |= {s for s, d_ in BY_SLUG.items() if d_.group == tok.split(":", 1)[1]}
        elif tok.startswith("+"):
            chosen.add(tok[1:])
        elif tok.startswith("-"):
            chosen.discard(tok[1:])
        else:
            chosen.add(tok)

    unknown = sorted(s for s in chosen if s not in BY_SLUG)
    selected, skipped = [], []
    for d_ in CATALOG:
        if d_.slug not in chosen:
            continue
        if d_.applies(p):
            selected.append(d_)
        else:
            skipped.append({"slug": d_.slug, "title": d_.title,
                            "reason": d_.why or "not applicable to this input"})
    return selected, skipped, unknown


def catalog_json() -> dict:
    return {"groups": list(GROUPS), "core": list(CORE),
            "drawings": [{"slug": d_.slug, "title": d_.title, "group": d_.group,
                          "tier": d_.tier, "why": d_.why} for d_ in CATALOG],
            "pending": [{"slug": s, "note": n} for s, n in PENDING]}


def print_catalog() -> None:
    print("core (always produced):")
    for d_ in CATALOG:
        if d_.tier == "core":
            print(f"  {d_.slug:26s} {d_.title}")
    for group in GROUPS:
        rows = [d_ for d_ in CATALOG if d_.group == group and d_.tier == "optional"]
        if not rows:
            continue
        print(f"\n{group} (optional — --drawings {group} or group:{group}):")
        for d_ in rows:
            gate = f"  [gated: {d_.why}]" if d_.why else ""
            print(f"  {d_.slug:26s} {d_.title}{gate}")
    print("\npending (proposed, body not yet drawn — not selectable):")
    for slug, note in PENDING:
        print(f"  {slug:26s} {note}")
