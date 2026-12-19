"""Verdict engine — reduce CheckResult to OK / OK WITH COMMENTS / NOT OK per IS 456 engineering screening.

Safety-critical failures (bearing, punching shear, flexure, stability) are
blocking.  Includes reasoning and required corrections.
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path


# ---------------------------------------------------------------------------
# Safety-critical check names — a FAIL in any of these is a blocking NOT OK
# ---------------------------------------------------------------------------

SAFETY_CRITICAL: frozenset[str] = frozenset({
    "bearing_pressure",
    "punching_shear",
    "one_way_shear",
    "flexure",
    "eccentricity_extreme",
})


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class VerdictResult:
    """Engineering verdict for one footing."""
    project_name: str
    verdict: str                       # "OK", "OK WITH COMMENTS", "NOT OK"
    blocking_checks: list = field(default_factory=list)   # names of FAIL safety-critical checks
    comment_checks: list = field(default_factory=list)    # names of WARN checks (or non-critical FAILs)
    utilisation_summary: list = field(default_factory=list)  # {name, utilisation, status}
    required_corrections: list = field(default_factory=list)  # human-readable correction sentences
    code: str = "IS 456:2000"
    note: str = "For review by a licensed structural engineer."
    generated: str = ""


# ---------------------------------------------------------------------------
# Correction message factory
# ---------------------------------------------------------------------------

_CORRECTION_TEMPLATES: dict[str, str] = {
    "bearing_pressure": (
        "Increase footing plan area (L×B) or reduce column load / eccentricity "
        "so that q_max does not exceed the allowable SBC."
    ),
    "punching_shear": (
        "Increase footing depth D until the punching shear stress τp ≤ ks·τc "
        "(IS 456 Cl 31.6).  For edge/corner footings verify reduced perimeter."
    ),
    "one_way_shear": (
        "Increase footing depth D until the one-way shear stress τv ≤ τc "
        "(IS 456 Table 19 at Cl 34.2.4)."
    ),
    "flexure": (
        "Provide at least the minimum reinforcement area Ast_min "
        "(IS 456 Cl 26.5.2.1) or the computed Ast_req, whichever is larger; "
        "check bar spacing ≤ 300 mm."
    ),
    "eccentricity_extreme": (
        "Reduce eccentricity by increasing footing plan in the eccentric "
        "direction, or use a combined/strap footing so that e ≤ L/3 (and "
        "ideally e ≤ L/6) on both axes."
    ),
    "eccentricity_x": (
        "Eccentricity ex > L/6 on the L-axis; verify effective contact area "
        "and consider extending the footing in the eccentric direction."
    ),
    "eccentricity_y": (
        "Eccentricity ey > B/6 on the B-axis; verify effective contact area "
        "and consider extending the footing in the eccentric direction."
    ),
    "cover": (
        "Increase clear cover to minimum 50 mm for footings in direct contact "
        "with soil (IS 456 Cl 26.4.2.2)."
    ),
    "min_depth": (
        "Increase footing overall depth D to minimum 150 mm "
        "(IS 456 Cl 34.1.2)."
    ),
}

_GENERIC_CORRECTION = (
    "Review the flagged check and revise footing dimensions or reinforcement "
    "to satisfy IS 456:2000."
)


def _correction(check_name: str, note: str = "") -> str:
    base = _CORRECTION_TEMPLATES.get(check_name, _GENERIC_CORRECTION)
    if note:
        return f"{base}  ({note})"
    return base


# ---------------------------------------------------------------------------
# Main verdict function
# ---------------------------------------------------------------------------

def decide(check_result) -> VerdictResult:
    """Reduce a CheckResult to a VerdictResult.

    Verdict rules
    -------------
    - Any FAIL in SAFETY_CRITICAL  → NOT OK.
    - Any FAIL in a non-critical check, or any WARN → OK WITH COMMENTS.
    - All PASS → OK.
    """
    blocking: list[str] = []
    comments: list[str] = []
    summary: list[dict] = []
    corrections: list[str] = []

    for item in check_result.items:
        summary.append({
            "name": item.name,
            "utilisation": round(item.utilisation, 4),
            "status": item.status,
        })

        if item.status == "FAIL":
            if item.name in SAFETY_CRITICAL:
                blocking.append(item.name)
                corrections.append(_correction(item.name, item.note))
            else:
                comments.append(item.name)
                corrections.append(_correction(item.name, item.note))

        elif item.status == "WARN":
            comments.append(item.name)
            corrections.append(_correction(item.name, item.note))

    # Determine verdict
    if blocking:
        verdict = "NOT OK"
    elif comments:
        verdict = "OK WITH COMMENTS"
    else:
        verdict = "OK"

    # Deduplicate corrections while preserving order
    seen: set[str] = set()
    unique_corrections: list[str] = []
    for c in corrections:
        if c not in seen:
            seen.add(c)
            unique_corrections.append(c)

    return VerdictResult(
        project_name=check_result.project_name,
        verdict=verdict,
        blocking_checks=blocking,
        comment_checks=comments,
        utilisation_summary=summary,
        required_corrections=unique_corrections,
        code="IS 456:2000",
        note="For review by a licensed structural engineer.",
        generated=datetime.now().isoformat(timespec="seconds"),
    )


# ---------------------------------------------------------------------------
# Markdown report generator
# ---------------------------------------------------------------------------

def to_markdown(v: VerdictResult) -> str:
    """Generate a Markdown review report from a VerdictResult."""
    lines: list[str] = []

    lines.append(f"# Footing Review Verdict: {v.verdict}")
    lines.append("")
    lines.append(f"**Project:** {v.project_name}  ")
    lines.append(f"**Code:** {v.code}  ")
    lines.append(f"**Generated:** {v.generated}  ")
    lines.append("")

    # Utilisation table
    lines.append("## Utilisation Summary")
    lines.append("")
    lines.append("| Check | Utilisation | Status |")
    lines.append("|-------|-------------|--------|")
    for row in v.utilisation_summary:
        u = row["utilisation"]
        u_str = f"{u:.3f}" if isinstance(u, float) and not (u != u) else str(u)
        lines.append(f"| {row['name']} | {u_str} | {row['status']} |")
    lines.append("")

    # Blocking checks
    if v.blocking_checks:
        lines.append("## Blocking Failures (Safety-Critical)")
        lines.append("")
        for name in v.blocking_checks:
            lines.append(f"- **{name}**")
        lines.append("")

    # Comment checks
    if v.comment_checks:
        lines.append("## Warnings / Non-Critical Failures")
        lines.append("")
        for name in v.comment_checks:
            lines.append(f"- {name}")
        lines.append("")

    # Required corrections
    if v.required_corrections:
        lines.append("## Required Corrections")
        lines.append("")
        for i, corr in enumerate(v.required_corrections, 1):
            lines.append(f"{i}. {corr}")
        lines.append("")

    # Signature block
    lines.append("> For review and sign-off by a licensed structural engineer.")
    lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# __main__ — python -m jinly.review.verdict <checker_json_path>
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from jinly.review.checker import CheckResult, CheckItem  # local import

    if len(sys.argv) < 2:
        print("Usage: python -m jinly.review.verdict <checker_json_path>",
              file=sys.stderr)
        sys.exit(2)

    _path = Path(sys.argv[1])
    _data = json.loads(_path.read_text(encoding="utf-8"))

    # Reconstruct CheckResult from JSON
    _items = [CheckItem(**it) for it in _data.get("items", [])]
    _cr = CheckResult(
        project_name=_data.get("project_name", "unknown"),
        items=_items,
        warnings=_data.get("warnings", []),
    )

    _verdict = decide(_cr)
    print(to_markdown(_verdict))
