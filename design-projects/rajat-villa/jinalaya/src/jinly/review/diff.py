"""Section diff: submitted (rev 0) vs any revision N.

Ports the compare() logic from design_review.py into a reusable module so
the CLI, tests and the convergence loop all call the same code path.

Also provides the unified change-log writer that appends to JINLY<N>.JNL.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

# STAAD '-' continuation
_CONT = re.compile(r"\s-\s*\n")
_PRIS = re.compile(
    r"((?:\d+\s+TO\s+\d+|\d+)(?:\s+(?:\d+\s+TO\s+\d+|\d+))*)"
    r"\s+PRIS\s+YD\s+([\d.eE+-]+)(?:\s+ZD\s+([\d.eE+-]+))?",
)


def _expand(spec: str) -> list[int]:
    toks = spec.replace("-", " ").split()
    out: list[int] = []
    i = 0
    while i < len(toks):
        if (i + 2 < len(toks)
                and toks[i + 1].upper() == "TO"
                and toks[i].isdigit()
                and toks[i + 2].isdigit()):
            out.extend(range(int(toks[i]), int(toks[i + 2]) + 1))
            i += 3
        elif toks[i].isdigit():
            out.append(int(toks[i]))
            i += 1
        else:
            i += 1
    return out


def parse_pris(text: str) -> dict[int, tuple[float, float]]:
    """{member_id: (YD_m, ZD_m)} — last PRIS wins, ZD defaults to YD."""
    props: dict[int, tuple[float, float]] = {}
    for m in _PRIS.finditer(_CONT.sub(" ", text)):
        yd = float(m.group(2))
        zd = float(m.group(3)) if m.group(3) else yd
        for mid in _expand(m.group(1)):
            props[mid] = (yd, zd)
    return props


def compare_revs(rev_a: int, rev_b: int, base: Path) -> dict:
    """Section delta between rev_a and rev_b .std files under ``base``.

    Returns a dict with keys: baseline, deck, counts, changed,
    only_in_a, only_in_b, generated.
    """
    def _load(rev: int) -> tuple[str, dict[int, tuple[float, float]]]:
        # Try JINLY<n>.STD (upper) then jinly<n>.std (lower)
        for name in (f"JINLY{rev}.STD", f"jinly{rev}.std"):
            p = base / name
            if p.exists():
                return str(p), parse_pris(p.read_text(encoding="utf-8",
                                                       errors="replace"))
        raise FileNotFoundError(f"no .std for rev {rev} under {base}")

    path_a, props_a = _load(rev_a)
    path_b, props_b = _load(rev_b)

    rows = []
    for mid in sorted(set(props_a) & set(props_b)):
        was, now = props_a[mid], props_b[mid]
        if was != now:
            rows.append({
                "member": mid,
                "a_yd": was[0], "a_zd": was[1],
                "b_yd": now[0], "b_zd": now[1],
                "delta_yd_mm": round((now[0] - was[0]) * 1000, 1),
                "delta_zd_mm": round((now[1] - was[1]) * 1000, 1),
            })

    return {
        "rev_a": rev_a, "rev_b": rev_b,
        "baseline": path_a, "deck": path_b,
        "generated": datetime.now().isoformat(timespec="seconds"),
        "counts": {
            "a_members": len(props_a),
            "b_members": len(props_b),
            "changed": len(rows),
        },
        "changed": rows,
        "only_in_a": sorted(set(props_a) - set(props_b))[:50],
        "only_in_b": sorted(set(props_b) - set(props_a))[:50],
    }


def write_jnl(rev: int, changes: list[dict], base: Path,
              parent_rev: int | None = None) -> Path:
    """Append a change-rationale block to JINLY<N>.JNL."""
    jnl = base / f"jinly{rev}.jnl.md"
    lines = [
        f"## rev {rev} — generated {datetime.now().isoformat(timespec='seconds')}",
        f"parent: {parent_rev if parent_rev is not None else rev - 1}",
        "",
    ]
    for c in changes:
        lines.append(
            f"- member {c['member']} | {c['rule']} | "
            f"before {c['before']} → after {c['after']} | {c['cause']}"
        )
    lines.append("")
    with jnl.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return jnl


def diff_md(result: dict) -> str:
    c = result["counts"]
    lines = [
        f"# JINLY{result['rev_a']} → JINLY{result['rev_b']} section diff",
        "",
        f"Baseline `{Path(result['baseline']).name}` · deck `{Path(result['deck']).name}`  ",
        f"Members a={c['a_members']} b={c['b_members']} **changed={c['changed']}**",
        "",
    ]
    if not result["changed"]:
        lines.append("_No section differences._")
    else:
        lines += [
            "| Member | A (YD×ZD m) | B (YD×ZD m) | ΔYD mm | ΔZD mm |",
            "|--------|-------------|-------------|--------|--------|",
        ]
        for r in result["changed"]:
            lines.append(
                f"| {r['member']} | {r['a_yd']}×{r['a_zd']} | "
                f"{r['b_yd']}×{r['b_zd']} | "
                f"{r['delta_yd_mm']:+.1f} | {r['delta_zd_mm']:+.1f} |"
            )
    if result["only_in_a"] or result["only_in_b"]:
        lines += [
            "",
            f"- only in a: {result['only_in_a'][:20]}",
            f"- only in b: {result['only_in_b'][:20]}",
        ]
    return "\n".join(lines) + "\n"
