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
        members = read_frame_members(workbook["Members"], floors) if "Members" in workbook.sheetnames else []
        analysis = read_analysis_inputs(workbook, floors)
        properties = read_properties(workbook, floors, members)
        if len(properties["member_sections"]) < len(members):
            warnings.append("Some frame members have no section assignment.")
        if len(properties["slab_thicknesses"]) < sum(len(f["rectangular_slabs"]) for f in floors.values()):
            warnings.append("Some slab elements have no thickness assignment.")
        if not properties["material"]:
            warnings.append("No elastic material properties supplied.")
        if not members:
            warnings.append("No explicit member connections supplied. STAAD export contains only floor geometry.")
    except csv.Error as exc:
        raise ValueError(f"Invalid floor statements: {exc}") from exc
    finally:
        workbook.close()

    missing = []
    slab_count = sum(len(floor["rectangular_slabs"]) for floor in floors.values())
    if not members and not slab_count:
        missing.append("member or slab connectivity")
    if len(properties["member_sections"]) != len(members):
        missing.append("member section assignments")
    if len(properties["slab_thicknesses"]) != slab_count:
        missing.append("slab thickness assignments")
    if not properties["material"]:
        missing.append("elastic material properties")
    if not analysis["supports"]:
        missing.append("supports")
    if not analysis["joint_loads"]:
        missing.append("primary joint loads")
    draft_input = staad_geometry(floors, members, analysis, properties)
    analysis_input = None
    if not missing:
        analysis_input = draft_input.removesuffix("FINISH\n") + (
            "PERFORM ANALYSIS\nPRINT SUPPORT REACTION\nFINISH\n"
        )

    return {
        "project": name,
        "brief": brief,
        "status": "draft project geometry for native STRUDS model entry",
        "soil": {"bearing_basis": "net allowable", "input": sbc, "input_unit": sbc_unit,
                 "kn_per_m2": sbc * (9.80665 if sbc_unit == "tf/m2" else 1)},
        "workbook_coordinate_units": workbook_unit,
        "floor_statements": declarations,
        "floors": floors,
        "frame_members": members,
        "staad_geometry_std": draft_input,
        "staad_analysis_input_std": analysis_input,
        "analysis_input_missing": missing,
        "property_summary": {"member_sections": len(properties["member_sections"]),
                             "slab_thicknesses": len(properties["slab_thicknesses"]),
                             "material_defined": bool(properties["material"])},
        "analysis_inputs": analysis,
        "analysis_ready": False,
        "warnings": warnings,
    }
def read_frame_members(sheet, floors):
    """Read explicitly connected members spanning any two floor-node references."""
    records, marks, connected = [], set(), set()
    rows = sheet.iter_rows(values_only=True)
    header = next(rows, ())
    expected = ("member", "start floor", "start node", "end floor", "end node")
    if tuple(str(cell).strip().lower() for cell in header[:5]) != expected:
        raise ValueError("Members row 1 requires Member, Start Floor, Start Node, End Floor, End Node.")
    for row, cells in enumerate(rows, 2):
        if row > 20000:
            raise ValueError("Members allows up to 20,000 rows.")
        if not any(cell is not None for cell in cells):
            continue
        mark, start_floor, start_node, end_floor, end_node = cells[:5]
        mark = str(mark).strip() if mark is not None else ""
        try:
            first = (str(start_floor).strip(), node_id(start_node))
            last = (str(end_floor).strip(), node_id(end_node))
        except ValueError as exc:
            raise ValueError(f"Members row {row}. {exc}") from exc
        if not mark or mark in marks:
            raise ValueError(f"Members row {row}. Enter a unique member mark.")
        for floor, node in (first, last):
            if floor not in floors or node not in floors[floor]["nodes_xyz_m"]:
                raise ValueError(f"Members row {row}. Unknown floor-node pair {floor!r}, {node}.")
        same_point = floors[first[0]]["nodes_xyz_m"][first[1]] == floors[last[0]]["nodes_xyz_m"][last[1]]
        pair = frozenset((first, last))
        if same_point or pair in connected:
            raise ValueError(f"Members row {row}. Zero-length or duplicate connection.")
        marks.add(mark)
        connected.add(pair)
        records.append({"mark": mark, "start": first, "end": last})
    return records


def analysis_rows(workbook, name, columns):
    if name not in workbook.sheetnames:
        return
    rows = workbook[name].iter_rows(values_only=True)
    header = next(rows, ())
    if tuple(str(cell).strip().lower() for cell in header[:len(columns)]) != columns:
        raise ValueError(f"{name} row 1 requires " + ", ".join(columns) + ".")
    for row, values in enumerate(rows, 2):
        if row > 20000:
            raise ValueError(f"{name} allows up to 20,000 rows.")
        if any(cell is not None for cell in values):
            yield row, values[:len(columns)]


def read_analysis_inputs(workbook, floors):
    def reference(floor, node):
        floor, node = str(floor).strip(), node_id(node)
        if floor not in floors or node not in floors[floor]["nodes_xyz_m"]:
            raise ValueError(f"Unknown floor-node pair {floor!r}, {node}.")
        return floor, node

    supports, loads, combinations = {}, {}, {}
    for row, (floor, node, condition) in analysis_rows(workbook, "Supports", ("floor", "node", "type")):
        try:
            key = reference(floor, node)
            condition = str(condition).strip().upper()
            if condition not in {"PINNED", "FIXED"} or key in supports:
                raise ValueError("Use one FIXED or PINNED support per joint.")
            supports[key] = condition
        except ValueError as exc:
            raise ValueError(f"Supports row {row}. {exc}") from exc
    for row, (case, floor, node, *axes) in analysis_rows(
        workbook, "Joint Loads", ("case", "floor", "node", "fx", "fy", "fz", "mx", "my", "mz")
    ):
        try:
            case = node_id(case)
            key = reference(floor, node)
            components = [0. if value is None else number(value) for value in axes]
            case_loads = loads.setdefault(case, {})
            if key in case_loads or not any(components):
                raise ValueError("Use one nonzero load row per case and joint.")
            case_loads[key] = components
        except ValueError as exc:
            raise ValueError(f"Joint Loads row {row}. {exc}") from exc
    for row, (combination, case, factor) in analysis_rows(
        workbook, "Load Combinations", ("combination", "case", "factor")
    ):
        try:
            combination, case = node_id(combination), node_id(case)
            weights = combinations.setdefault(combination, {})
            coefficient = number(factor)
            if case not in loads or combination in loads or case in weights or not coefficient:
                raise ValueError("Use a new combination ID and a unique existing primary case with nonzero factor.")
            weights[case] = coefficient
        except ValueError as exc:
            raise ValueError(f"Load Combinations row {row}. {exc}") from exc
    return {
        "supports": [{"joint": key, "type": condition} for key, condition in supports.items()],
        "joint_loads": {case: [{"joint": key, "components": components} for key, components in case_loads.items()]
                        for case, case_loads in loads.items()},
        "combinations": combinations,
    }


def read_properties(workbook, floors, members):
    def positive(value):
        parsed = number(value)
        if parsed <= 0:
            raise ValueError("Property values must be positive.")
        return parsed

    marks = {member["mark"] for member in members}
    sections, slabs, material = {}, {}, {}
    for row, (mark, yd, zd) in analysis_rows(workbook, "Member Sections", ("member", "yd mm", "zd mm")):
        mark = str(mark).strip()
        try:
            if mark not in marks or mark in sections:
                raise ValueError(f"Unknown or duplicate member {mark!r}.")
            sections[mark] = (positive(yd) / 1000, positive(zd) / 1000)
        except ValueError as exc:
            raise ValueError(f"Member Sections row {row}. {exc}") from exc
    for row, (floor, slab, thickness) in analysis_rows(
        workbook, "Slab Thicknesses", ("floor", "slab", "thickness mm")
    ):
        key = (str(floor).strip(), str(slab).strip())
        try:
            if key in slabs or key[1] not in floors.get(key[0], {}).get("rectangular_slabs", {}):
                raise ValueError(f"Unknown or duplicate floor-slab pair {key!r}.")
            slabs[key] = positive(thickness) / 1000
        except ValueError as exc:
            raise ValueError(f"Slab Thicknesses row {row}. {exc}") from exc
    for row, (modulus, poisson, density) in analysis_rows(
        workbook, "Material", ("e mpa", "poisson", "density kn/m3")
    ):
        try:
            ratio = number(poisson)
            if material or not -1 < ratio < .5:
                raise ValueError("Use one material row with Poisson ratio between -1 and 0.5.")
            material = {"E": positive(modulus) * 1000, "POISSON": ratio, "DENSITY": positive(density)}
        except ValueError as exc:
            raise ValueError(f"Material row {row}. {exc}") from exc
    return {"member_sections": sections, "slab_thicknesses": slabs, "material": material}


def staad_geometry(floors, members, analysis, properties):
    """Export the workbook geometry without model or loading assumptions."""
    indices = {}
    joints, elements = [], []
    for floor, geometry in floors.items():
        for node, xyz in geometry["nodes_xyz_m"].items():
            identifier = len(joints) + 1
            indices[floor, node] = identifier
            joints.append(f"{identifier} " + " ".join(f"{value:.12g}" for value in xyz))
        elements.extend(((floor, mark), [indices[floor, node] for node in slab_nodes])
                        for mark, slab_nodes in geometry["rectangular_slabs"].items())
    result = ["STAAD SPACE", "* DRAFT INPUT: verify properties, restraint, and loading before analysis.",
              "UNIT METER KNS", "JOINT COORDINATES", *joints]
    if members:
        result.extend(["MEMBER INCIDENCES", *(
            f"{index} {indices[member['start']]} {indices[member['end']]}"
            for index, member in enumerate(members, 1)
        )])
    if elements:
        result.extend(["ELEMENT INCIDENCES SHELL", *(
            f"{index} " + " ".join(map(str, nodes))
            for index, (_, nodes) in enumerate(elements, len(members) + 1)
        )])
    sections = properties["member_sections"]
    if sections:
        result.append("MEMBER PROPERTY")
        for index, member in enumerate(members, 1):
            if member["mark"] in sections:
                yd, zd = sections[member["mark"]]
                result.append(f"{index} PRIS YD {yd:.12g} ZD {zd:.12g}")
    thicknesses = properties["slab_thicknesses"]
    if thicknesses:
        result.append("ELEMENT PROPERTY")
        for index, (key, _) in enumerate(elements, len(members) + 1):
            if key in thicknesses:
                result.append(f"{index} THICKNESS {thicknesses[key]:.12g}")
    material = properties["material"]
    if material:
        result.append("CONSTANTS")
        result.extend(f"{name} {value:.12g} ALL" for name, value in material.items())
    if analysis["supports"]:
        result.append("SUPPORTS")
        result.extend(f"{indices[item['joint']]} {item['type']}" for item in analysis["supports"])
    for case, rows in analysis["joint_loads"].items():
        result.extend([f"LOAD {case} TITLE CASE {case}", "JOINT LOAD"])
        for row in rows:
            pairs = zip(("FX", "FY", "FZ", "MX", "MY", "MZ"), row["components"])
            components = " ".join(f"{axis} {value:.12g}" for axis, value in pairs if value)
            result.append(f"{indices[row['joint']]} {components}")
    for combination, weights in analysis["combinations"].items():
        result.append(f"LOAD COMBINATION {combination}")
        pairs = [f"{case} {factor:.12g}" for case, factor in weights.items()]
        while pairs:
            result.append(" ".join(pairs[:4]))
            pairs = pairs[4:]
    return "\n".join([*result, "FINISH", ""])
