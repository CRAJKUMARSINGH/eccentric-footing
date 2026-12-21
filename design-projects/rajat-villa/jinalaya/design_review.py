"""Jinalaya (PADAMPRABHU JINALAY) — design review: verdict, compare, .bld staging.

Companion to ``jinalaya.py`` (the versioned ``.std`` reviser). It adds the two
pieces the brief calls for that the revision pass alone does not produce:

    verdict()     decide whether the *submitted* design is OK / NOT OK / CONDITIONAL
    compare()     submitted sections (STAAD report) vs the current jinlyN deck
    stage_bld()   STRUDWIN handoff — make jinlyN.std import-safe and record the
                  jinlyN.bld build plan

Naming / versioning follow STRUDS 8.3 short-name norms (building = ``jinly``):
    jinly0.*  submitted (as-found) design   jinly1.*  revision 1, ...

On the ``.bld``: STRUDWIN's native project file is **binary** (magic
``85 EB D1 3F``), so it cannot be hand-authored. It is produced by importing the
derived ``.std`` in ``strudwin.exe`` (File > Import > STAAD.Pro ``.std`` file,
then File > Save As ``jinlyN.bld``). ``stage_bld()`` therefore prepares the
``.std`` and writes the exact build plan instead of fabricating binary.

CLI
    python design-projects/rajat-villa/jinalaya/design_review.py verdict [assessment.json]
    python design-projects/rajat-villa/jinalaya/design_review.py compare [--version N]
    python design-projects/rajat-villa/jinalaya/design_review.py stage   [--version N]
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

import jinalaya as jl

BASE = Path(__file__).resolve().parent
BUILDING = jl.BUILDING

DEFAULT_ASSESSMENT = BASE / "DESIGN_REPORT_01.assessment.json"
DEFAULT_REPORT = BASE / "pdj_report.json"

# Gate policy (design-office screening, IS 456:2000). FAIL = blocking.
SEVERITY_BLOCK = "FAIL"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _latest(pattern: str) -> Path | None:
    cands = sorted(BASE.glob(pattern))
    return cands[-1] if cands else None


def _norm_issue(issue: str) -> str:
    """Collapse the numbers in a finding so like issues cluster."""
    return re.sub(r"[\d.]+", "#", issue)


def _cluster(findings: list[dict]) -> list[dict]:
    c: Counter = Counter()
    ex: dict[tuple, str] = {}
    for f in findings:
        key = (f["kind"], _norm_issue(f["issue"]))
        c[key] += 1
        ex.setdefault(key, f["issue"])
    return [{"kind": k, "issue": i, "example": ex[(k, i)], "count": n}
            for (k, i), n in sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))]


# ---------------------------------------------------------------------------
# 1. verdict — is the submitted design OK?
# ---------------------------------------------------------------------------

def verdict(assessment_json: Path | str | None = None,
            out_stem: str = "jinly_verdict") -> dict:
    """Screen the submitted-design assessment into an OK / NOT OK decision.

    FAIL findings (interaction ratio > 1.0) are blocking -> NOT OK. WARN-only
    results are NON-blocking but need engineering sign-off -> CONDITIONAL.
    Nothing open -> OK.
    """
    src = Path(assessment_json) if assessment_json else DEFAULT_ASSESSMENT
    data = json.loads(src.read_text(encoding="utf-8"))
    findings = data.get("findings", [])
    summary = data.get("summary", {})

    fails = [f for f in findings if f.get("severity") == SEVERITY_BLOCK]
    warns = [f for f in findings if f.get("severity") == "WARN"]

    failing_members = sorted({int(f["member"]) for f in fails
                              if str(f.get("member", "")).lstrip("-").isdigit()})

    if fails:
        status = "NOT OK"
        reason = (f"{len(fails)} member(s) exceed the IS 456 interaction limit "
                  f"(IR > 1.0); the submitted sections are under-strength.")
    elif warns:
        status = "CONDITIONAL"
        reason = ("No interaction failure, but "
                  f"{len(warns)} WARN item(s) require engineering sign-off "
                  "before the design is accepted.")
    else:
        status = "OK"
        reason = "No interaction failures and no warnings in the screening."

    # corrections already attempted by the revision pass, if any
    applied = {}
    for rev in sorted(BASE.glob(f"{BUILDING}*_revision.json")):
        rep = json.loads(rev.read_text(encoding="utf-8"))
        applied[rev.name] = rep.get("applied", {})

    result = {
        "source": data.get("source"),
        "assessed": data.get("generated"),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "status": status,
        "reason": reason,
        "counts": {"FAIL": len(fails), "WARN": len(warns)},
        "model": {
            "members": summary.get("members"),
            "beams_designed": summary.get("beams_designed"),
            "columns_designed": summary.get("columns_designed"),
        },
        "blocking_members": failing_members,
        "warn_clusters": _cluster(warns),
        "corrections_applied": applied,
        "required_actions": _actions(fails, warns),
    }
    (BASE / f"{out_stem}.json").write_text(json.dumps(result, indent=2),
                                           encoding="utf-8")
    (BASE / f"{out_stem}.md").write_text(_verdict_md(result), encoding="utf-8")
    return result


def _actions(fails: list[dict], warns: list[dict]) -> list[str]:
    act: list[str] = []
    if fails:
        act.append(
            f"Upsize the {len(fails)} FAIL column(s) "
            f"({', '.join(str(m) for m in sorted(int(f['member']) for f in fails))}) "
            "or raise the concrete grade / add compression steel.")
    clusters = _cluster(warns)
    for c in clusters:
        if c["count"] >= 5:  # systemic -> call out
            act.append(f"Review {c['count']}x {c['kind']}: {c['example']}")
    if not act:
        act.append("No corrective action required by the screening.")
    return act


def _verdict_md(r: dict) -> str:
    lines = [
        f"# Jinalaya — submitted design verdict: **{r['status']}**",
        "",
        f"Source: `{r['source']}`  ",
        f"Verdict: **{r['status']}** — {r['reason']}",
        "",
        f"- Model: {r['model']['members']} members, "
        f"{r['model']['columns_designed']} columns + "
        f"{r['model']['beams_designed']} beams designed",
        f"- Findings: FAIL={r['counts']['FAIL']} WARN={r['counts']['WARN']}",
    ]
    if r["blocking_members"]:
        lines.append(f"- Blocking members: {r['blocking_members']}")
    lines += ["", "## Required actions", ""]
    lines += [f"{i}. {a}" for i, a in enumerate(r["required_actions"], 1)]
    lines += ["", "## Warning clusters", "",
              "| Count | Kind | Issue |", "|-------|------|-------|"]
    lines += [f"| {c['count']} | {c['kind']} | {c['example']} |"
              for c in r["warn_clusters"]]
    if r["corrections_applied"]:
        lines += ["", "## Corrections already drafted", ""]
        for name, applied in r["corrections_applied"].items():
            lines.append(f"- `{name}`: {len(applied)} member(s) upsized")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 2. compare — submitted sections vs a jinlyN deck
# ---------------------------------------------------------------------------

# Member-list + PRIS section parser. ZD is optional (STAAD defaults ZD = YD).
# A strict, letters-free member list is required so a section is never grabbed
# across a following statement (the bug that mis-read member 35 in
# jinalaya.member_properties / tools.staad_report).
_PRIS = re.compile(
    r"((?:\d+\s+TO\s+\d+|\d+)(?:\s+(?:\d+\s+TO\s+\d+|\d+))*)"
    r"\s+PRIS\s+YD\s+([\d.eE+-]+)(?:\s+ZD\s+([\d.eE+-]+))?")
_CONT = re.compile(r"\s-\s*\n")   # STAAD '-' line continuation


def _expand_members(spec: str) -> list[int]:
    toks = spec.replace("-", " ").split()
    out: list[int] = []
    i = 0
    while i < len(toks):
        if i + 2 < len(toks) and toks[i + 1].upper() == "TO" \
                and toks[i].isdigit() and toks[i + 2].isdigit():
            out.extend(range(int(toks[i]), int(toks[i + 2]) + 1))
            i += 3
        elif toks[i].isdigit():
            out.append(int(toks[i]))
            i += 1
        else:
            i += 1
    return out


def parse_pris_sections(text: str) -> dict[int, tuple[float, float]]:
    """{member: (YD_m, ZD_m)} replaying every ``PRIS`` statement, ZD defaulting to YD."""
    props: dict[int, tuple[float, float]] = {}
    for m in _PRIS.finditer(_CONT.sub(" ", text)):
        yd = float(m.group(2))
        zd = float(m.group(3)) if m.group(3) else yd
        for mid in _expand_members(m.group(1)):
            props[mid] = (yd, zd)
    return props


def compare(version: int | None = None, report_json: Path | str | None = None,
            out_stem: str | None = None) -> dict:
    """Per-member section delta: submitted design vs ``jinlyN.std``.

    Baseline (submitted) defaults to ``jinly0.std`` parsed here; pass
    ``report_json`` to compare against the STAAD-report member properties
    instead.
    """
    v = version if version is not None else jl.current_version()
    std = jl.paths(v, "std")
    if not std.exists():
        raise FileNotFoundError(f"no deck for version {v}: {std}")

    if report_json:
        src = Path(report_json)
        submitted = {int(k): (val.get("yd_m"), val.get("zd_m")) for k, val in
                     json.loads(src.read_text(encoding="utf-8"))
                     ["model"]["member_properties"].items()}
        baseline = str(src)
    else:
        base = jl.paths(0, "std")
        submitted = parse_pris_sections(base.read_text(encoding="utf-8",
                                                       errors="replace"))
        baseline = str(base)

    revised = parse_pris_sections(std.read_text(encoding="utf-8", errors="replace"))

    rows = []
    for mid in sorted(set(submitted) & set(revised)):
        was, now = submitted[mid], revised[mid]
        if was != now:
            rows.append({
                "member": mid,
                "submitted_y_m": was[0], "submitted_z_m": was[1],
                "revised_y_m": now[0], "revised_z_m": now[1],
                "delta_y_mm": round((now[0] - (was[0] or 0)) * 1000, 1),
                "delta_z_mm": round((now[1] - (was[1] or 0)) * 1000, 1),
            })

    only_submitted = sorted(set(submitted) - set(revised))
    only_revised = sorted(set(revised) - set(submitted))

    result = {
        "baseline": baseline,
        "deck": str(std),
        "version": v,
        "generated": datetime.now().isoformat(timespec="seconds"),
        "counts": {
            "submitted_members": len(submitted),
            "deck_members": len(revised),
            "changed": len(rows),
        },
        "changed": rows,
        "only_in_submitted": only_submitted[:50],
        "only_in_deck": only_revised[:50],
    }
    stem = out_stem or f"jinly{v}_compare"
    (BASE / f"{stem}.json").write_text(json.dumps(result, indent=2),
                                       encoding="utf-8")
    (BASE / f"{stem}.md").write_text(_compare_md(result), encoding="utf-8")
    return result


def _compare_md(r: dict) -> str:
    c = r["counts"]
    lines = [
        f"# Jinalaya — submitted vs jinly{r['version']} section comparison",
        "",
        f"Deck: `{Path(r['deck']).name}` · baseline: `{Path(r['baseline']).name}`  ",
        f"Submitted members {c['submitted_members']}, deck members "
        f"{c['deck_members']}, **changed {c['changed']}**",
        "",
    ]
    if not r["changed"]:
        lines.append("_No section differences — the deck matches the submitted "
                     "report for every common member._")
    else:
        lines += ["| Member | Submitted (YxZ m) | Revised (YxZ m) | ΔY mm | ΔZ mm |",
                  "|--------|-------------------|-----------------|-------|-------|"]
        for row in r["changed"]:
            lines.append(
                f"| {row['member']} | "
                f"{row['submitted_y_m']}x{row['submitted_z_m']} | "
                f"{row['revised_y_m']}x{row['revised_z_m']} | "
                f"{row['delta_y_mm']:+.1f} | {row['delta_z_mm']:+.1f} |")
    if r["only_in_submitted"] or r["only_in_deck"]:
        lines += ["", f"- members only in report: {len(r['only_in_submitted'])}",
                  f"- members only in deck: {len(r['only_in_deck'])}"]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# 3. stage_bld — STRUDWIN handoff
# ---------------------------------------------------------------------------

def _min_joint_y(text: str) -> float | None:
    ys = []
    in_jc = False
    for ln in text.splitlines():
        u = ln.strip().upper()
        if u == "JOINT COORDINATES":
            in_jc = True
            continue
        if in_jc:
            head = u.split()[0] if u.split() else ""
            if head and not head[0].isdigit():
                in_jc = False
                continue
            for part in ln.split(";"):
                toks = part.split()
                if len(toks) == 4 and toks[0].isdigit():
                    try:
                        ys.append(float(toks[2]))
                    except ValueError:
                        pass
    return min(ys) if ys else None


def stage_bld(version: int | None = None, out_stem: str | None = None) -> dict:
    """Prepare ``jinlyN.std`` for STRUDWIN and record the ``.bld`` build plan.

    The deck is made import-safe (King-KN units, non-negative Y, printable
    results). A binary ``.bld`` is *not* written — STRUDWIN builds it on import.
    """
    v = version if version is not None else jl.current_version()
    std = jl.paths(v, "std")
    if not std.exists():
        raise FileNotFoundError(f"no deck for version {v}: {std}")

    text = std.read_text(encoding="utf-8", errors="replace")
    shift = 3.0 if (_min_joint_y(text) or 0.0) < 0 else 0.0
    ready = jl.struds_ready(text, y_shift=shift)
    if ready != text:
        std.write_text(ready, encoding="utf-8")

    bld = jl.paths(v, "bld")
    plan = {
        "version": v,
        "deck": str(std),
        "target_bld": str(bld),
        "bld_exists": bld.exists(),
        "bld_bytes": bld.stat().st_size if bld.exists() else 0,
        "y_shift_applied": shift,
        "generated": datetime.now().isoformat(timespec="seconds"),
        "note": (".bld is STRUDWIN's binary native project; it is built by "
                 "importing the .std, not authored by hand."),
        "strudwin_steps": [
            "open strudwin.exe",
            f"File > Import > STAAD.Pro (*.std) File  ->  {std}",
            "verify model (Inquire > Count), attach B230x450 / C230x450",
            f"File > Save As  ->  {bld}",
            "Analysis > Perform Analysis  ->  Mode > RCC Design  ->  Design All",
        ],
        "automated_path": (
            f'python run_struds_pipeline.py --project "{jl.BASE}" '
            f'--building {jl.BUILDING} --version {v}'),
    }
    stem = out_stem or f"jinly{v}.bld"
    (BASE / f"{stem}.build.json").write_text(json.dumps(plan, indent=2),
                                             encoding="utf-8")
    (BASE / f"{stem}.build.md").write_text(_stage_md(plan), encoding="utf-8")
    return plan


def _stage_md(p: dict) -> str:
    lines = [
        f"# jinly{p['version']}.bld — build plan",
        "",
        f"Deck: `{Path(p['deck']).name}` → target `{Path(p['target_bld']).name}`  ",
        f"Deck staged: Y-shift {p['y_shift_applied']} m, units kN, results printable.",
        f"Existing .bld: {'yes (' + str(p['bld_bytes']) + ' bytes)' if p['bld_exists'] else 'none yet'}",
        "",
        f"> {p['note']}",
        "",
        "## STRUDWIN steps",
        "",
    ]
    lines += [f"{i}. {s}" for i, s in enumerate(p["strudwin_steps"], 1)]
    lines += ["", "## Automated path", "", f"`{p['automated_path']}`", ""]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    pv = sub.add_parser("verdict", help="OK / NOT OK decision on the submitted design")
    pv.add_argument("assessment", nargs="?", default=None)

    pc = sub.add_parser("compare", help="submitted sections vs a jinlyN deck")
    pc.add_argument("--version", type=int, default=None)

    ps = sub.add_parser("stage", help="stage jinlyN.std + write the .bld build plan")
    ps.add_argument("--version", type=int, default=None)

    args = ap.parse_args(argv)
    if args.cmd == "verdict":
        r = verdict(args.assessment)
        print(f"verdict: {r['status']} — {r['reason']}")
        print(f"blocking members: {r['blocking_members']}")
        for a in r["required_actions"]:
            print(f"  - {a}")
    elif args.cmd == "compare":
        r = compare(version=args.version)
        print(f"jinly{r['version']}: {r['counts']['changed']} member(s) differ "
              f"from the submitted report")
        for row in r["changed"][:20]:
            print(f"  member {row['member']}: "
                  f"{row['submitted_y_m']}x{row['submitted_z_m']} -> "
                  f"{row['revised_y_m']}x{row['revised_z_m']}")
    elif args.cmd == "stage":
        r = stage_bld(args.version)
        print(f"staged {Path(r['deck']).name}; target {Path(r['target_bld']).name}")
        print(f"build plan -> {Path(r['target_bld']).name}.build.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
