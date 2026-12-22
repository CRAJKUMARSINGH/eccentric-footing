"""Explain proposed member groups using declared properties and optional design evidence."""
from __future__ import annotations

from collections import defaultdict
from math import isfinite
from typing import Any

from struds.ir import Beam, Column, Footing, Slab

COMPONENTS = (Beam, Column, Slab, Footing)
PREFIXES = {Beam: "BG", Column: "CG", Slab: "SG", Footing: "FG"}
REVIEW_ITEMS = {
    Beam: "actual span, support continuity, actions, reinforcement and detailing",
    Column: "effective lengths, axial load and biaxial moment combinations, and detailing",
    Slab: "edge restraint, openings, actions, deflection and reinforcement",
    Footing: "boundary condition, offsets, soil basis, bearing, shear, flexure and anchorage",
}


def _criteria(member, by_mark):
    result = {"concrete": member.grade.upper(), "steel": member.steel.upper()}
    if isinstance(member, Beam):
        result.update(section_mm=(member.b, member.d), applied_udl_kn_m=member.load_udl)
    elif isinstance(member, Column):
        result.update(section_mm=(member.b, member.d),
                      storey_height_mm=member.level_to - member.level_from, zone=member.zone)
    elif isinstance(member, Slab):
        result.update(system=member.way, spans_mm=(member.span_a, member.span_b),
                      thickness_mm=member.thick,
                      superimposed_dead_kpa=member.dl, imposed_kpa=member.ll)
    elif isinstance(member, Footing):
        supported = by_mark.get(member.under)
        result.update(size_mm=(member.l, member.w, member.depth), sbc_kpa=member.sbc,
                      founding_level_mm=member.founding,
                      column_size_mm=((supported.b, supported.d)
                                      if isinstance(supported, Column) else None))
    return result


def parse_evidence(raw, marks):
    """Validate user-supplied check records. A utilization is demand/capacity."""
    if (not isinstance(raw, dict) or not isinstance(raw.get("source"), str)
            or not raw["source"].strip()):
        raise ValueError("Evidence must include a nonempty source description")
    entries = raw.get("members")
    if not isinstance(entries, dict):
        raise ValueError("Evidence members must be an object keyed by member mark")
    if set(entries) - marks:
        raise ValueError("Unknown evidence marks: " + ", ".join(sorted(set(entries) - marks)))
    for mark, entry in entries.items():
        if not isinstance(entry, dict):
            raise ValueError(f"{mark}: evidence must be an object")
        for field in ("condition", "detail"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError(f"{mark}: evidence requires a nonempty {field}")
        checks = entry.get("checks")
        if not isinstance(checks, dict) or not checks:
            raise ValueError(f"{mark}: evidence requires at least one named check")
        for check, result in checks.items():
            if not check.strip() or not isinstance(result, dict):
                raise ValueError(f"{mark}: check entries require a name and result object")
            ratio = result.get("utilization")
            case = result.get("case")
            if (type(ratio) not in (int, float) or not isfinite(ratio) or ratio < 0
                    or not isinstance(case, str) or not case.strip()):
                raise ValueError(
                    f"{mark}/{check}: expected finite nonnegative utilization and a case")
    return entries


def _governing(members, evidence):
    checks: dict[str, list[tuple[str, dict[str, Any]]]] = defaultdict(list)
    for mark in members:
        for check, result in evidence.get(mark, {}).get("checks", {}).items():
            checks[check].append((mark, result))
    governing = {}
    incomplete = []
    for check, checked in sorted(checks.items()):
        mark, result = max(checked, key=lambda record: record[1]["utilization"])
        governing[check] = {"member": mark, "case": result["case"],
                            "utilization": result["utilization"], "members_checked": len(checked)}
        if len(checked) != len(members):
            incomplete.append(check)
    return governing, incomplete


def review_groups(nodes, evidence=None):
    """Partition incompatible declarations and suggest groups for unassigned marks."""
    members = [node for node in nodes if isinstance(node, COMPONENTS)]
    by_mark = {node.mark: node for node in members}
    records = parse_evidence(evidence, set(by_mark)) if evidence is not None else {}
    evidence_source = evidence["source"] if evidence is not None else None
    used_names = {node.group for node in members if node.group}
    candidates = defaultdict(list)
    for node in members:
        candidates[(type(node), node.group)].append(node)

    counters = defaultdict(int)
    output = []
    mixed_types = {
        declaration for _, declaration in candidates
        if declaration and sum(group == declaration for _, group in candidates) > 1
    }
    for (kind, declared), pool in candidates.items():
        partitions = defaultdict(list)
        for node in pool:
            criteria = _criteria(node, by_mark)
            record = records.get(node.mark)
            if record:
                criteria.update(condition=record["condition"], shared_detail=record["detail"])
            partitions[tuple(criteria.items())].append(node.mark)

        mismatch_fields = [
            field for field in sorted({key for token in partitions for key, _ in token})
            if len({dict(token).get(field) for token in partitions}) > 1
        ]
        for index, (criteria, marks) in enumerate(partitions.items(), 1):
            if declared:
                label = declared
                if declared in mixed_types:
                    label += f"/{kind.__name__}"
                if len(partitions) > 1:
                    label += f"/{index}"
            else:
                prefix = PREFIXES[kind]
                while True:
                    counters[kind] += 1
                    label = f"{prefix}-{counters[kind]}"
                    if label not in used_names:
                        used_names.add(label)
                        break

            governing, incomplete = _governing(marks, records)
            failed = [name for name, check in governing.items() if check["utilization"] > 1]
            if failed:
                verdict = "exceeds_submitted_check"
            elif governing and not incomplete:
                verdict = "passes_submitted_checks_only"
            elif governing:
                verdict = "incomplete_evidence"
            else:
                verdict = "candidate_only"
            output.append(dict(
                group=label, declared_group=declared, component=kind.__name__,
                members=marks, criteria=dict(criteria),
                split_on=mismatch_fields if declared else [],
                mixed_component_types=declared in mixed_types,
                result=verdict, governing=governing, incomplete_checks=incomplete,
                failed_checks=failed, review_items=REVIEW_ITEMS[kind],
            ))
    return dict(
        evidence_source=evidence_source,
        groups=output,
        conflicting_declarations=sorted(
            mixed_types | {r["declared_group"] for r in output if r["split_on"]}
        ),
    )


def report_text(report):
    lines = ["COMPONENT GROUPING REVIEW",
             "Comparison of declared properties. Grouping does not approve a common design."]
    if report.get("input_diagnostics"):
        lines.extend(["", "Input diagnostics:", *report["input_diagnostics"]])
    if report["evidence_source"]:
        lines.append(f"Submitted evidence: {report['evidence_source']}")
    if not report["groups"]:
        lines.append("No beam, column, slab or footing records found.")
    for row in report["groups"]:
        lines.extend([
            "",
            f'{row["group"]} | {row["component"]} | {row["result"].replace("_", " ")}',
            "  Members: " + ", ".join(row["members"]),
            "  Shared inputs: "
            + "; ".join(f"{key}={value}" for key, value in row["criteria"].items()),
        ])
        if row["mixed_component_types"]:
            lines.append("  Split: the declared group contains different component types.")
        if row["split_on"]:
            lines.append("  Split on: " + ", ".join(row["split_on"]))
        for name, result in row["governing"].items():
            lines.append(f'  {name}: {result["member"]}, case {result["case"]}, '
                         f'utilization {result["utilization"]:.3f}, '
                         f'{result["members_checked"]}/{len(row["members"])} members checked')
        lines.append("  Review before adopting a common detail: " + row["review_items"])
    symmetry = report.get("column_symmetry")
    if symmetry:
        lines.extend(["", "SYMMETRY AND LOAD GROUPS", "Source: " + symmetry["source"]])
        if symmetry["moment_basis"] == "magnitudes":
            lines.append("Magnitude screening only. Signed moment symmetry is unverified.")
        for row in symmetry["groups"]:
            lines.append(f'{row["group"]}: {", ".join(row["members"])} '
                         f'| {row["condition"]} | section {row["section_mm"]} mm')
            for match in row["mirror_matches"]:
                lines.append("  Mirror match: " + " / ".join(match["members"])
                             + " via " + ", ".join(match["transforms"]))
            for action, value in row["largest_submitted_actions"].items():
                lines.append(f'  {action}: {value["value"]} | {value["member"]} | {value["case"]}')
        for pair in symmetry["rejected_mirror_pairs"]:
            lines.append("  Kept separate: " + " / ".join(pair["members"]) + " | "
                         + "; ".join(pair["reasons"]))
    return "\n".join(lines) + "\n"
