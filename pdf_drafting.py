"""Draft review geometry from architectural PDFs and raster drawings."""
from base64 import b64encode
from hashlib import sha256
from io import StringIO
from math import atan2, dist, isclose, isfinite
import re
from statistics import mean


def drawing_format(data):
    if data.startswith(b"%PDF-"):
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    raise ValueError("Choose a PDF, PNG or JPEG drawing.")


def draft(upload, page_number, instructions, export=False, *, handoff=False):
    import pymupdf

    source_digest = sha256(upload).hexdigest() if handoff else None
    kind = drawing_format(upload)
    if kind != "pdf":
        with pymupdf.open(stream=upload, filetype=kind) as image:
            upload = image.convert_to_pdf()
    with pymupdf.open(stream=upload, filetype="pdf") as document:
        if not 1 <= page_number <= len(document):
            raise ValueError(f"Choose a page from 1 to {len(document)}.")
        page = document[page_number - 1]
        bounds = page.rect
        paths = page.get_drawings()

        def point(token):
            x, y = map(float, token.split(","))
            if not (0 <= x <= bounds.width and 0 <= y <= bounds.height):
                raise ValueError("Point lies outside the PDF page.")
            return x, y

        crop = bounds
        color = (1., 0., 0.)
        scale = None
        tolerance = 1.
        nodes = {}
        node_origin = (0., 0.)
        edits = []
        for number, raw in enumerate(instructions.removeprefix("\ufeff").splitlines(), 1):
            fields = raw.partition("#")[0].split()
            if not fields:
                continue
            verb, *args = fields
            try:
                match verb.upper(), args:
                    case "CROP", [first, last]:
                        crop = pymupdf.Rect(point(first), point(last)).normalize()
                        if crop.is_empty:
                            raise ValueError("Crop needs two opposite corners.")
                    case "COLOR", [hex_color] if re.fullmatch(r"[0-9a-fA-F]{6}", hex_color):
                        color = tuple(int(hex_color[i:i + 2], 16) / 255 for i in (0, 2, 4))
                    case "SCALE", [first, last, mm]:
                        span = dist(point(first), point(last))
                        length = float(mm)
                        if not (span > 0 and isfinite(length) and length > 0):
                            raise ValueError("Scale requires distinct points and a positive length in mm.")
                        scale = length / span
                        if not isfinite(scale):
                            raise ValueError("Scale exceeds the numeric range.")
                    case "NODE", [node, *coordinates] if len(coordinates) == 3:
                        if not re.fullmatch(r"[1-9][0-9]*", node):
                            raise ValueError("NODE needs a positive integer ID.")
                        xyz = tuple(map(float, coordinates))
                        if not all(isfinite(value) for value in xyz):
                            raise ValueError("NODE coordinates must be finite numbers in metres.")
                        if node in nodes:
                            raise ValueError(f"Duplicate NODE {node}.")
                        nodes[node] = xyz
                    case "NODEORIGIN", [x, z]:
                        node_origin = (float(x), float(z))
                        if not all(isfinite(value) for value in node_origin):
                            raise ValueError("NODEORIGIN needs finite X and Z values in metres.")
                    case "ALIGN", [points]:
                        tolerance = float(points)
                        if not 0 <= tolerance <= 100:
                            raise ValueError("ALIGN requires 0 to 100 PDF points.")
                    case _:
                        edits.append((number, verb.upper(), args))
            except ValueError as exc:
                raise ValueError(f"Line {number}. {exc}") from exc

        rectangles = {}
        for path in paths:
            stroke = path["color"]
            if not stroke or len(stroke) != 3 or dist(stroke, color) > .02:
                continue
            for item in path["items"]:
                if item[0] == "re":
                    shape = item[1]
                elif item[0] == "qu":
                    shape = item[1].rect
                    corners = list(item[1])
                    if any(abs(a.x - b.x) > .1 and abs(a.y - b.y) > .1
                           for a, b in ((corners[0], corners[1]), (corners[0], corners[2]),
                                        (corners[1], corners[3]), (corners[2], corners[3]))):
                        continue
                else:
                    continue
                rect = shape * page.rotation_matrix
                if min(rect.width, rect.height) < 3 or not crop.contains(rect):
                    continue
                key = tuple(round(v, 1) for v in rect)
                rectangles[key] = rect

        columns = {}
        for index, key in enumerate(sorted(rectangles, key=lambda r: (r[1], r[0])), 1):
            x0, y0, x1, y1 = rectangles[key]
            columns[f"C{index}"] = ((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0)
        outlines = {}
        slab_elevations = {}
        for number, verb, args in edits:
            try:
                match verb, args:
                    case "DROP", [mark]:
                        if mark in columns:
                            del columns[mark]
                        else:
                            del outlines[mark]
                            slab_elevations.pop(mark, None)
                    case "RECTSLAB", [mark, *ids] if len(ids) == 4:
                        if mark in columns or not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,19}", mark):
                            raise ValueError("Use a short slab mark distinct from column marks.")
                        if scale is None:
                            raise ValueError("Calibrate the drawing with SCALE before adding node slabs.")
                        missing = next((node for node in ids if node not in nodes), None)
                        if missing is not None:
                            raise ValueError(f"Unknown node {missing}.")
                        corners = rectangle_nodes([nodes[node] for node in ids])
                        vertices = [
                            (crop.x0 + (x - node_origin[0]) * 1000 / scale,
                             crop.y1 - (z - node_origin[1]) * 1000 / scale)
                            for x, z in corners
                        ]
                        if not all(crop.contains(pymupdf.Point(x, y)) for x, y in vertices):
                            raise ValueError("Slab falls outside the drawing area. Check CROP, SCALE and NODEORIGIN.")
                        outlines[mark] = ("SLAB", vertices)
                        slab_elevations[mark] = nodes[ids[0]][1]
                    case "COLUMN", [mark, first, last] if re.fullmatch(r"C[0-9]+", mark):
                        x0, y0 = point(first)
                        x1, y1 = point(last)
                        if x0 == x1 or y0 == y1:
                            raise ValueError("COLUMN needs two opposite corners.")
                        columns[mark] = ((x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0), abs(y1 - y0))
                    case "MOVE", [mark, target]:
                        columns[mark] = (*point(target), *columns[mark][2:])
                    case "ADD", [mark, target, width, height] if re.fullmatch(r"C[0-9]+", mark):
                        w, h = float(width), float(height)
                        if mark in columns or not (0 < w <= bounds.width and 0 < h <= bounds.height):
                            raise ValueError("ADD needs an unused mark and positive PDF-point sizes.")
                        columns[mark] = (*point(target), w, h)
                    case ("SLAB" | "OPENING" | "AXIS"), [mark, *vertices] if (
                        len(vertices) == 2 if verb == "AXIS" else len(vertices) >= 3
                    ):
                        if mark in columns or not re.fullmatch(r"[A-Z][A-Z0-9_-]{0,19}", mark):
                            raise ValueError("Use a short uppercase outline mark.")
                        vertices = [point(vertex) for vertex in vertices]
                        if len(set(vertices)) != len(vertices):
                            raise ValueError("Enter distinct drawing points.")
                        outlines[mark] = (verb, vertices)
                        slab_elevations.pop(mark, None)
                    case _:
                        raise ValueError(f"Invalid drafting statement {verb}.")
            except (KeyError, ValueError) as exc:
                raise ValueError(f"Line {number}. {exc}") from exc

        elevations = list(slab_elevations.values())
        if elevations and max(elevations) - min(elevations) > .0001:
            raise ValueError("This draft covers one floor. Export slabs at different Y elevations separately.")
        axes = column_axes(columns, tolerance)
        if export or handoff:
            if scale is None:
                raise ValueError("Enter SCALE with a verified dimension before exporting DXF.")
            if not columns and not outlines:
                raise ValueError("There is no draft geometry to export.")
            if export:
                return drawing_dxf(crop, columns, axes, outlines, scale)
            result = geometry_handoff(
                crop, columns, axes, outlines, scale, page_number, instructions,
                node_origin, elevations[0] if elevations else None,
            )
            result["provenance"].update({"format": kind, "sha256": source_digest,
                                         "review_state": "requires review"})
            return result

        zoom = min(1, 1400 / max(bounds.width, bounds.height))
        raster = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), annots=False)
        return {
            "width": bounds.width, "height": bounds.height, "pages": len(document),
            "source": b64encode(raster.tobytes("png")).decode("ascii"),
            "columns": columns, "axes": axes, "outlines": outlines, "scale": scale,
            "vector": bool(paths),
        }


def rectangle_nodes(nodes):
    if any(abs(node[1] - nodes[0][1]) > 0.0001 for node in nodes):
        raise ValueError("Slab nodes must share the same Y elevation.")
    corners = [(x, z) for x, _, z in nodes]
    if len(set(corners)) != 4:
        raise ValueError("Select four distinct slab corners.")
    cx, cz = (mean(values) for values in zip(*corners))
    corners.sort(key=lambda p: atan2(p[1] - cz, p[0] - cx))
    edges = [(b[0] - a[0], b[1] - a[1])
             for a, b in zip(corners, corners[1:] + corners[:1])]
    lengths = [dist((0, 0), edge) for edge in edges]
    pairs = zip(edges, edges[1:] + edges[:1], lengths, lengths[1:] + lengths[:1])
    if (min(lengths) <= .0001
            or not all(isclose(lengths[i], lengths[i + 2], rel_tol=1e-4, abs_tol=.0001)
                       for i in range(2))
            or any(abs(a[0] * b[0] + a[1] * b[1]) > 1e-4 * la * lb
                   for a, b, la, lb in pairs)):
        raise ValueError("The four nodes do not form a rectangle in X–Z.")
    return corners


def column_axes(columns, tolerance):
    axes = []
    for dim in (0, 1):
        groups = []
        for column in sorted(columns.values(), key=lambda c: c[dim]):
            if not groups or column[dim] - groups[-1][0][dim] > tolerance:
                groups.append([])
            groups[-1].append(column)
        for group in groups:
            spans = [column[1 - dim] for column in group]
            if min(spans) == max(spans):
                continue
            coordinate = mean(column[dim] for column in group)
            if dim == 0:
                axes.append(((coordinate, min(spans)), (coordinate, max(spans))))
            else:
                axes.append(((min(spans), coordinate), (max(spans), coordinate)))
    return axes


def geometry_handoff(crop, columns, axes, outlines, scale, page, instructions, origin, elevation):
    metres_per_point = scale / 1000

    def xz(point):
        return [round(origin[0] + (point[0] - crop.x0) * metres_per_point, 6),
                round(origin[1] + (crop.y1 - point[1]) * metres_per_point, 6)]

    column_rows = []
    for mark, (x, y, width, height) in columns.items():
        plan_x, plan_z = xz((x, y))
        column_rows.append({
            "mark": mark,
            "x_mm": round(plan_x * 1000),
            "y_mm": round(plan_z * 1000),
            "b_mm": round(width * scale),
            "l_mm": round(height * scale),
        })

    centre_lines = [[xz(point) for point in axis] for axis in axes]
    return {
        "status": "draft geometry for review and native model entry",
        "review_state": "HOLD",
        "applied": False,
        "units": "m",
        "coordinate_order": ["X", "Z"],
        "elevation_y": elevation,
        "origin_xz": origin,
        "source_page": page,
        "scale_mm_per_point": round(scale, 6),
        "column_candidates": {mark: xz(column[:2]) for mark, column in columns.items()},
        # The packaged DXF/JSON importer uses y_mm for the second plan axis (Z).
        "columns": column_rows,
        "centre_lines": centre_lines,
        "inferred_centre_lines": centre_lines,
        "marked_geometry": {
            mark: {"kind": kind, "points_xz": [xz(point) for point in vertices]}
            for mark, (kind, vertices) in outlines.items()
        },
        "drafting_statements": instructions,
        "provenance": {
            "source": "pdf_drafting.geometry_handoff",
            "page": page,
            "coordinate_order": ["X", "Z"],
            "elevation_y": elevation,
            "scale_mm_per_point": round(scale, 6),
            "instructions": instructions,
        },
    }


def drawing_dxf(crop, columns, axes, outlines, scale):
    import ezdxf
    from ezdxf import units

    document = ezdxf.new()
    document.units = units.MM
    model = document.modelspace()
    for name, color in (("CENTRE_LINES", 4), ("COLUMN_CANDIDATES", 1),
                        ("SLAB", 3), ("OPENING", 6), ("DRAFT_NOTES", 7)):
        document.layers.new(name, dxfattribs={"color": color})

    def xy(point):
        return (point[0] - crop.x0) * scale, (crop.y1 - point[1]) * scale

    for start, end in axes:
        model.add_line(xy(start), xy(end), dxfattribs={"layer": "CENTRE_LINES"})
    for mark, (x, y, w, h) in columns.items():
        corners = [(x-w/2, y-h/2), (x+w/2, y-h/2), (x+w/2, y+h/2), (x-w/2, y+h/2)]
        model.add_lwpolyline([xy(p) for p in corners], close=True,
                             dxfattribs={"layer": "COLUMN_CANDIDATES"})
        model.add_text(mark, height=100, dxfattribs={"insert": xy((x, y)), "layer": "DRAFT_NOTES"})
    for mark, (layer, vertices) in outlines.items():
        points = [xy(point) for point in vertices]
        if layer == "AXIS":
            model.add_line(*points, dxfattribs={"layer": "CENTRE_LINES"})
        else:
            model.add_lwpolyline(points, close=True, dxfattribs={"layer": layer})
        model.add_text(mark, height=100, dxfattribs={"insert": points[0], "layer": "DRAFT_NOTES"})
    model.add_text("PDF DERIVED DRAFT - REVIEW REQUIRED", height=120,
                   dxfattribs={"insert": (0, -250), "layer": "DRAFT_NOTES"})
    buffer = StringIO()
    document.write(buffer)
    return buffer.getvalue().encode("ascii")
