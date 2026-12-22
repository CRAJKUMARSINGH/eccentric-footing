"""Read-only multistorey beam screening. No section assignment or solver writes."""
import re
from collections import defaultdict
from hashlib import sha256
from importlib import import_module
from math import isfinite

ACTIONS = ("N", "Vy", "Vz", "T", "My", "Mz")
CONTEXT = ("support", "continuity", "material", "detailing", "role", "load_path")
#: Fields that can define a bucket. ``plan`` is the strict stacked key (same
#: directed grid segment); ``orientation`` and ``span`` group parallel beams
#: at different plan positions, so identical parallel beams at different
#: storeys with near-identical loading share one instruction.
MATCH_KEYS = ("plan", "orientation", "span", "section", "shape", "context")
#: Default groups parallel beams across storeys; ``plan`` stays available for
#: the stricter stacked-only screen.
DEFAULT_MATCH = ("orientation", "span", "section", "shape", "context")
STOREY_RULES = ("distinct", "any")


def _number(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("Expected finite numeric data")
    return value


def _loads(text):
    """Preserve case, direction, positions and multiplicity of direct member loads."""
    active = False
    case = None
    loads = defaultdict(list)
    cases = set()
    for raw in text.splitlines():
        line = raw.strip().upper()
        if not line or line.startswith("*"):
            continue
        if re.match(r"LOAD\s+\d+", line):
            case = line.split()[1]
            cases.add(case)
            active = False
        elif line == "MEMBER LOAD":
            active = True
        elif active and line[0].isdigit():
            parts = line.split()
            if (not case or len(parts) < 3 or not parts[0].isdigit()
                    or len(parts) not in {"UNI": (4, 6), "TRAP": (7,)}.get(parts[1], ())):
                raise ValueError("Unsupported member load. Review the deck before grouping")
            values = [_number(float(x)) for x in parts[3:]]
            # A whole-span UNI has one intensity and no start/end positions.
            # Keep it distinct from partial loads and retain repeated entries.
            n = 1 if parts[1] == "UNI" else 2
            shape = (case, parts[1], parts[2], *(round(x, 5) for x in values[n:]))
            loads[int(parts[0])].append((shape, tuple(values[:n])))
        else:
            active = False
    return cases, loads


def _similar(a, b, tolerance):
    if len(a) != len(b):
        return False
    return all(abs(x-y) <= tolerance * max(abs(x), abs(y)) + 1e-10
               for x, y in zip(a, b, strict=True))


def _axis(a, b):
    """Dominant plan axis and its sense, so parallel beams share a bucket."""
    dx, dz = b[0] - a[0], b[2] - a[2]
    if abs(dx) >= abs(dz):
        return ("X", 1 if dx >= 0 else -1)
    return ("Z", 1 if dz >= 0 else -1)


def _storeys_ok(a, b, rule):
    """``distinct`` requires one member per elevation; ``any`` does not."""
    return a[1] != b[1] if rule == "distinct" else True


def _instruction(payload):
    """Resolve the grouping instruction from the request.

    ``match`` selects the fields that must be equal for members to share a
    bucket; ``storey`` requires one member per elevation. The default groups
    parallel beams (orientation + span + section + shape + context) so
    identical parallel beams at different storeys share one instruction; pass
    ``plan`` in ``match`` for the stricter stacked-only screen.
    """
    raw = payload.get("criteria", {})
    if not isinstance(raw, dict):
        raise ValueError("Criteria must be an object")
    unknown = set(raw) - {"match", "storey"}
    if unknown:
        raise ValueError("Unknown criteria field(s): " + ", ".join(sorted(unknown)))
    match = raw.get("match", list(DEFAULT_MATCH))
    if (not isinstance(match, list) or not match or any(k not in MATCH_KEYS for k in match)
            or len(set(match)) != len(match)):
        raise ValueError("Criteria match must be distinct fields from "
                         + ", ".join(MATCH_KEYS))
    storey = raw.get("storey", "distinct")
    if storey not in STOREY_RULES:
        raise ValueError("Criteria storey must be " + " or ".join(STOREY_RULES))
    return tuple(match), storey


def _actions(record, combinations, stations):
    if not isinstance(record, dict) or record.get("regular") is not True:
        raise ValueError("Missing regular-beam confirmation or special beam")
    context = tuple(record.get(k) for k in CONTEXT)
    if not all(isinstance(x, str) and x.strip() for x in context):
        raise ValueError("Missing support, continuity, material, detailing, role or load path")
    data = record.get("actions")
    if not isinstance(data, dict) or set(data) != set(combinations):
        raise ValueError("Incomplete combination envelope")
    vector = []
    for case in combinations:
        rows = data[case]
        if not isinstance(rows, list) or len(rows) != len(stations):
            raise ValueError("Incomplete station coverage")
        for row in rows:
            if not isinstance(row, list) or len(row) != len(ACTIONS):
                raise ValueError("Expected [N,Vy,Vz,T,My,Mz] at each station")
            vector.extend(_number(v) for v in row)
    return context, tuple(vector)


def screen(path, request=None):
    payload = {} if request is None else request
    if not isinstance(payload, dict):
        raise ValueError("Expected an object")
    tolerance = _number(payload.get("tolerance_percent", 5)) / 100
    if not 0 <= tolerance <= .1:
        raise ValueError("Screening tolerance must be 0 to 10 percent")
    match, storey = _instruction(payload)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    deck = import_module("design-projects.rajat-villa.jinalaya.deck_gate").parse(path)
    if deck.issues or deck.unit != "UNIT METER KNS" or raw != path.read_bytes():
        raise ValueError("Review deck parsing, units or concurrent edits")
    text = raw.decode("ascii", errors="replace")
    cases, loads = _loads(text)
    if not deck.supports or not set(deck.supports).issubset(deck.joints):
        raise ValueError("Unresolved support grid. Verify the building model before grouping.")
    supports = [deck.joints[j] for j in deck.supports]
    bounds = [(min(p[i] for p in supports), max(p[i] for p in supports)) for i in (0, 2)]
    projections = []
    verified_input = request is not None
    if verified_input:
        combinations = payload.get("combinations")
        stations = payload.get("stations")
        records = payload.get("members")
        if payload.get("model_sha256") != digest:
            raise ValueError("Model revision mismatch")
        if (not isinstance(combinations, list) or not combinations or
                not all(isinstance(k, str) and k.strip() for k in combinations)
                or len(set(combinations)) != len(combinations)
                or not isinstance(records, dict)):
            raise ValueError("Provide distinct combination IDs and member records")
        if (not isinstance(stations, list) or len(stations) < 3
                or any(not 0 <= _number(x) <= 1 for x in stations)
                or stations != sorted(set(stations)) or stations[0] != 0 or stations[-1] != 1):
            raise ValueError("Provide increasing normalized stations including 0 and 1")
        if set(records) - {str(i) for i in deck.design_beams}:
            raise ValueError("Unknown member ID")
    buckets = defaultdict(list)
    excluded = []
    for mid in sorted(deck.design_beams):
        try:
            a, b = (deck.joints[j] for j in deck.members[mid])
            if a[1] != b[1] or a == b or mid in deck.design_cols:
                raise ValueError("Not a distinct horizontal beam")
            # Directed plan endpoints keep sign and station conventions aligned.
            plan = tuple(round(v * 1000) for v in (a[0], a[2], b[0], b[2]))
            if any(not lo - .0005 <= point[i] <= hi + .0005
                   for point in (a, b) for i, (lo, hi) in zip((0, 2), bounds, strict=False)):
                projections.append(mid)
                excluded.append(dict(member=mid, elevation_mm=round(a[1]*1000),
                                     plan_xz_mm=list(plan), reason="Outside support bounds. "
                                     "Review projection, load path and anchorage separately."))
                continue
            section = deck.props.get(mid)
            if not section or not all(x and x > 0 for x in section):
                raise ValueError("Section missing")
            profile = sorted(loads[mid])
            if not cases or {k[0] for k, _ in profile} != cases:
                raise ValueError("Missing direct load case")
            context, actions = (), ()
            if verified_input:
                context, actions = _actions(records.get(str(mid)), combinations, stations)
            shape = tuple(k for k, _ in profile)
            magnitudes = tuple(v for _, values in profile for v in values)
            fields = {"plan": plan, "orientation": _axis(a, b),
                      "span": round(((b[0]-a[0])**2 + (b[2]-a[2])**2) ** 0.5 * 1000),
                      "section": section, "shape": shape, "context": context}
            buckets[tuple(fields[k] for k in match)].append(
                (mid, round(a[1]*1000), magnitudes, actions, plan, section))
        except (ValueError, KeyError) as exc:
            excluded.append(dict(member=mid, reason=str(exc)))
    groups = []
    for members in buckets.values():
        clusters = []
        for item in members:
            for cluster in clusters:
                if all(_storeys_ok(item, other, storey)
                       and _similar(item[2], other[2], tolerance)
                       and _similar(item[3], other[3], tolerance) for other in cluster):
                    cluster.append(item)
                    break
            else:
                clusters.append([item])
        for cluster in clusters:
            if len(cluster) == 1:
                excluded.append(dict(member=cluster[0][0], reason="No compatible other member"))
                continue
            plans = {item[4] for item in cluster}
            sections = {item[5] for item in cluster}
            plan_xz_mm = list(plans.pop()) if len(plans) == 1 else sorted(list(p) for p in plans)
            depth_width_mm = ([round(x*1000) for x in sections.pop()] if len(sections) == 1
                              else sorted([round(x*1000) for x in s] for s in sections))
            group = dict(plan_xz_mm=plan_xz_mm, depth_width_mm=depth_width_mm,
                         members=[dict(member=m, elevation_mm=y, plan_xz_mm=list(p))
                                  for m, y, _, _, p, _ in cluster])
            if verified_input:
                controls = {}
                for j, action in enumerate(ACTIONS):
                    pairs = [(values[i], m, i // len(ACTIONS))
                             for m, _, _, values, _, _ in cluster
                             for i in range(j, len(values), len(ACTIONS))]
                    def source(pair):
                        value, member, pos = pair
                        case, station = divmod(pos, len(stations))
                        return dict(value=value, member=member, combination=combinations[case],
                                    station=stations[station],
                                    concurrent=records[str(member)]["actions"][combinations[case]][station])
                    controls[action] = dict(minimum=source(min(pairs)), maximum=source(max(pairs)))
                group["controls"] = controls
            groups.append(group)
    return dict(model=path.name, model_sha256=digest, beam_count=len(deck.design_beams),
                projection_members=projections, direct_cases=sorted(cases),
                selfweight_command_present=bool(re.search(r"(?im)^\s*SELFWEIGHT\b", text)),
                combinations=re.findall(r"(?im)^\s*LOAD\s+COMBINATION\s+(\d+)", text),
                stage="action_review" if verified_input else "direct_load_screen",
                tolerance_percent=round(tolerance*100, 6),
                criteria=dict(match=list(match), storey=storey),
                groups=groups, excluded=excluded, approved=False,
                warning="Candidates only. Verify every member and load combination "
                        "independently.")
