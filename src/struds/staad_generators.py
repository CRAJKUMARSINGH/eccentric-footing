#!/usr/bin/env python3
"""Parametric STAAD.Pro (.STD) command-file generators.

Python port of the STRUDWIN ``utils/staad`` builders (``builder.ts`` /
``generators.ts`` / ``slab.ts``) and the node-table parser (``import/table.ts``).
Emits ready-to-run STAAD.Pro command files in SI units (``UNIT METER KN``) for a
shear wall, lift core, staircase, sunshade (chhajja) and a slab built from a
coordinate table. IS 456 concrete material, IS 875 load cases and combinations.

Everything here is pure text generation — no COM/OpenSTAAD needed. The live
bridge stays in :mod:`struds.staad_openstaad`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from math import floor, sqrt

# ── mesh / emit helpers (port of builder.ts) ─────────────────────────────────


class MeshBuilder:
    """Collects joints, plate quads and members with deduplicated 1-based ids."""

    def __init__(self) -> None:
        self._coords: dict[str, int] = {}
        self._xyz: list[tuple[float, float, float]] = []
        self._quads: list[tuple[int, int, int, int]] = []
        self._members: list[tuple[int, int, int]] = []

    def node(self, x: float, y: float, z: float) -> int:
        """Add (or reuse) a node at (x, y, z) metres; returns its 1-based id."""
        key = f"{x:.4f}|{y:.4f}|{z:.4f}"
        existing = self._coords.get(key)
        if existing is not None:
            return existing
        node_id = len(self._xyz) + 1
        self._coords[key] = node_id
        self._xyz.append((x, y, z))
        return node_id

    def quad(self, a: int, b: int, c: int, d: int) -> None:
        self._quads.append((a, b, c, d))

    def member(self, j1: int, j2: int) -> int:
        """Add a beam/truss member between two joints; returns its 1-based id."""
        self._members.append((len(self._members) + 1, j1, j2))
        return len(self._members)

    def strip(self, origin, u, v, nu: int, nv: int) -> None:
        """Rectangular plate strip in the plane spanned by edge vectors u, v."""
        nu, nv = max(int(nu), 1), max(int(nv), 1)

        def p(i: int, j: int, di: int, dj: int) -> int:
            return self.node(
                origin[0] + (u[0] * (i + di)) / nu + (v[0] * (j + dj)) / nv,
                origin[1] + (u[1] * (i + di)) / nu + (v[1] * (j + dj)) / nv,
                origin[2] + (u[2] * (i + di)) / nu + (v[2] * (j + dj)) / nv,
            )

        for i in range(nu):
            for j in range(nv):
                self.quad(p(i, j, 0, 0), p(i, j, 1, 0), p(i, j, 1, 1), p(i, j, 0, 1))

    @property
    def joint_count(self) -> int:
        return len(self._xyz)

    @property
    def element_count(self) -> int:
        return len(self._quads)

    @property
    def member_total(self) -> int:
        return len(self._members)

    def joints_where(self, pred) -> list[int]:
        return [i + 1 for i, p in enumerate(self._xyz) if pred(p)]

    def joints_block(self) -> str:
        return "\n".join(
            f"{i + 1} {p[0]:.4f} {p[1]:.4f} {p[2]:.4f};" for i, p in enumerate(self._xyz)
        )

    def elements_block(self) -> str:
        return "\n".join(f"{i + 1} {q[0]} {q[1]} {q[2]} {q[3]};" for i, q in enumerate(self._quads))

    def members_block(self) -> str:
        return "\n".join(f"{m[0]} {m[1]} {m[2]};" for m in self._members)


@dataclass
class LoadCase:
    no: int
    type: str  # 'Dead' | 'Live' | 'Wind' | 'Seismic'
    title: str
    body: list[str]  # raw STAAD load lines


@dataclass
class StaadFile:
    title: str
    filename: str
    text: str
    summary: list[tuple[str, str]] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "title": self.title,
            "filename": self.filename,
            "text": self.text,
            "summary": self.summary,
        }


def concrete_e(fck: float) -> float:
    """Concrete E per IS 456 (5000√fck MPa) in kN/m² for UNIT METER KN."""
    return 5000.0 * sqrt(fck) * 1000.0


def edge_shares(count: int, total: float) -> list[float]:
    """Tributary share for end/interior joints of an edge carrying total load."""
    if count <= 0:
        return []
    if count == 1:
        return [total]
    each = total / (count - 1)
    return [each / 2.0, *([each] * (count - 2)), each / 2.0]


def member_udl_lines(member_ids: list[int], w_kNm: float) -> list[str]:
    """Uniform member UDL in the global -Y direction (kN/m)."""
    if not member_ids:
        return []
    return ["MEMBER LOAD", f"{range_of(member_ids)} UNI GY {-w_kNm:.3f}"]


def joint_load_lines(ids: list[int], shares: list[float], direction: str, sign: int) -> list[str]:
    if not ids:
        return []
    return [
        "JOINT LOAD",
        *[f"{jid} {direction} {sign * shares[i]:.3f}" for i, jid in enumerate(ids)],
    ]


def selfweight_line() -> str:
    return "SELFWEIGHT -1"


def element_pressure_lines(elem_range: str, q: float) -> list[str]:
    return ["ELEMENT LOAD", f"{elem_range} PR {-q:.3f}"]


def range_of(ids: list[int]) -> str:
    """Compact ``a TO b`` range string for consecutive ids, split around gaps."""
    if not ids:
        return ""
    ordered = sorted(ids)
    parts: list[str] = []
    start = prev = ordered[0]
    for i in range(1, len(ordered) + 1):
        cur = ordered[i] if i < len(ordered) else None
        if cur != prev + 1:
            parts.append(f"{start}" if start == prev else f"{start} TO {prev}")
            start = cur  # may be None at the tail; loop ends immediately
        prev = cur
    return " ".join(p for p in parts if p)


def emit_staad(
    *,
    structure: str = "STAAD SPACE",
    job_name: str,
    fck: float,
    joints: str,
    elements: str = "",
    element_thickness: str | None = None,
    member_property: str | None = None,
    members: str | None = None,
    supports: str,
    cases: list[LoadCase],
    include_combos: bool,
) -> str:
    stamp = date.today().strftime("%d %b %Y").upper()
    lines = [
        structure,
        "START JOB INFORMATION",
        f"ENGINEER DATE {stamp}",
        f"JOB NAME STRUDS {job_name}",
        "END JOB INFORMATION",
        "UNIT METER KN",
        "STRUCTURE GEOMETRY",
        "JOINT COORDINATES",
        joints,
    ]
    if elements:
        lines += ["ELEMENT INCIDENCES", elements]
    if members:
        lines += ["MEMBER INCIDENCES", members]
    lines += [
        "END STRUCTURE GEOMETRY",
        "DEFINE MATERIAL START",
        "ISOTROPIC CONCRETE",
        f"E {concrete_e(fck):.6e}",
        "POISSON 0.17",
        "DENSITY 25",
        "ALPHA 1e-005",
        "DAMP 0.05",
        "TYPE CONCRETE",
        f"STRENGTH FCU {fck * 1000:g}",
        "END DEFINE MATERIAL",
        "CONSTANTS",
        "MATERIAL CONCRETE ALL",
    ]
    if member_property:
        lines += ["MEMBER PROPERTY CONCRETE", member_property]
    if element_thickness:
        lines += ["ELEMENT PROPERTY CONCRETE", element_thickness]
    lines += ["SUPPORTS", supports]
    for case in cases:
        lines.append(f"LOAD {case.no} LOADTYPE {case.type.upper()} TITLE {case.title}")
        lines.extend(case.body)
    if include_combos:
        kinds = {c.type for c in cases}
        comb_no = 100
        if {"Dead", "Live"} <= kinds:
            comb_no += 1
            lines += [f"LOAD COMB {comb_no} 1.5(DL+LL)", "1 1.5 2 1.5"]
        if {"Dead", "Live", "Wind"} <= kinds:
            comb_no += 1
            lines += [f"LOAD COMB {comb_no} 1.2(DL+LL+WL)", "1 1.2 2 1.2 3 1.2"]
        if {"Dead", "Wind"} <= kinds:
            comb_no += 1
            lines += [f"LOAD COMB {comb_no} 1.5(DL+WL)", "1 1.5 3 1.5"]
    lines += ["PERFORM ANALYSIS", "FINISH"]
    return "\n".join(lines)


# ── generators (port of generators.ts) ───────────────────────────────────────


def generate_shear_wall(
    wall_length: float,
    wall_height: float,
    thickness: float,
    mesh_x: int = 4,
    mesh_z: int = 4,
    fck: float = 25.0,
    top_dead: float = 0.0,
    top_live: float = 0.0,
    lateral: float = 0.0,
) -> StaadFile:
    """In-plane plate model of a rectangular shear wall (IS 456 Cl 32 context)."""
    mesh = MeshBuilder()
    mesh.strip((0, 0, 0), (wall_length, 0, 0), (0, wall_height, 0), max(mesh_x, 2), max(mesh_z, 2))
    top = sorted(mesh.joints_where(lambda p: abs(p[1] - wall_height) < 1e-6))
    base = sorted(mesh.joints_where(lambda p: abs(p[1]) < 1e-6))

    dl = LoadCase(
        1,
        "Dead",
        "DL - floor loads above",
        [
            selfweight_line(),
            *joint_load_lines(top, edge_shares(len(top), top_dead * wall_length), "FY", -1),
        ],
    )
    ll = LoadCase(
        2,
        "Live",
        "LL - floor loads above",
        joint_load_lines(top, edge_shares(len(top), top_live * wall_length), "FY", -1),
    )
    cases = [dl, ll]
    if lateral > 0:
        cases.append(
            LoadCase(
                3,
                "Wind",
                "WL - lateral in-plane",
                joint_load_lines(top, [lateral / max(len(top), 1)] * len(top), "FX", 1),
            )
        )

    text = emit_staad(
        job_name="SHEAR WALL",
        fck=fck,
        joints=mesh.joints_block(),
        elements=mesh.elements_block(),
        element_thickness=f"1 TO {mesh.element_count} TH {thickness / 1000:.3f}",
        supports=f"{range_of(base)} FIXED",
        cases=cases,
        include_combos=True,
    )
    return StaadFile(
        "Shear wall — in-plane plate model",
        "struds-shear-wall.std",
        text,
        [
            ("Wall", f"{wall_length} × {wall_height} m, {thickness} mm thick"),
            ("Mesh", f"{mesh_x} × {mesh_z} = {mesh.element_count} plates"),
            ("Loads", f"DL {top_dead} kN/m, LL {top_live} kN/m, lateral {lateral} kN"),
        ],
    )


def generate_lift_core(
    core_length: float,
    core_width: float,
    wall_thickness: float,
    storey_height: float,
    mesh_x: int = 4,
    mesh_z: int = 4,
    fck: float = 25.0,
    floor_dead: float = 0.0,
    floor_live: float = 0.0,
    lateral: float = 0.0,
) -> StaadFile:
    """U-shaped lift core (three walls, one storey) as plate walls."""
    mesh = MeshBuilder()
    t = wall_thickness / 1000.0
    mesh.strip(
        (0, 0, 0), (core_length, 0, 0), (0, storey_height, 0), max(mesh_x, 2), max(mesh_z, 2)
    )  # Wall A along X, z=0
    mesh.strip(
        (0, 0, core_width),
        (core_length, 0, 0),
        (0, storey_height, 0),
        max(mesh_x, 2),
        max(mesh_z, 2),
    )  # Wall B along X, z=W
    mesh.strip(
        (core_length, 0, 0),
        (0, 0, core_width),
        (0, storey_height, 0),
        max(mesh_z, 2),
        max(mesh_z, 2),
    )  # Wall C along Z, x=L
    top = sorted(mesh.joints_where(lambda p: abs(p[1] - storey_height) < 1e-6))
    base = sorted(mesh.joints_where(lambda p: abs(p[1]) < 1e-6))

    dl = LoadCase(
        1,
        "Dead",
        "DL - floor load",
        [selfweight_line(), *joint_load_lines(top, edge_shares(len(top), floor_dead), "FY", -1)],
    )
    ll = LoadCase(
        2,
        "Live",
        "LL - floor load",
        joint_load_lines(top, edge_shares(len(top), floor_live), "FY", -1),
    )
    cases = [dl, ll]
    if lateral > 0:
        cases.append(
            LoadCase(
                3,
                "Wind",
                "WL - lateral along X",
                joint_load_lines(top, [lateral / max(len(top), 1)] * len(top), "FX", 1),
            )
        )

    text = emit_staad(
        job_name="LIFT CORE",
        fck=fck,
        joints=mesh.joints_block(),
        elements=mesh.elements_block(),
        element_thickness=f"1 TO {mesh.element_count} TH {t:.3f}",
        supports=f"{range_of(base)} FIXED",
        cases=cases,
        include_combos=True,
    )
    return StaadFile(
        "Lift core — U-shaped wall assembly (one storey)",
        "struds-lift-core.std",
        text,
        [
            (
                "Core",
                f"{core_length} × {core_width} m, walls {wall_thickness} mm, "
                f"storey {storey_height} m",
            ),
            ("Mesh", f"{mesh.element_count} plates, {mesh.joint_count} joints"),
            ("Loads", f"floor DL {floor_dead} kN, LL {floor_live} kN, lateral {lateral} kN"),
            (
                "Idealisation",
                "Wall mid-planes meet at the corner line; door openings not "
                "modelled — add locally in STAAD if required",
            ),
        ],
    )


def generate_staircase(
    waist: float,
    width: float,
    bottom_landing: float,
    top_landing: float,
    rise: float,
    tread: float,
    steps: int,
    fck: float = 25.0,
    finish_load: float = 0.0,
    live_load: float = 0.0,
) -> StaadFile:
    """Waist slab + landings plate model of a straight flight."""
    mesh = MeshBuilder()
    run = (steps * tread) / 1000.0
    rise_total = (steps * rise) / 1000.0
    mesh.strip((0, 0, 0), (bottom_landing, 0, 0), (0, width, 0), 2, 2)  # bottom landing
    mesh.strip(
        (bottom_landing, 0, 0), (run, 0, rise_total), (0, width, 0), max(steps, 4), 2
    )  # inclined flight
    mesh.strip(
        (bottom_landing + run, 0, rise_total), (top_landing, 0, 0), (0, width, 0), 2, 2
    )  # top landing
    sup_start = sorted(mesh.joints_where(lambda p: abs(p[0]) < 1e-6))
    sup_end = sorted(
        mesh.joints_where(lambda p: abs(p[0] - (bottom_landing + run + top_landing)) < 1e-6)
    )

    dl = LoadCase(
        1,
        "Dead",
        "DL - selfweight + finishes/steps",
        [selfweight_line(), *element_pressure_lines(f"1 TO {mesh.element_count}", finish_load)],
    )
    ll = LoadCase(
        2,
        "Live",
        "LL - stairs (IS 875)",
        element_pressure_lines(f"1 TO {mesh.element_count}", live_load),
    )

    text = emit_staad(
        job_name="STAIRCASE FLIGHT",
        fck=fck,
        joints=mesh.joints_block(),
        elements=mesh.elements_block(),
        element_thickness=f"1 TO {mesh.element_count} TH {waist / 1000:.3f}",
        supports=f"{range_of(sup_start)} FIXED\n{range_of(sup_end)} FIXED",
        cases=[dl, ll],
        include_combos=True,
    )
    return StaadFile(
        "Staircase — waist slab + landings (plate model)",
        "struds-staircase.std",
        text,
        [
            (
                "Flight",
                f"{steps} treads × {tread} mm / {rise} mm rise; waist {waist} mm; width {width} m",
            ),
            (
                "Geometry",
                f"bottom landing {bottom_landing} m, run {run:.2f} m, top landing "
                f"{top_landing} m, storey rise {rise_total:.2f} m",
            ),
            ("Loads", f"finish/steps {finish_load} kN/m², live {live_load} kN/m²"),
        ],
    )


def generate_sunshade(
    band_length: float,
    projection: float,
    thickness: float,
    column_spacing: float,
    column_size: float,
    beam_width: float,
    beam_depth: float,
    stub_height: float,
    fck: float = 25.0,
    finish_load: float = 0.0,
) -> StaadFile:
    """Cantilever sunshade (chhajja) plate on a floor beam between column stubs."""
    mesh = MeshBuilder()
    z0 = stub_height
    y_face = beam_width / 2000.0
    mesh.strip(
        (0, y_face, z0),
        (band_length, 0, 0),
        (0, projection, 0),
        max(round(band_length / 0.5), 4),
        2,
    )
    n_cols = max(floor(band_length / column_spacing) + 1, 2)
    actual_spacing = band_length / (n_cols - 1)
    beam_nodes: list[int] = []
    for c in range(n_cols):
        top = mesh.node(c * actual_spacing, 0, z0)
        base = mesh.node(c * actual_spacing, 0, 0)
        mesh.member(base, top)  # column stub
        beam_nodes.append(top)
    for b in range(len(beam_nodes) - 1):
        mesh.member(beam_nodes[b], beam_nodes[b + 1])  # floor beam
    base_joints = sorted(mesh.joints_where(lambda p: abs(p[2]) < 1e-6))
    n_col_members = n_cols
    n_beam_members = n_cols - 1
    cs = column_size / 1000.0
    bw, bd = beam_width / 1000.0, beam_depth / 1000.0

    dl = LoadCase(
        1,
        "Dead",
        "DL - selfweight + finishes",
        [selfweight_line(), *element_pressure_lines(f"1 TO {mesh.element_count}", finish_load)],
    )
    text = emit_staad(
        job_name="SUNSHADE (CHHAJJA)",
        fck=fck,
        joints=mesh.joints_block(),
        elements=mesh.elements_block(),
        members=mesh.members_block(),
        element_thickness=f"1 TO {mesh.element_count} TH {thickness / 1000:.3f}",
        member_property=(
            f"1 TO {n_col_members} PRI {cs:.3f} {cs:.3f}\n"
            f"{n_col_members + 1} TO {n_col_members + n_beam_members} "
            f"PRI {bw:.3f} {bd:.3f}"
        ),
        supports=f"{range_of(base_joints)} FIXED",
        cases=[dl],
        include_combos=False,
    )
    return StaadFile(
        "Sunshade (chhajja) — cantilever slab on floor beam",
        "struds-sunshade.std",
        text,
        [
            ("Shade", f"{band_length} m band × {projection} m projection, {thickness} mm thick"),
            (
                "Frame",
                f"{n_cols} columns @ {actual_spacing:.2f} m, beam {beam_width} × {beam_depth} mm",
            ),
            ("Loads", f"finish {finish_load} kN/m² + selfweight"),
            (
                "Note",
                "Cantilever plates share nodes with the beam line; check beam torsion/"
                "flexure in STAAD concrete design",
            ),
        ],
    )


def generate_lintel(
    clear_span: float,
    bearing: float,
    wall_height: float,
    wall_thickness: float,
    b_mm: float,
    D_mm: float,
    fck: float = 25.0,
    wall_load: float = 0.0,
    live_load: float = 0.0,
) -> StaadFile:
    """Lintel member line over an opening, fixed into masonry bearings."""
    mesh = MeshBuilder()
    span = clear_span / 1000.0
    brg = bearing / 1000.0
    n = max(round(span / 0.25), 4)
    inner = [mesh.node(brg + (span * i) / n, 0, 0) for i in range(n + 1)]
    left = mesh.node(0, 0, 0)
    right = mesh.node(span + 2 * brg, 0, 0)
    chain = [left, *inner, right]
    members = [mesh.member(a, b) for a, b in zip(chain, chain[1:], strict=False)]
    load_height = min(clear_span, wall_height * 1000.0) / 1000.0
    wall = wall_load * load_height

    dl = LoadCase(1, "Dead", "DL - selfweight + masonry over the opening",
                  [selfweight_line(), *member_udl_lines(members, wall)])
    ll = LoadCase(2, "Live", "LL - lintel live", member_udl_lines(members, live_load))
    text = emit_staad(
        job_name="LINTEL",
        fck=fck,
        joints=mesh.joints_block(),
        members=mesh.members_block(),
        member_property=f"1 TO {mesh.member_total} PRI {b_mm / 1000.0:.3f} {D_mm / 1000.0:.3f}",
        supports=f"{left} {right} FIXED",
        cases=[dl, ll],
        include_combos=True,
    )
    return StaadFile(
        "Lintel over an opening — member line",
        "struds-lintel.std",
        text,
        [
            ("Opening", f"{clear_span} mm clear, {bearing} mm bearings"),
            ("Section", f"{b_mm} × {D_mm} mm, fck {fck}"),
            ("Loads", f"masonry {wall:.2f} kN/m over {load_height:.2f} m, live {live_load} kN/m"),
            ("Note", "bearing restraint is idealised as FIXED — verify masonry quality"),
        ],
    )


def generate_plinth_beam(
    span: float,
    b_mm: float,
    D_mm: float,
    wall_height: float,
    wall_thickness: float,
    fck: float = 25.0,
    wall_load: float = 0.0,
    live_load: float = 0.0,
) -> StaadFile:
    """Plinth tie beam between two supports, wall UDL applied."""
    mesh = MeshBuilder()
    span_m = span / 1000.0
    n = max(round(span_m / 0.25), 4)
    inner = [mesh.node((span_m * i) / n, 0, 0) for i in range(n + 1)]
    members = [mesh.member(a, b) for a, b in zip(inner, inner[1:], strict=False)]
    wall = wall_load * wall_thickness / 1000.0 * wall_height

    dl = LoadCase(1, "Dead", "DL - selfweight + infill wall",
                  [selfweight_line(), *member_udl_lines(members, wall)])
    ll = LoadCase(2, "Live", "LL - plinth live", member_udl_lines(members, live_load))
    text = emit_staad(
        job_name="PLINTH BEAM",
        fck=fck,
        joints=mesh.joints_block(),
        members=mesh.members_block(),
        member_property=f"1 TO {mesh.member_total} PRI {b_mm / 1000.0:.3f} {D_mm / 1000.0:.3f}",
        supports=f"{inner[0]} {inner[-1]} FIXED",
        cases=[dl, ll],
        include_combos=True,
    )
    return StaadFile(
        "Plinth tie beam — member line",
        "struds-plinth-beam.std",
        text,
        [
            ("Span", f"{span} mm between supports"),
            ("Section", f"{b_mm} × {D_mm} mm, fck {fck}"),
            ("Loads", f"wall {wall:.2f} kN/m ({wall_height} mm high), live {live_load} kN/m"),
            ("Note", "settlement is not modelled — check relative displacement separately"),
        ],
    )


# ── node table + slab (port of import/table.ts, slab.ts) ─────────────────────


@dataclass
class SlabNode:
    id: str
    x: float
    y: float
    z: float = 0.0


def parse_node_table(text: str) -> tuple[list[SlabNode], list[str], str]:
    """Parse a CSV/TSV/whitespace node table into nodes + warnings + delimiter."""
    warnings: list[str] = []
    rows = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not rows:
        return [], ["Empty table."], "comma"

    first = rows[0]
    delimiter = (
        "tab"
        if "\t" in first
        else "semicolon"
        if ";" in first
        else "comma"
        if "," in first
        else "space"
    )

    def split(line: str) -> list[str]:
        if delimiter == "tab":
            return line.split("\t")
        if delimiter == "semicolon":
            return line.split(";")
        if delimiter == "comma":
            return line.split(",")
        return line.split()

    start, x_idx, y_idx = 0, 0, 1
    head = [c.strip().lower() for c in split(first)]
    looks_header = any(c in ("node", "x", "id", "joint") for c in head)
    if looks_header:
        start = 1
        if "x" in head:
            x_idx = head.index("x")
        if "y" in head:
            y_idx = head.index("y")
    else:
        # Headerless: if every row starts with a strictly increasing integer
        # (1, 2, 3, …) treat that column as a node id, not a coordinate.
        numeric = [[_to_float(c) for c in split(r)] for r in rows]
        id_like = all(
            len(r) >= 3 and r[0] is not None and r[0].is_integer() and r[0] == idx + 1
            for idx, r in enumerate(numeric)
        )
        if id_like:
            x_idx, y_idx = 1, 2

    nodes: list[SlabNode] = []
    for i in range(start, len(rows)):
        cells = [c.strip() for c in split(rows[i])]
        x = _to_float(cells[x_idx]) if x_idx < len(cells) else None
        y = _to_float(cells[y_idx]) if y_idx < len(cells) else None
        if x is not None and y is not None:
            id_cell = next(
                (
                    c
                    for idx, c in enumerate(cells)
                    if idx not in (x_idx, y_idx) and c and _to_float(c) is None
                ),
                str(len(nodes) + 1),
            )
            nodes.append(SlabNode(id_cell, x, y, 0.0))
        else:
            warnings.append(f"Row {i + 1} skipped — no readable x/y pair.")
    if len(nodes) < 4:
        warnings.append("At least 4 nodes are needed to generate a slab.")
    return nodes, warnings, delimiter


def _to_float(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def generate_slab(
    nodes: list[SlabNode],
    thickness: float,
    finish: float,
    live: float,
    fck: float = 25.0,
    support_type: str = "FIXED",
) -> dict:
    """STAAD plate model from a node coordinate table (grid + supports)."""
    warnings: list[str] = []
    if len(nodes) < 4:
        return {
            "text": "",
            "summary": [],
            "warnings": ["Need at least 4 nodes to generate a slab."],
            "filename": "struds-slab.std",
            "title": "Slab from node table",
        }

    xs = sorted({round(n.x, 3) for n in nodes})
    ys = sorted({round(n.y, 3) for n in nodes})
    grid_nodes = [n for n in nodes if round(n.x, 3) in xs and round(n.y, 3) in ys]
    if len(grid_nodes) < len(nodes):
        warnings.append(
            f"{len(nodes) - len(grid_nodes)} node(s) are off the coordinate "
            f"grid and were ignored as supports."
        )
    if not grid_nodes:
        warnings.append(
            "No node fell on a grid intersection — snapping all nodes to "
            "the nearest intersection as supports."
        )

    mesh = MeshBuilder()
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            mesh.strip(
                (xs[i], ys[j], 0), (xs[i + 1] - xs[i], 0, 0), (0, ys[j + 1] - ys[j], 0), 2, 2
            )

    support_keys = {f"{n.x:.3f}|{n.y:.3f}" for n in grid_nodes}
    support_ids = mesh.joints_where(lambda p: f"{p[0]:.3f}|{p[1]:.3f}" in support_keys)
    if not support_ids:
        warnings.append(
            "No supports matched the node table — add column positions as "
            "node rows (x, y in metres)."
        )

    dl = LoadCase(
        1,
        "Dead",
        "DL - selfweight + floor finish",
        [selfweight_line(), *element_pressure_lines(f"1 TO {mesh.element_count}", finish)],
    )
    ll = LoadCase(
        2,
        "Live",
        "LL - floor live load",
        element_pressure_lines(f"1 TO {mesh.element_count}", live),
    )

    span_x = (xs[-1] if xs else 0) - (xs[0] if xs else 0)
    span_y = (ys[-1] if ys else 0) - (ys[0] if ys else 0)
    text = emit_staad(
        job_name="SLAB FROM NODE TABLE",
        fck=fck,
        joints=mesh.joints_block(),
        elements=mesh.elements_block(),
        element_thickness=f"1 TO {mesh.element_count} TH {thickness / 1000:.3f}",
        supports=f"{range_of(support_ids)} {support_type}" if support_ids else "",
        cases=[dl, ll],
        include_combos=True,
    )
    return {
        "title": "Slab from node table",
        "filename": "struds-slab.std",
        "text": text,
        "summary": [
            (
                "Grid",
                f"{len(xs)} × {len(ys)} ordinates → {mesh.element_count} "
                f"plates, {mesh.joint_count} joints",
            ),
            ("Extent", f"{span_x:.2f} × {span_y:.2f} m"),
            ("Supports", f"{len(support_ids)} joints {support_type} (from the node table)"),
            ("Slab", f"{thickness} mm; finish {finish} kN/m²; live {live} kN/m²"),
        ],
        "warnings": warnings,
    }


def generate_rect_slabs(
    nodes,
    slabs,
    support_type: str = "FIXED",
) -> dict:
    """STAAD plate model from the frozen node + rectangular-slab sheets.

    ``nodes`` are objects with ``id``, ``x``, ``y`` and optional ``z`` in metres.
    ``slabs`` are objects with ``id``, ``nodes`` (four corner ids), ``thick``
    (mm), ``finish`` and ``live`` (kN/m²) and ``fck`` (MPa).  Each slab becomes
    one plate element; every node joint is supported with ``support_type``.
    Mixed ``fck`` values are rejected because this starter emits one concrete
    material block.
    """
    warnings: list[str] = []
    if support_type not in ("FIXED", "PINNED"):
        raise ValueError("support_type must be FIXED or PINNED")
    node_rows = list(nodes)
    slab_rows = list(slabs)
    if len(node_rows) < 3:
        raise ValueError("At least 3 nodes are needed for a rectangular-slab model.")
    if not slab_rows:
        raise ValueError("At least one rectangular slab is required.")

    fck_values = {float(getattr(slab, "fck", 25.0) or 25.0) for slab in slab_rows}
    if len(fck_values) != 1:
        raise ValueError("All slabs in one sheet must share the same fck.")
    fck = next(iter(fck_values))

    mesh = MeshBuilder()
    joint_by_node = {}
    for node in node_rows:
        joint_by_node[str(node.id)] = mesh.node(
            float(node.x), float(node.y), float(getattr(node, "z", 0.0) or 0.0)
        )

    elements: list[tuple[int, object]] = []
    for slab in slab_rows:
        try:
            corner_ids = [joint_by_node[str(node_id)] for node_id in slab.nodes]
        except KeyError as exc:
            mark = getattr(slab, "id", "?")
            raise ValueError(
                f"Slab {mark} references unknown node {exc.args[0]}."
            ) from exc
        if len(corner_ids) != 4 or len(set(corner_ids)) != 4:
            raise ValueError(
                f"Slab {getattr(slab, 'id', '?')} needs four distinct corner nodes."
            )
        mesh.quad(*corner_ids)
        elements.append((mesh.element_count, slab))

    thickness_lines = "\n".join(
        f"{element_id} TH {float(getattr(slab, 'thick', 0.0)) / 1000.0:.3f}"
        for element_id, slab in elements
    )
    dead_body = [selfweight_line()]
    live_body: list[str] = []
    for element_id, slab in elements:
        finish = float(getattr(slab, "finish", 0.0) or 0.0)
        live = float(getattr(slab, "live", 0.0) or 0.0)
        if finish:
            dead_body.extend(element_pressure_lines(str(element_id), finish))
        if live:
            live_body.extend(element_pressure_lines(str(element_id), live))

    cases = [LoadCase(1, "Dead", "DL - selfweight + slab finish", dead_body)]
    if live_body:
        cases.append(LoadCase(2, "Live", "LL - slab live load", live_body))

    support_ids = list(range(1, mesh.joint_count + 1))
    text = emit_staad(
        job_name="RECTANGULAR SLAB SHEET",
        fck=fck,
        joints=mesh.joints_block(),
        elements=mesh.elements_block(),
        element_thickness=thickness_lines,
        supports=f"{range_of(support_ids)} {support_type}",
        cases=cases,
        include_combos=True,
    )
    thicknesses = sorted({float(getattr(s, "thick", 0.0)) for _, s in elements})
    return {
        "title": "Rectangular slab sheet",
        "filename": "struds-rect-slabs.std",
        "text": text,
        "summary": [
            ("Slabs", f"{len(elements)} plate elements from {len(node_rows)} nodes"),
            ("Supports", f"{len(support_ids)} joints {support_type}"),
            ("Thickness", ", ".join(f"{value:g} mm" for value in thicknesses)),
            ("Concrete", f"fck {fck:g} MPa"),
        ],
        "warnings": warnings,
    }


# name -> parametric generator for the component-style dispatch
GENERATORS = {
    "shear-wall": generate_shear_wall,
    "lift-core": generate_lift_core,
    "stair": generate_staircase,
    "sunshade": generate_sunshade,
    "lintel": generate_lintel,
    "plinth-beam": generate_plinth_beam,
}

__all__ = [
    "MeshBuilder",
    "LoadCase",
    "StaadFile",
    "concrete_e",
    "edge_shares",
    "joint_load_lines",
    "selfweight_line",
    "element_pressure_lines",
    "range_of",
    "emit_staad",
    "generate_shear_wall",
    "generate_lift_core",
    "generate_staircase",
    "generate_sunshade",
    "generate_lintel",
    "generate_plinth_beam",
    "member_udl_lines",
    "SlabNode",
    "parse_node_table",
    "generate_slab",
    "GENERATORS",
]
