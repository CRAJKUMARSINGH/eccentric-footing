"""Read a floor workbook and expand explicit repeat-floor statements."""
import csv
from io import BytesIO, StringIO
from math import isfinite
import re
from zipfile import BadZipFile, ZipFile

from pdf_drafting import rectangle_nodes


def number(value):
    if isinstance(value, bool):
        raise ValueError("Expected a numeric value.")
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"Expected a number, found {value!r}.") from None
    if not isfinite(result):
        raise ValueError("Use finite numeric values.")
    return result


def node_id(value):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if not re.fullmatch(r"[1-9][0-9]*", str(value).strip()):
        raise ValueError(f"Invalid node ID {value!r}.")
    return str(value).strip()


def read_floor(sheet, metres_per_unit):
    nodes, slabs = {}, {}
    headers = {
        ("node", "x", "y", "z"): "nodes",
        ("node id", "x", "y", "z"): "nodes",
        ("node no.", "x", "y", "z"): "nodes",
        ("joint", "x", "y", "z"): "nodes",
        ("slab", "node1", "node2", "node3", "node4"): "slabs",
        ("slab mark", "node1", "node2", "node3", "node4"): "slabs",
    }
    section = None
    slab_rows = {}
    for row, cells in enumerate(sheet.iter_rows(values_only=True), 1):
        if row > 20000:
            raise ValueError(f"{sheet.title}: use at most 20,000 rows per floor sheet.")
        values = list(cells)
        while values and values[-1] is None:
            values.pop()
        if not values:
            continue
        labels = tuple(str(value).strip().lower() for value in values)
        if labels in headers:
            section = headers[labels]
            continue
        if section is None:
            continue
        try:
            if section == "nodes":
                identifier, x, y, z = values
                identifier = node_id(identifier)
                if identifier in nodes:
                    raise ValueError(f"Duplicate node {identifier}.")
                nodes[identifier] = tuple(number(v) * metres_per_unit for v in (x, y, z))
            else:
                mark, *ids = values
                mark = str(mark).strip() if mark is not None else ""
                if not mark or mark in slabs or len(ids) != 4:
                    raise ValueError("Use a unique slab mark and four node IDs.")
                slabs[mark] = [node_id(value) for value in ids]
                slab_rows[mark] = row
        except ValueError as exc:
            raise ValueError(f"{sheet.title}, row {row}. {exc}") from exc

    if not nodes:
        raise ValueError(f"{sheet.title}: add a Node, X, Y, Z header and node rows.")
    source_elevation = next(iter(nodes.values()))[1]
    if any(abs(y - source_elevation) > .0001 for _, y, _ in nodes.values()):
        raise ValueError(f"{sheet.title}: floor nodes must share the same Y elevation.")
    for mark, ids in slabs.items():
        try:
            ordered = rectangle_nodes([nodes[identifier] for identifier in ids])
            ids_by_point = {(nodes[identifier][0], nodes[identifier][2]): identifier for identifier in ids}
            slabs[mark] = [ids_by_point[point] for point in ordered]
        except KeyError as exc:
            raise ValueError(
                f"{sheet.title}, row {slab_rows[mark]}. Slab {mark} refers to unknown node {exc.args[0]}."
            ) from exc
        except ValueError as exc:
            raise ValueError(f"{sheet.title}, row {slab_rows[mark]}. Slab {mark}. {exc}") from exc
    return nodes, slabs, source_elevation


def prepare_project(upload, data):
    from openpyxl import load_workbook
    from openpyxl.utils.exceptions import InvalidFileException

    name = data.get("name", "").strip()
    brief = data.get("brief", "").strip()
    if not name or not brief:
        raise ValueError("Enter a project name and building brief.")
    sbc = number(data.get("sbc"))
    sbc_unit = data.get("sbc_unit")
    if sbc <= 0 or sbc_unit not in {"kPa", "tf/m2"}:
        raise ValueError("Enter positive net allowable soil bearing capacity and its units.")
    units = {"m": 1., "mm": .001, "ft": .3048}
    workbook_unit = data.get("workbook_unit")
    if workbook_unit not in units:
        raise ValueError("Select the workbook coordinate units.")

    try:
        with ZipFile(BytesIO(upload)) as package:
            if sum(entry.file_size for entry in package.infolist()) > 120 * 1024 * 1024:
                raise ValueError("The workbook expands beyond 120 MiB.")
        workbook = load_workbook(BytesIO(upload), read_only=True, data_only=True, keep_links=False)
    except (BadZipFile, InvalidFileException, KeyError, OSError) as exc:
        raise ValueError("Upload a readable .xlsx workbook.") from exc

    declarations = data.get("floors", "")
    floors, warnings, cache = {}, [], {}
    try:
        for row, fields in enumerate(csv.reader(StringIO(declarations), strict=True), 1):
            if not fields or all(not field.strip() for field in fields):
                continue
            if len(fields) != 3:
                raise ValueError(f"Floor row {row}. Enter name, elevation in metres, worksheet or REPEAT.")
            floor, elevation, sheet = (field.strip() for field in fields)
            if not floor or floor in floors or not sheet:
                raise ValueError(f"Floor row {row}. Enter a unique floor name and a source.")
            elevation = number(elevation)
            if any(abs(elevation - item["elevation_y_m"]) <= .0001 for item in floors.values()):
                raise ValueError(f"Floor row {row}. Floor elevations must be distinct.")
            repeated = sheet.upper() == "REPEAT"
            if not floors:
                if repeated:
                    raise ValueError("The ground row must name an Excel worksheet.")
                ground, ground_sheet = floor, sheet
            if repeated:
                sheet = ground_sheet
            if sheet not in workbook.sheetnames:
                raise ValueError(f"Floor row {row}. Worksheet {sheet!r} was not found.")
            if sheet not in cache:
                cache[sheet] = read_floor(workbook[sheet], units[workbook_unit])
                if not cache[sheet][1]:
                    warnings.append(f"{sheet}: no slab connectivity table. Geometry contains nodes only.")
            nodes, slabs, source_elevation = cache[sheet]
            floors[floor] = {
                "source_sheet": sheet,
                "repeats_floor": ground if repeated else None,
                "source_elevation_y_m": source_elevation,
                "elevation_y_m": elevation,
                "nodes_xyz_m": {node: [x, elevation, z] for node, (x, _, z) in nodes.items()},
                "rectangular_slabs": slabs,
            }
        if not floors:
            raise ValueError("Enter at least the ground floor row.")
    except csv.Error as exc:
        raise ValueError(f"Invalid floor statements: {exc}") from exc
    finally:
        workbook.close()

    return {
        "project": name,
        "brief": brief,
        "status": "draft project geometry for native STRUDS model entry",
        "soil": {"bearing_basis": "net allowable", "input": sbc, "input_unit": sbc_unit,
                 "kn_per_m2": sbc * (9.80665 if sbc_unit == "tf/m2" else 1)},
        "workbook_coordinate_units": workbook_unit,
        "floor_statements": declarations,
        "floors": floors,
        "warnings": warnings,
    }
