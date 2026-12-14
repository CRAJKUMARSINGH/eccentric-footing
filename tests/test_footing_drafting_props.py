"""Property-based tests for ``footing_drafting`` (tasks 7.1-7.10).

All DXF assertions are true round-trips: files are written to a temp dir
(Hypothesis @given cannot take pytest fixtures such as tmp_path) and re-opened with ezdxf.  The ``st_record()`` strategy (task 7.1) draws a
position class, pad L/B with aspect <= 2, column dims, cover-safe xp/yp offsets
(boundary projections exactly COVER_MM, matching what ``pad_geometry``
enforces), bar selections, an optional strap list and ok_all/infeasible flags.

KNOWN SPEC CONFLICT — Property 5 / task 7.6 (plot containment): the support
grid coincides with the plot lines (7620 mm across; rear line at y = 12180),
so a cover-only boundary projection necessarily places pad edges
(column_half + 50 mm) *outside* ``envelope_mm()``.  Literal containment is
unsatisfiable without changing the design basis.  ``test_plot_containment``
therefore asserts the documented actual geometry instead: a universal
overhang bound plus exact per-side overhang values, and strict containment on
every axis where the geometry permits it.
"""
import csv
import math
import tempfile
from collections import Counter
from pathlib import Path

import pytest
from hypothesis import assume, given, settings, strategies as st

# Module-level skip guard: drafting is optional on ezdxf (Req 6.1).
ezdxf = pytest.importorskip("ezdxf")

import footing_drafting as fd

POS_CLASSES = ("corner", "edge_x", "edge_y", "center")
FG_NAMES = sorted(fd.FG_NODE)          # FG1..FG10 (lexicographic)
NEIGHBOUR_NAMES = {n: [m for m in FG_NAMES if m != n] for n in FG_NAMES}

TOL_MM = 1.0   # placement / projection tolerance used across the spec


# ---------------------------------------------------------------------------
# Task 7.1 — st_record() strategy
# ---------------------------------------------------------------------------

def _bar_spec(draw):
    """One bars_x/bars_y selection: dict or 3-tuple, both accepted."""
    dia = draw(st.sampled_from([10, 12, 16, 20]))
    count = draw(st.integers(2, 24))
    spc = draw(st.integers(75, 300))
    if draw(st.booleans()):
        return {"dia_mm": dia, "count": count, "spacing_mm": spc}
    return (dia, count, spc)


@st.composite
def _st_strap(draw, source_name):
    """One strap-map entry; target is always a *different* FG so the layout
    centreline has non-zero length."""
    return {
        "target": draw(st.sampled_from(NEIGHBOUR_NAMES[source_name])),
        "dir": draw(st.sampled_from(["x", "y"])),
        "span": draw(st.floats(1.0, 8.0)),
        "bw": draw(st.floats(0.30, 0.60)),
        "D": draw(st.floats(0.45, 1.50)),
        "nt": draw(st.integers(2, 8)),
        "sv": draw(st.integers(75, 300)),
    }


def _apply_offsets(rec):
    """Set xp/yp so every boundary-side projection equals COVER_MM exactly —
    the same relation ``design_pad``/``projections`` produces and
    ``pad_geometry`` enforces."""
    i, j = fd.FG_NODE[rec["name"]]
    sides = fd._boundary_sides(i, j, rec["pos"])
    L, B, l, b = (float(rec[k]) for k in ("L", "B", "l", "b"))
    rec["xp"] = ((L / 2 - l / 2 - fd.COVER_MM / 1000.0)
                 if ("x0" in sides or "x1" in sides) else 0.0)
    rec["yp"] = ((B / 2 - b / 2 - fd.COVER_MM / 1000.0)
                 if ("y0" in sides or "y1" in sides) else 0.0)
    return rec


@st.composite
def st_record(draw):
    """A synthetic footing design record consumable by every drafting API."""
    name = draw(st.sampled_from(FG_NAMES))
    pos = draw(st.sampled_from(POS_CLASSES))
    l = draw(st.floats(0.20, 0.45))
    b = draw(st.floats(0.20, 0.45))
    L = draw(st.floats(0.60, 3.00))
    B = draw(st.floats(0.60, 3.00))
    assume(max(L, B) / min(L, B) <= 2.0)          # constructible aspect
    assume(L >= l + 0.12 and B >= b + 0.12)       # cover-only offset >= 0
    rec = {
        "name": name, "pos": pos,
        "L": L, "B": B, "D": draw(st.floats(0.30, 1.50)),
        "xp": 0.0, "yp": 0.0,
        "l": l, "b": b,
        "bars_x": _bar_spec(draw), "bars_y": _bar_spec(draw),
        "straps": draw(st.lists(_st_strap(name), max_size=3)),
        "ok_all": draw(st.booleans()),
        "infeasible": draw(st.booleans()),
    }
    return _apply_offsets(rec)


@st.composite
def st_record_with_straps(draw):
    """st_record() guaranteed to carry at least one strap entry."""
    rec = draw(st_record())
    if not rec["straps"]:
        rec["straps"] = [draw(_st_strap(rec["name"]))]
    return rec


@st.composite
def st_issued_record(draw):
    """st_record() forced to the issued state (ok_all, feasible) so mesh and
    strap BBS rows are always emitted."""
    rec = draw(st_record())
    rec["ok_all"] = True
    rec["infeasible"] = False
    return rec


@st.composite
def st_records(draw, min_size=1, max_size=4):
    """Unique-name record lists — required because generate_all keys detail
    sheets by group name."""
    n = draw(st.integers(min_size, max_size))
    recs = [draw(st_record()) for _ in range(n)]
    assume(len({r["name"] for r in recs}) == n)
    return recs


# ---------------------------------------------------------------------------
# DXF round-trip helpers
# ---------------------------------------------------------------------------

def _closed_polylines(doc, layer):
    return [e for e in doc.modelspace().query("LWPOLYLINE")
            if e.dxf.layer == layer and e.closed]


def _poly_points(entity):
    return [tuple(p[:2]) for p in entity.get_points()]


def _poly_bbox(entity):
    pts = _poly_points(entity)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def _entity_sig(entity):
    """Handle/timestamp-free signature of one modelspace entity."""
    t = entity.dxftype()
    d = entity.dxf
    if t == "LWPOLYLINE":
        pts = tuple((round(x, 3), round(y, 3))
                    for x, y in _poly_points(entity))
        return (t, d.layer, bool(entity.closed), pts)
    if t == "LINE":
        return (t, d.layer,
                (round(d.start.x, 3), round(d.start.y, 3)),
                (round(d.end.x, 3), round(d.end.y, 3)))
    if t in ("TEXT", "MTEXT"):
        return (t, d.layer, d.text,
                (round(d.insert.x, 3), round(d.insert.y, 3)))
    if t == "CIRCLE":
        return (t, d.layer, round(d.center.x, 3), round(d.center.y, 3),
                round(d.radius, 3))
    return (t, d.layer)


def _layer_sigs(doc):
    """layer -> Counter of entity signatures (order-insensitive)."""
    out = {}
    for e in doc.modelspace():
        out.setdefault(e.dxf.layer, Counter())[_entity_sig(e)] += 1
    return out


def _entity_seq(doc):
    """Ordered entity signatures — used for idempotent-regeneration checks."""
    return [_entity_sig(e) for e in doc.modelspace()]


def _write_layout(records, tmp_path):
    path = tmp_path / "layout.dxf"
    fd.write_layout_dxf(records, path)
    return ezdxf.readfile(path)


def _pad_and_col_bboxes(doc):
    """Single-record helper: (pad bbox, column bbox) from the layout."""
    pads = _closed_polylines(doc, "FOOT-PAD")
    cols = _closed_polylines(doc, "FOOT-COL")
    assert len(pads) == 1 and len(cols) == 1
    return _poly_bbox(pads[0]), _poly_bbox(cols[0])


# ---------------------------------------------------------------------------
# Task 7.2 — Property 1: layout round-trip counts (Req 1.1, 7.1)
# ---------------------------------------------------------------------------

@given(st.lists(st_record(), min_size=1, max_size=10))
@settings(max_examples=100, deadline=None)
def test_layout_round_trip_counts(records):
    with tempfile.TemporaryDirectory() as td:
        doc = _write_layout(records, Path(td))
    n = len(records)
    assert len(_closed_polylines(doc, "FOOT-PAD")) == n
    assert len(_closed_polylines(doc, "FOOT-COL")) == n


# ---------------------------------------------------------------------------
# Task 7.3 — Property 2: placement equivalence (Req 1.2)
# ---------------------------------------------------------------------------

@given(st_record())
@settings(max_examples=100, deadline=None)
def test_placement_equivalence(rec):
    with tempfile.TemporaryDirectory() as td:
        doc = _write_layout([rec], Path(td))
    (px0, py0, px1, py1), _col = _pad_and_col_bboxes(doc)
    want = fd.pad_geometry(rec)
    assert px0 == pytest.approx(want.x0, abs=TOL_MM)
    assert py0 == pytest.approx(want.y0, abs=TOL_MM)
    assert px1 == pytest.approx(want.x1, abs=TOL_MM)
    assert py1 == pytest.approx(want.y1, abs=TOL_MM)


# ---------------------------------------------------------------------------
# Task 7.4 — Property 3: strap mapping invariant (Req 1.3)
# ---------------------------------------------------------------------------

@given(st_record_with_straps())
@settings(max_examples=100, deadline=None)
def test_strap_mapping_invariant(rec):
    with tempfile.TemporaryDirectory() as td:
        doc = _write_layout([rec], Path(td))
    straps_poly = _closed_polylines(doc, "FOOT-STRAP")
    assert len(straps_poly) == len(rec["straps"])

    i, j = fd.FG_NODE[rec["name"]]
    p1 = fd.node_xy_mm(i, j)          # column centre == grid node
    for strap, poly in zip(rec["straps"], straps_poly):
        ti, tj = fd.FG_NODE[strap["target"]]
        p2 = fd.node_xy_mm(ti, tj)
        pts = _poly_points(poly)
        assert len(pts) == 4
        v0, v1, v2, v3 = pts
        # Centreline endpoints are the midpoints of the two short edges.
        m1 = ((v0[0] + v3[0]) / 2.0, (v0[1] + v3[1]) / 2.0)
        m2 = ((v1[0] + v2[0]) / 2.0, (v1[1] + v2[1]) / 2.0)
        assert m1[0] == pytest.approx(p1[0], abs=TOL_MM)
        assert m1[1] == pytest.approx(p1[1], abs=TOL_MM)
        assert m2[0] == pytest.approx(p2[0], abs=TOL_MM)
        assert m2[1] == pytest.approx(p2[1], abs=TOL_MM)
        # Rectangle width equals the strap beam width.
        width = math.hypot(v0[0] - v3[0], v0[1] - v3[1])
        assert width == pytest.approx(float(strap["bw"]) * 1000.0,
                                      abs=TOL_MM)


# ---------------------------------------------------------------------------
# Task 7.5 — Property 4: boundary cover-only projection (Req 2.1)
# ---------------------------------------------------------------------------

@given(st_record())
@settings(max_examples=100, deadline=None)
def test_boundary_cover_only_projection(rec):
    i, j = fd.FG_NODE[rec["name"]]
    sides = fd._boundary_sides(i, j, rec["pos"])
    assume(sides)                     # at least one boundary side to check
    with tempfile.TemporaryDirectory() as td:
        doc = _write_layout([rec], Path(td))
    (px0, py0, px1, py1), (cx0, cy0, cx1, cy1) = _pad_and_col_bboxes(doc)
    projections = {
        "x0": cx0 - px0,
        "x1": px1 - cx1,
        "y0": cy0 - py0,
        "y1": py1 - cy1,
    }
    for side in sides:
        assert abs(projections[side] - fd.COVER_MM) <= TOL_MM + 1e-6


# ---------------------------------------------------------------------------
# Task 7.6 — Property 5: plot containment (Req 2.3) — DOCUMENTED CONFLICT
# ---------------------------------------------------------------------------

@given(st_record())
@settings(max_examples=100, deadline=None)
def test_plot_containment(rec):
    """Pads must stay inside ``envelope_mm()`` — AS WRITTEN THIS CANNOT HOLD.

    Conflict (see module docstring / tasks.md Notes): the grid boundary lines
    coincide with the plot lines, so a cover-only boundary projection puts the
    pad edge ``column_half + COVER_MM`` *outside* the envelope on every
    boundary side, and a concentric pad on a boundary node overhangs by half
    its own dimension.  This test asserts the documented actual geometry:

    * universal bound — no pad edge lies more than half the pad dimension
      plus cover outside the envelope (the worst legal case);
    * exact overhang — on each boundary side the pad edge sits exactly
      ``column_half + COVER_MM`` beyond the plot/grid line;
    * strict containment on every axis where the node is not on the
      envelope line (and the lower edge for rear-row nodes).
    """
    with tempfile.TemporaryDirectory() as td:
        doc = _write_layout([rec], Path(td))
    (px0, py0, px1, py1), _col = _pad_and_col_bboxes(doc)
    i, j = fd.FG_NODE[rec["name"]]
    sides = set(fd._boundary_sides(i, j, rec["pos"]))
    env = fd.envelope_mm()
    L_mm, B_mm = float(rec["L"]) * 1000.0, float(rec["B"]) * 1000.0
    l_mm, b_mm = float(rec["l"]) * 1000.0, float(rec["b"]) * 1000.0

    # (a) Universal documented bound: overshoot never exceeds the pad's own
    # half-extent plus cover (covers boundary cover-only AND concentric pads
    # centred on a boundary node).
    assert px0 >= env[0] - (L_mm / 2.0 + fd.COVER_MM + TOL_MM)
    assert px1 <= env[2] + (L_mm / 2.0 + fd.COVER_MM + TOL_MM)
    assert py0 >= env[1] - (B_mm / 2.0 + fd.COVER_MM + TOL_MM)
    assert py1 <= env[3] + (B_mm / 2.0 + fd.COVER_MM + TOL_MM)

    # (b) Exact documented overhang on boundary sides: the plot line IS the
    # grid line, so the pad edge lands column_half + cover beyond it.
    if "x0" in sides:
        assert px0 == pytest.approx(-(l_mm / 2.0 + fd.COVER_MM), abs=TOL_MM)
    if "x1" in sides:
        assert px1 == pytest.approx(env[2] + l_mm / 2.0 + fd.COVER_MM,
                                    abs=TOL_MM)
    if "y0" in sides:
        # Front surplus (2820 mm) absorbs this overhang — still inside plot.
        assert py0 == pytest.approx(-(b_mm / 2.0 + fd.COVER_MM), abs=TOL_MM)
        assert py0 >= env[1]
    if "y1" in sides:
        assert py1 == pytest.approx(env[3] + b_mm / 2.0 + fd.COVER_MM,
                                    abs=TOL_MM)

    # (c) Strict containment wherever the node does not sit on that envelope
    # line.  i == 1 nodes are 3810 mm inside both X plot lines; j != 3 rows
    # keep the whole pad inside the longitudinal envelope.
    if i == 1:
        assert env[0] <= px0 <= px1 <= env[2]
    if j != 3:
        assert env[1] <= py0 <= py1 <= env[3]
    else:
        assert py0 >= env[1]  # lower edge still strictly inside


# ---------------------------------------------------------------------------
# Task 7.7 — Property 6: BBS coverage exactness (Req 4.1)
# ---------------------------------------------------------------------------

@given(st.lists(st_record(), min_size=1, max_size=6))
@settings(max_examples=100, deadline=None)
def test_bbs_coverage_exactness(records):
    items = fd.bar_items(records)
    expected = Counter()
    for rec in records:
        g = rec["name"]
        if rec.get("infeasible") or not rec.get("ok_all"):
            expected[f"{g}-HOLD"] += 1
        else:
            expected[f"{g}-X1"] += 1
            expected[f"{g}-Y1"] += 1
            for k in range(1, len(rec.get("straps") or []) + 1):
                expected[f"{g}-S{k}-MAIN"] += 1
                expected[f"{g}-S{k}-STR"] += 1
    assert Counter(it.mark for it in items) == expected
    # HOLD rows carry no steel and are the only rows for held groups.
    for it in items:
        if it.member == "HOLD":
            assert it.count == 0 and it.dia_mm == 0
            assert it.weight_kg == 0.0


# ---------------------------------------------------------------------------
# Task 7.8 — Property 7: BBS length equivalence (Req 4.4)
# ---------------------------------------------------------------------------

def _unit_weight_kg_m(dia_mm):
    """Independent recomputation: pi/4 d^2 rho, kg/m."""
    return math.pi / 4.0 * (dia_mm / 1000.0) ** 2 * 7850.0


@given(st_issued_record())
@settings(max_examples=100, deadline=None)
def test_bbs_length_equivalence(rec):
    items = fd.bar_items([rec])
    g = rec["name"]
    L_mm, B_mm = float(rec["L"]) * 1000.0, float(rec["B"]) * 1000.0

    mesh = {it.member: it for it in items
            if it.member in ("X-MESH", "Y-MESH")}
    assert set(mesh) == {"X-MESH", "Y-MESH"}
    dia_x, _nx, _spx = fd._bar_spec(rec["bars_x"], g, "bars_x")
    dia_y, _ny, _spy = fd._bar_spec(rec["bars_y"], g, "bars_y")

    # Scheduled length = pad dimension + 2 x anchorage, within 0.5 mm.
    assert mesh["X-MESH"].length_mm == pytest.approx(
        fd.bar_length_mm(L_mm, dia_x), abs=0.5)
    assert mesh["Y-MESH"].length_mm == pytest.approx(
        fd.bar_length_mm(B_mm, dia_y), abs=0.5)

    # Every row's weight equals count x length x the unit-weight formula.
    for it in items:
        if it.dia_mm <= 0:
            continue
        expected_kg = (it.count * (it.length_mm / 1000.0)
                       * _unit_weight_kg_m(it.dia_mm))
        assert it.weight_kg == pytest.approx(expected_kg, rel=1e-6)

    # Strap main bars: length from strap span + T20 anchorage.
    for idx, strap in enumerate(rec.get("straps") or [], start=1):
        mains = [it for it in items if it.mark == f"{g}-S{idx}-MAIN"]
        assert len(mains) == 1
        assert mains[0].dia_mm == fd.STRAP_MAIN_DIA_MM
        assert mains[0].length_mm == pytest.approx(
            fd.bar_length_mm(float(strap.get("span", 0.0)) * 1000.0,
                             fd.STRAP_MAIN_DIA_MM), abs=0.5)


# ---------------------------------------------------------------------------
# Task 7.9 — Property 8: sourcing metamorphism (Req 5.1)
# ---------------------------------------------------------------------------

_MUTABLE_FIELDS = ("L", "B", "l", "b", "bars_x", "bars_y",
                   "ok_all", "infeasible", "straps")


@st.composite
def st_mutation_case(draw):
    """(rec_a, rec_b, field, mutated_a): two distinct-name records plus one
    field-level mutation of rec_a that keeps the record draft-valid."""
    rec_a = draw(st_record())
    rec_b = draw(st_record())
    assume(rec_a["name"] != rec_b["name"])
    field = draw(st.sampled_from(_MUTABLE_FIELDS))
    mut = dict(rec_a)
    mut["straps"] = list(rec_a.get("straps") or [])

    if field in ("L", "B"):
        new = draw(st.floats(0.60, 3.00))
        # Keep the change visible in the formatted CSV columns (%.1f mm).
        assume(abs(new - float(rec_a[field])) > 0.02)
        mut[field] = new
        assume(float(mut["L"]) >= float(mut["l"]) + 0.12
               and float(mut["B"]) >= float(mut["b"]) + 0.12)
        _apply_offsets(mut)
    elif field in ("l", "b"):
        new = draw(st.floats(0.20, 0.45))
        assume(abs(new - float(rec_a[field])) > 0.005)
        mut[field] = new
        assume(float(mut["L"]) >= float(mut["l"]) + 0.12
               and float(mut["B"]) >= float(mut["b"]) + 0.12)
        _apply_offsets(mut)
    elif field in ("bars_x", "bars_y"):
        spec = mut[field]
        new_count = draw(st.integers(2, 24))
        if isinstance(spec, dict):
            mut[field] = dict(spec, count=new_count)
        else:
            dia, _c, spc = spec
            mut[field] = (dia, new_count, spc)
        assume(new_count != (spec.get("count") if isinstance(spec, dict)
                             else spec[1]))
    elif field in ("ok_all", "infeasible"):
        # Constrain so the flip really toggles the issued/held state:
        # ok_all flips only matter when the record is not infeasible, and
        # infeasible flips only matter when ok_all is set.
        if field == "ok_all":
            assume(not rec_a["infeasible"])
        else:
            assume(rec_a["ok_all"])
        mut[field] = not mut[field]
    elif field == "straps":
        if mut["straps"]:
            mut["straps"] = []
        else:
            mut["straps"] = [draw(_st_strap(mut["name"]))]
    return rec_a, rec_b, field, mut


def _emit_layout_csv(records, tmp_path, tag):
    """Write layout DXF + BBS CSV for ``records``; return (doc, csv_rows)."""
    d = tmp_path / tag
    d.mkdir(parents=True, exist_ok=True)
    layout = d / "layout.dxf"
    fd.write_layout_dxf(records, layout)
    items = fd.bar_items(records)
    csv_path = d / "bbs.csv"
    fd.write_bbs_csv(items, csv_path)
    with csv_path.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    return ezdxf.readfile(layout), rows


def _diff_layers(sig_a, sig_b):
    """Layers whose entity-signature multisets differ."""
    return {layer for layer in set(sig_a) | set(sig_b)
            if sig_a.get(layer) != sig_b.get(layer)}


@given(st_mutation_case())
@settings(max_examples=100, deadline=None)
def test_sourcing_metamorphism(case):
    rec_a, rec_b, field, mut = case
    name_a, name_b = rec_a["name"], rec_b["name"]

    with tempfile.TemporaryDirectory() as td:
        tmp_path = Path(td)
        doc_base, rows_base = _emit_layout_csv([rec_a, rec_b], tmp_path,
                                               "base")
        doc_mut, rows_mut = _emit_layout_csv([mut, rec_b], tmp_path, "mut")

    sig_base, sig_mut = _layer_sigs(doc_base), _layer_sigs(doc_mut)
    data_base, data_mut = rows_base[1:], rows_mut[1:]

    if field in ("L", "B"):
        # Only the mutated pad polyline changes on FOOT-PAD.
        assert _diff_layers(sig_base, sig_mut) == {"FOOT-PAD"}
        delta_mm = (float(mut[field]) - float(rec_a[field])) * 1000.0
        # X-MESH bars run along L (mark <g>-X1); Y-MESH along B (<g>-Y1).
        mark = f"{name_a}-{'X' if field == 'L' else 'Y'}1"
        issued = bool(rec_a.get("ok_all")) and not rec_a.get("infeasible")
        assert len(data_base) == len(data_mut)
        for rb, rm in zip(data_base, data_mut):
            if rb[0] != name_a:
                assert rb == rm                     # group B untouched
                continue
            if rb[2] == mark:
                assert rm[7] != rb[7]               # length_mm changed
                assert float(rm[7]) == pytest.approx(
                    float(rb[7]) + delta_mm, abs=0.6)
                # weight_kg = count * length * unit-weight(dia); recompute
                # the expected delta independently.
                dia = int(rb[3])
                count = int(rb[5])
                unit = math.pi / 4.0 * (dia / 1000.0) ** 2 * 7850.0
                d_kg = count * (delta_mm / 1000.0) * unit
                assert float(rm[8]) == pytest.approx(float(rb[8]) + d_kg,
                                                     abs=0.01)
            else:
                assert rb == rm                     # all other rows identical
        if not issued:
            assert data_base == data_mut           # HOLD row carries no geom

    elif field in ("l", "b"):
        # Column rectangle changes; the cover-only pad edge on the boundary
        # side moves with the column face (pad.x0 = node - l/2 - cover), so
        # FOOT-PAD may change too — but only that, and the BBS is untouched
        # (bar lengths use L/B, never the column dims).
        assert _diff_layers(sig_base, sig_mut) <= {"FOOT-COL", "FOOT-PAD"}
        assert "FOOT-COL" in _diff_layers(sig_base, sig_mut)
        assert data_base == data_mut

    elif field in ("bars_x", "bars_y"):
        # Bar counts live only in the BBS, never in the layout.
        assert _diff_layers(sig_base, sig_mut) == set()
        member = "X-MESH" if field == "bars_x" else "Y-MESH"
        mark = f"{name_a}-{member[0]}1"
        issued = bool(rec_a.get("ok_all")) and not rec_a.get("infeasible")
        assert len(data_base) == len(data_mut)
        for rb, rm in zip(data_base, data_mut):
            if rb[0] != name_a:
                assert rb == rm
            elif rb[2] == mark:
                if issued:
                    assert rm[5] != rb[5]           # count changed
                    assert rm[8] != rb[8]           # weight changed
                    assert rm[7] == rb[7]           # length unchanged
                    assert rm[6] == rb[6]           # spacing unchanged
                else:
                    assert rb == rm                 # HOLD row: no steel data
            else:
                assert rb == rm

    elif field in ("ok_all", "infeasible"):
        # Status flags affect only the BBS (mesh <-> HOLD), never the layout.
        assert _diff_layers(sig_base, sig_mut) == set()
        issued_before = (bool(rec_a.get("ok_all"))
                         and not rec_a.get("infeasible"))
        issued_after = (bool(mut.get("ok_all"))
                        and not mut.get("infeasible"))
        assert issued_before != issued_after      # the flip always toggles
        # Group B rows are identical; group A rows are exactly the HOLD/mesh
        # swap (plus strap rows when straps are present).
        rows_b_base = [r for r in data_base if r[0] == name_b]
        rows_b_mut = [r for r in data_mut if r[0] == name_b]
        assert rows_b_base == rows_b_mut
        marks_a_base = {r[2] for r in data_base if r[0] == name_a}
        marks_a_mut = {r[2] for r in data_mut if r[0] == name_a}
        allowed = {f"{name_a}-X1", f"{name_a}-Y1", f"{name_a}-HOLD"}
        allowed |= {f"{name_a}-S{k}-{s}"
                    for k in range(1, len(rec_a["straps"]) + 1)
                    for s in ("MAIN", "STR")}
        assert marks_a_base <= allowed and marks_a_mut <= allowed
        if issued_before and not issued_after:
            assert marks_a_mut == {f"{name_a}-HOLD"}
        if issued_after and not issued_before:
            assert {f"{name_a}-X1", f"{name_a}-Y1"} <= marks_a_mut
            assert f"{name_a}-HOLD" not in marks_a_mut

    elif field == "straps":
        # Only FOOT-STRAP entities and STRAP-* BBS rows may change.
        changed_layers = _diff_layers(sig_base, sig_mut)
        assert changed_layers <= {"FOOT-STRAP"}
        n_base = sum(sig_base.get("FOOT-STRAP", Counter()).values())
        n_mut = sum(sig_mut.get("FOOT-STRAP", Counter()).values())
        # The layout draws straps for every record regardless of ok_all, and
        # every synthetic strap resolves to a non-zero centreline.
        assert n_mut - n_base == len(mut["straps"]) - len(rec_a["straps"])
        # BBS: mesh rows identical; only STRAP-* rows of group A appear/go.
        mesh_marks = {f"{name_a}-X1", f"{name_a}-Y1"}
        def _mesh_rows(rows):
            return [r for r in rows
                    if r[0] in (name_a, name_b)
                    and r[2] in mesh_marks | {f"{name_b}-X1", f"{name_b}-Y1"}]
        assert _mesh_rows(data_base) == _mesh_rows(data_mut)
        strap_rows_base = [r for r in data_base
                           if r[0] == name_a and "-S" in r[2]]
        strap_rows_mut = [r for r in data_mut
                          if r[0] == name_a and "-S" in r[2]]
        issued = (bool(mut.get("ok_all"))
                  and not mut.get("infeasible"))
        # Strap BBS rows exist only for issued groups; held groups emit just
        # their HOLD row regardless of the strap list.
        expected_delta = (2 * (len(mut["straps"]) - len(rec_a["straps"]))
                          if issued else 0)
        assert len(strap_rows_mut) - len(strap_rows_base) == expected_delta


# ---------------------------------------------------------------------------
# Task 7.10 — Property 9: idempotent regeneration (Req 6.2)
# ---------------------------------------------------------------------------

@given(st_records(min_size=1, max_size=4))
@settings(max_examples=100, deadline=None)
def test_idempotent_regeneration(records):
    with tempfile.TemporaryDirectory() as td:
        tmp_path = Path(td)
        run1, run2 = tmp_path / "run1", tmp_path / "run2"
        fd.generate_all(records, run1)
        fd.generate_all(records, run2)

        d1, d2 = run1 / "DXF", run2 / "DXF"

        # CSV bytes are identical (no timestamps/handles in CSV).
        csv1 = (d1 / "FOOTING_BBS.csv").read_bytes()
        csv2 = (d2 / "FOOTING_BBS.csv").read_bytes()
        assert csv1 == csv2

        # DXF entity sequences are identical once handles and header
        # timestamps are normalised away (signatures exclude both).
        names1 = sorted(p.name for p in d1.glob("*.dxf"))
        names2 = sorted(p.name for p in d2.glob("*.dxf"))
        assert names1 == names2 and names1
        for name in names1:
            doc1 = ezdxf.readfile(d1 / name)
            doc2 = ezdxf.readfile(d2 / name)
            assert _entity_seq(doc1) == _entity_seq(doc2), \
                f"entity sequence differs for {name}"
