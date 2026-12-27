"""Bridge checked RAJAT VILLA design records to the supplemental A4 drafter."""
import json
import os
from pathlib import Path

import footing_drafting as fd
import project_basis as basis


def geometry(records, revision="WORKING"):
    result = []
    for source in records:
        mark = source["name"]
        if mark not in basis.FG_POSITION:
            raise ValueError(f"Unknown footing {mark}")
        if not basis.is_boundary(mark):
            if source.get("xp") or source.get("yp"):
                raise ValueError(f"{mark} contradicts the interior classification.")
            continue
        if source.get("infeasible") or not source.get("ok_all"):
            raise ValueError(f"{mark} held. Resolve design checks before generating this set.")
        r = fd._adapt_record(source)
        if r["pos"] != basis.FG_POSITION[mark]:
            raise ValueError(f"{mark} role differs from project basis.")
        pad = fd.pad_geometry(r)
        x0, y0, x1, y1 = fd.column_outline_mm(r)
        sides = fd._boundary_sides(*fd.grid_node(mark), r["pos"])
        if len(sides) != (2 if r["pos"] == "corner" else 1):
            raise ValueError(f"{mark} grid does not match constrained faces.")
        def mesh(axis):
            key = "bars_" + axis
            dia, count, pitch = fd._bar_spec(r[key], mark, key)
            if min(dia, count, pitch) <= 0:
                raise ValueError(f"Invalid {mark} {axis} reinforcement.")
            return dict(count=count, diameter=dia, pitch=pitch)
        result.append(dict(
            # Sheet header title, not a filesystem path: keep it short so the
            # packaged footing_views.validate() (1-24 printable ASCII) accepts it.
            # The full data provenance lives in the HTML/CSV deliverables.
            project="RAJAT-VILLA", revision=revision, mark=mark, profile="flat",
            length=round(pad.x1-pad.x0, 3), width=round(pad.y1-pad.y0, 3),
            depth=round(r["D"]*1000, 3), column_x=round(x1-x0, 3), column_y=round(y1-y0, 3),
            left=round(x0-pad.x0, 3), front=round(y0-pad.y0, 3), cover=basis.COVER_MM,
            mesh_x=mesh("x"), mesh_y=mesh("y"),
            links=", ".join(s["target"] for s in r["straps"]),
        ))
    if {r["mark"] for r in result} != {m for m in basis.FG_POSITION if basis.is_boundary(m)}:
        raise ValueError("Incomplete set of boundary footings.")
    return result


def current():
    from scripts import generate_edge_footing_designs as g
    records = [g.design_pad(*row, g.STRAPS.get(row[0], [])) for row in [*g.FOOTINGS, g.FG2]]
    held = {s["source"] for s in g.checked_strap_rows(records) if not s["ok_all"] or s.get("over")}
    for r in records:
        if r["name"] in held:
            r["ok_all"] = False
    return geometry(records)


def save(records, directory):
    from struds.web.footing_views import render
    output = Path(directory)
    output.mkdir(parents=True, exist_ok=True)
    pdf = render(records)
    for filename, data in (("ECCENTRIC-A4.pdf", pdf),
                           ("ECCENTRIC-A4.json", json.dumps(records, indent=2).encode())):
        path = output / filename
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_bytes(data)
        os.replace(temp, path)
    return output / "ECCENTRIC-A4.pdf"

