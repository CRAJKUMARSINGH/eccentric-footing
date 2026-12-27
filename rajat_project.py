"""Read-only RAJAT VILLA grid and issue checks."""
import argparse
import json
import os
import re
from pathlib import Path

from tools.project_paths import project_root

PROJECT = project_root()
FIXED_MODEL = PROJECT / "RAJAT_FIXED.std"
BASIS = PROJECT / "project_basis.json"
REFERENCE_GRID = {
    1: (0, 0), 2: (1, 0), 3: (2, 0),
    4: (0, 1), 5: (2, 1), 6: (0, 2), 7: (2, 2),
    8: (0, 3), 9: (1, 3), 10: (2, 3),
}
ISSUE_HOLD = False
# Construction issue HOLD — RELEASED 2026-12-11 on the user's instruction.
# Basis for release: surveyed plot-line offsets are not required (grid = plot
# lines, zero offset) and FG2/FG9 are interior concentric flat pads. Set this to
# a non-empty string to re-impose the hold; that string is what the callers
# (/generate/*, run_struds_pipeline.py) report while held.


def hold_reason():
    """Reason string while construction output is held, else None.

    Precedence: STRUDS_ISSUE_HOLD env (empty string releases), then the
    "issue_hold" key in project_basis.json, then the ISSUE_HOLD constant,
    then released.
    """
    if "STRUDS_ISSUE_HOLD" in os.environ:
        return os.environ["STRUDS_ISSUE_HOLD"] or None
    try:
        value = json.loads(BASIS.read_text(encoding="utf-8")).get("issue_hold")
    except (OSError, ValueError):
        value = None
    if value in (None, False, ""):
        return ISSUE_HOLD or None
    return value if isinstance(value, str) else "held"


def is_held():
    return hold_reason() is not None


def load_basis():
    return json.loads((PROJECT / "project_basis.json").read_text(encoding="utf-8-sig"))


def read_supports(model):
    source = Path(model).read_text(encoding="utf-8-sig")
    joint_section = re.search(
        r"^\s*JOINT COORDINATES\s*\n(.*?)^\s*MEMBER INCIDENCES\b", source, re.M | re.S
    )
    support_section = re.search(
        r"^\s*SUPPORTS[ \t]*\n(.*?)^\s*LOAD\s+\d+", source, re.M | re.S
    )
    if not joint_section or not support_section:
        raise ValueError("Expected joint coordinates and supports in the STAAD export")

    joints = {}
    for row in re.split(r"[;\n]", joint_section[1]):
        fields = row.split()
        if len(fields) == 4:
            node, x, y, z = fields
            node = int(node)
            if node in joints:
                raise ValueError(f"Duplicate STAAD joint {node}")
            joints[node] = (float(x), float(y), float(z))

    supported = set()
    for row in support_section[1].splitlines():
        if not row.strip():
            continue
        match = re.fullmatch(r"\s*(\d+)(?:\s+TO\s+(\d+))?\s+FIXED\s*", row)
        if not match:
            raise ValueError(f"Unexpected support record: {row.strip()}")
        first = int(match[1])
        last = int(match[2] or first)
        if not 1 <= first <= last <= len(REFERENCE_GRID):
            raise ValueError(f"Support range outside the reference grid: {row.strip()}")
        supported.update(range(first, last + 1))
    if supported != REFERENCE_GRID.keys() or not supported <= joints.keys():
        raise ValueError("STAAD supports differ from the ten supports in the reference drawing")
    return {node: joints[node] for node in supported}


def _set_project(path):
    """Rebind the project paths after ``--project`` is parsed."""
    global PROJECT, BASIS, FIXED_MODEL
    PROJECT = Path(path).expanduser().resolve()
    BASIS = PROJECT / "project_basis.json"
    FIXED_MODEL = PROJECT / "RAJAT_FIXED.std"


def project_review(model=None):
    model = Path(model) if model else FIXED_MODEL
    basis = load_basis()
    supports = read_supports(model)
    x0, _, z0 = supports[1]
    nodes = []
    for node, (col, row) in REFERENCE_GRID.items():
        x, y, z = supports[node]
        x_mm, depth_mm = round((x - x0) * 1000), round((z0 - z) * 1000)
        if abs(y) > 0.001 or (x_mm, depth_mm) != (3810 * col, 4060 * row):
            raise ValueError(f"Node {node} differs from the binder grid")
        # Only the X extremes (left/right plot walls) and the FRONT grid line
        # are plot boundaries; the REAR grid line sits inside the rear set-back
        # (the plot is 2,820 mm longer than the grid), so a rear-row column is
        # an edge footing — its pad crosses the side grid line and the column
        # sits at the pad edge — not a corner (corrected 2026-12-22).
        sides = [name for value, target, name in (
            (col, 0, "Left"), (col, 2, "Right"),
            (row, 0, "Front"),
        ) if value == target]
        nodes.append({
            "node": node, "column": f"C{node}", "footing": f"FG{node}",
            "x_mm": x_mm, "from_front_mm": depth_mm,
            "position": "Corner" if len(sides) == 2 else "Edge",
            "grid_sides": sides,
        })
    grid = [max(node["x_mm"] for node in nodes), max(node["from_front_mm"] for node in nodes)]
    return {
        **basis,
        "model": Path(model).name,
        "grid_mm": grid,
        "plot_minus_grid_mm": [plot - span for plot, span in zip(basis["plot_mm"], grid)],
        "nodes": nodes,
        "reference_pads_deeper_than_founding_level": [
            f"FG{i}" for i, depth in enumerate(basis["reference"]["pad_depths_mm"], 1)
            if depth > basis["founding_depth_mm"]
        ],
        "issue_hold": hold_reason() or ISSUE_HOLD,
    }


def column_group_review(model=None):
    """Screen base-column groups by plan reflection, section and reported loads."""
    from collections import defaultdict

    from parse_footings import DEFAULT_REPORT, parse_report

    model = Path(model) if model else FIXED_MODEL
    project = project_review(model)
    reports = parse_report(DEFAULT_REPORT)
    width, length = project["grid_mm"]
    positions = {(n["x_mm"], n["from_front_mm"]) for n in project["nodes"]}
    reflections = []
    if {(width - x, z) for x, z in positions} == positions:
        reflections.append("x")
    if {(x, length - z) for x, z in positions} == positions:
        reflections.append("z")

    orbits = defaultdict(list)
    for node in project["nodes"]:
        x, z = node["x_mm"], node["from_front_mm"]
        orbit = (min(x, width - x) if "x" in reflections else x,
                 min(z, length - z) if "z" in reflections else z)
        orbits[orbit].append(node)

    fields = ("col_size", "Pw", "P_factored", "WMx", "WMy")
    groups = []
    for orbit in orbits.values():
        partitions = defaultdict(list)
        for node in orbit:
            row = reports.get(node["footing"], {})
            signature = tuple(row.get(field, "N/A") for field in fields)
            if "N/A" in signature:
                raise ValueError(f"Incomplete STRUDS column figures for {node['column']}")
            partitions[signature].append(node["column"])
        for signature, members in partitions.items():
            comparisons = [
                {"columns": peers, "differ_on": [field for field, a, b in zip(fields, signature, other) if a != b]}
                for other, peers in partitions.items() if other != signature
            ]
            groups.append({
                "columns": members,
                "reported_values": dict(zip(fields, signature)),
                "symmetry_peers_with_differences": comparisons,
            })
    return {
        "geometry_source": project["model"],
        "load_source": DEFAULT_REPORT.name,
        "reflection_axes": reflections,
        "basis": "Exact matches at report precision. Axial loads in kN and working moments in kNm.",
        "scope": "Base-column candidates only. Signed load combinations and common reinforcement checks are required for design grouping.",
        "groups": groups,
    }



def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--project", type=Path,
                     help="project data folder (default: STRUDS_PROJECT env or RAJAT VILLA)")
    cli.add_argument("--model", type=Path, default=None)
    cli.add_argument("--column-groups", action="store_true", help="review base-column groups by symmetry and reported loads")
    args = cli.parse_args()
    if args.project:
        _set_project(args.project)
    try:
        review = column_group_review if args.column_groups else project_review
        print(json.dumps(review(args.model), indent=2))
    except (OSError, ValueError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
