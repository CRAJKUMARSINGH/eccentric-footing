"""Identify explicit axis-aligned rectangular DXF outlines for user selection."""
from io import StringIO
from math import isfinite


def rectangle_candidates(data):
    import ezdxf

    try:
        drawing = ezdxf.read(StringIO(data.decode("utf-8-sig", errors="replace")))
    except (ezdxf.DXFError, ValueError) as exc:
        raise ValueError("Choose a readable ASCII DXF.") from exc
    rectangles = []
    for entity in drawing.modelspace().query("LWPOLYLINE POLYLINE"):
        if entity.dxftype() == "LWPOLYLINE":
            if not entity.closed or entity.has_arc:
                continue
            vertices = list(entity.vertices_in_wcs())
        else:
            if not entity.is_closed or not entity.is_2d_polyline or entity.has_arc:
                continue
            elevation = entity.dxf.elevation.z
            vertices = [entity.ocs().to_wcs((point.x, point.y, elevation))
                        for point in entity.points()]
        points = {(vertex.x, vertex.y) for vertex in vertices}
        if not all(isfinite(value) for point in points for value in point):
            continue
        if len(vertices) not in (4, 5) or len(points) != 4:
            continue
        if len(vertices) == 5 and vertices[0] != vertices[-1]:
            continue
        if len({vertex.z for vertex in vertices}) != 1:
            continue
        x, y = (sorted(set(axis)) for axis in zip(*points))
        if len(x) != 2 or len(y) != 2:
            continue
        perimeter = vertices[:4]
        if any(a.x != b.x and a.y != b.y for a, b in zip(perimeter, perimeter[1:] + perimeter[:1])):
            continue
        rectangles.append({"handle": entity.dxf.handle, "layer": entity.dxf.layer,
                           "bounds": [x[0], y[0], x[1], y[1]]})
        if len(rectangles) > 500:
            raise ValueError("Export a smaller DXF with at most 500 rectangular outlines.")
    if len(rectangles) < 2:
        raise ValueError("Supply closed axis-aligned rectangular outlines for the footing and column.")
    return rectangles
