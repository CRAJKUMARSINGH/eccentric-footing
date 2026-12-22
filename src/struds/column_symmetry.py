"""Find column groups with matching grid symmetry, sections and supplied load cases."""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from math import isclose, isfinite

from struds.ir import Column

LOADS = ("p_kn", "mx_knm", "mz_knm")
TRANSFORMS = (
    ("unchanged", 1, 1),
    ("mirror X", -1, 1),
    ("mirror Z", 1, -1),
    ("mirror X and Z", -1, -1),
)


def _read_input(columns, data):
    if not isinstance(data, dict) or data.get("moment_basis") not in ("signed", "magnitudes"):
        raise ValueError("Column load input requires moment_basis of signed or magnitudes")
    if not isinstance(data.get("source"), str) or not data["source"].strip():
        raise ValueError("Column load input requires a source description")
    rows = data.get("columns")
    if not isinstance(rows, dict) or rows.keys() != columns.keys():
        raise ValueError("Column load input must identify every column mark exactly once")
    tolerances = data.get("absolute_tolerances", {})
    if not isinstance(tolerances, dict) or tolerances.keys() - set(LOADS):
        raise ValueError("Use absolute tolerances named p_kn, mx_knm or mz_knm")
    if any(type(v) not in (int, float) or not isfinite(v) or v < 0 for v in tolerances.values()):
        raise ValueError("Absolute tolerances must be finite and nonnegative")
    layout = defaultdict(dict)
    for mark, row in rows.items():
        if (not isinstance(row, dict)
                or any(type(row.get(axis)) is not int for axis in ("x_mm", "z_mm"))):
            raise ValueError(f"{mark}: x_mm and z_mm must be integer grid coordinates")
        if not isinstance(row.get("condition"), str) or not row["condition"].strip():
            raise ValueError(f"{mark}: a structural condition class is required")
        cases = row.get("cases")
        if not isinstance(cases, dict) or not cases:
            raise ValueError(f"{mark}: at least one named load case is required")
        for name, loads in cases.items():
            if not name.strip() or not isinstance(loads, dict) or loads.keys() != set(LOADS):
                raise ValueError(f"{mark}/{name}: expected exactly {', '.join(LOADS)}")
            if any(type(value) not in (int, float) or not isfinite(value)
                   for value in loads.values()):
                raise ValueError(f"{mark}/{name}: demands must be finite numbers")
            if data["moment_basis"] == "magnitudes" and any(loads[key] < 0 for key in LOADS[1:]):
                raise ValueError(f"{mark}/{name}: moment magnitudes must be nonnegative")
        column = columns[mark]
        floor = (column.level_from, column.level_to)
        point = (row["x_mm"], row["z_mm"])
        if point in layout[floor]:
            raise ValueError(f"{mark}: duplicate grid location for level range {floor}")
        layout[floor][point] = mark
    return rows, tolerances, layout


def _matches(first, second, sx, sz, signed, tolerances):
    if first.keys() != second.keys():
        return False
    # Moments are axial vectors. Reflections of the plane X/Z coordinates
    # reverse Mx under a Z reflection, and Mz under an X reflection.
    multipliers = (1, sz, sx) if signed else (1, 1, 1)
    return all(
        isclose(load[key] * factor, second[name][key], rel_tol=0,
                abs_tol=max(1e-9, tolerances.get(key, 0)))
        for name, load in first.items()
        for key, factor in zip(LOADS, multipliers, strict=False)
    )


def group_columns(nodes, data):
    columns = {node.mark: node for node in nodes if isinstance(node, Column)}
    rows, tolerances, layout = _read_input(columns, data)
    signed = data["moment_basis"] == "signed"
    groups, excluded, axes = [], [], []
    for levels, positions in layout.items():
        xs, zs = zip(*positions, strict=False)
        xsum, zsum = min(xs) + max(xs), min(zs) + max(zs)

        def reflect(point, sx, sz, xsum=xsum, zsum=zsum):
            x, z = point
            return x if sx == 1 else xsum - x, z if sz == 1 else zsum - z

        symmetries = [
            (name, sx, sz) for name, sx, sz in TRANSFORMS
            if {reflect(point, sx, sz) for point in positions} == positions.keys()
        ]
        axes.append(dict(levels_mm=levels, center_mm=(xsum/2, zsum/2),
                         valid_transforms=[name for name, _, _ in symmetries]))
        compatible = {}
        point_by_mark = {mark: point for point, mark in positions.items()}
        for a, b in combinations(positions.values(), 2):
            mappings = [(name, sx, sz) for name, sx, sz in symmetries
                        if reflect(point_by_mark[a], sx, sz) == point_by_mark[b]]
            if not mappings:
                continue
            ca, cb = columns[a], columns[b]
            ra, rb = rows[a], rows[b]
            reasons = []
            if (ca.b, ca.d, ca.grade.upper(), ca.steel.upper(), ca.zone) != (
                cb.b, cb.d, cb.grade.upper(), cb.steel.upper(), cb.zone
            ):
                reasons.append("section, grade, steel or zone differs")
            if ra["condition"] != rb["condition"]:
                reasons.append("structural condition class differs")
            load_matches = [
                name for name, sx, sz in mappings
                if _matches(ra["cases"], rb["cases"], sx, sz, signed, tolerances)
            ]
            if not load_matches:
                reasons.append("supplied load cases do not match under the mirror mapping")
            if reasons:
                excluded.append(dict(members=[a, b], reasons=reasons))
            else:
                compatible[frozenset((a, b))] = load_matches

        floor_groups = []
        for mark in positions.values():
            shared = next((group for group in floor_groups if all(
                frozenset((mark, other)) in compatible for other in group
            )), None)
            if shared is None:
                floor_groups.append([mark])
            else:
                shared.append(mark)
        for members in floor_groups:
            governing = {}
            for key in LOADS:
                mark, case, value = max(
                    ((mark, case, demands[key]) for mark in members
                     for case, demands in rows[mark]["cases"].items()),
                    key=lambda item: abs(item[2]),
                )
                governing[key] = dict(member=mark, case=case, value=value)
            groups.append(dict(
                group=f"SCG-{len(groups)+1}", members=members,
                section_mm=(columns[members[0]].b, columns[members[0]].d),
                condition=rows[members[0]]["condition"],
                mirror_matches=[
                    dict(members=[a, b], transforms=compatible[frozenset((a, b))])
                    for a, b in combinations(members, 2)
                ],
                largest_submitted_actions=governing,
            ))
    return dict(source=data["source"], moment_basis=data["moment_basis"],
                absolute_tolerances=tolerances, levels=axes, groups=groups,
                rejected_mirror_pairs=excluded)
