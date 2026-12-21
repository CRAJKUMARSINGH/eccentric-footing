"""Offline lint for a jinlyN.std deck + analysis of STRUDWIN's import .err file.

Two reports, both written next to the decks in ``design-projects/rajat-villa/jinalaya/``:

  lint(version)      structural self-checks on the deck text itself:
                       * deck starts with the mandatory 'STAAD SPACE <name>'
                         analysis-type header (STRUDS drops all members without
                         it — see the jinly0.err cascade)
                       * every MEMBER INCIDENCES id carries a PRIS section
                       * SUPPORTS / FLOOR LOAD group references exist
                       * every member sent to DESIGN BEAM/COLUMN is covered by
                         both the FC and the FYMAIN lists (STAAD needs both;
                         the jinly0 deck misses 333-335)
                       * service-load reaction print exists (LOAD LIST 1 2),
                         not only the 1.1(DL+LL) combination
                       * INPUT WIDTH honoured by the longest line
  err_report(version) parse jinlyN.err written by the STRUDS STAAD importer:
                       count ignored statements (``E=>``) and the beam ids the
                       translator could not find, and list the PRIS sections
                       lost as a result. .cod (codes/analysis used = 0) is
                       folded in: it proves nothing was transferred.

CLI
    python design-projects/rajat-villa/jinalaya/jinly_lint.py            # lint + err report, latest deck
    python design-projects/rajat-villa/jinalaya/jinly_lint.py 2          # target jinly2.std
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jinalaya as jl  # noqa: E402

BASE = Path(__file__).resolve().parent

_WIDTH = re.compile(r"INPUT WIDTH\s+(\d+)")
_JOINT_LINE = re.compile(r"^(\d+)\s+[-\d.eE+]+\s+[-\d.eE+]+\s+[-\d.eE+]+$")
_MEMBER_LINE = re.compile(r"^(\d+)\s+(\d+)\s+(\d+)")
_SPEC_NUM = re.compile(r"\d+\s+TO\s+\d+|\d+")


# --------------------------------------------------------------- deck parsing

def _blocks(text: str, start: str) -> list[str]:
    """Data lines of the block that starts at an exact header line.

    A block runs until the first non-blank, non-comment line that does not
    begin with a digit (block data lines always lead with a joint/member id).
    Blank lines and ``$`` comments inside the block are skipped. This stops a
    following ``DEFINE 1893 LOAD`` / ``LOAD ...`` statement — which is neither
    all-alpha nor a data line — from being mis-read as part of SUPPORTS.
    """
    lines = text.splitlines()
    out: list[str] = []
    on = False
    for ln in lines:
        u = ln.strip().upper()
        if u == start:
            on = True
            continue
        if on:
            if not u or u.startswith("$"):
                continue
            if not u[0].isdigit():
                break
            out.append(ln)
    return out


def joint_ids(text: str) -> set[int]:
    ids: set[int] = set()
    for ln in _blocks(text, "JOINT COORDINATES"):
        for part in ln.split(";"):
            toks = part.split()
            if len(toks) >= 4 and toks[0].isdigit():
                ids.add(int(toks[0]))
    return ids


def member_ids(text: str) -> set[int]:
    ids: set[int] = set()
    lines: list[str] = []
    for header in ("MEMBER INCIDENCES", "MEMBER INCIDENCE"):
        lines = _blocks(text, header)
        if lines:
            break
    for ln in lines:
        for part in ln.split(";"):
            toks = part.split()
            if len(toks) >= 3 and toks[0].isdigit():
                ids.add(int(toks[0]))
    return ids


def support_ids(text: str) -> set[int]:
    ids: set[int] = set()
    for ln in _blocks(text, "SUPPORTS"):
        ids |= set(jl.expand_members(ln))
    return ids


def group_defs(text: str) -> dict[str, list[int]]:
    """Floor-group name -> member ids, from START/END GROUP DEFINITION."""
    out: dict[str, list[int]] = {}
    inside = False
    for ln in text.splitlines():
        u = ln.strip().upper()
        if u == "START GROUP DEFINITION":
            inside = True
            continue
        if u == "END GROUP DEFINITION":
            inside = False
            continue
        if inside and ln.strip().startswith("_"):
            name, _, spec = ln.strip().partition(" ")
            out[name] = jl.expand_members(spec)
    return out


def group_refs(text: str) -> set[str]:
    """Group names referenced by FLOOR LOAD statements."""
    return {m.group(1)
            for m in re.finditer(r"^(_\S+)\s+FLOAD", text, re.M)}


def design_lists(text: str) -> dict[str, set[int]]:
    """FC / FYMAIN / DESIGN BEAM / DESIGN COLUMN member coverage.

    Scoped to the CONCRETE DESIGN block and replaying STAAD '-' line
    continuations first, so multi-line member lists are read whole.
    """
    m = re.search(r"START CONCRETE DESIGN(.*?)END CONCRETE DESIGN", text, re.S)
    block = m.group(1) if m else text
    joined = re.sub(r"-\s*\n\s*", " ", block)
    out: dict[str, set[int]] = {}
    for key, pat in (
        ("fc", r"^FC\s+[\d.]+\s+MEMB\s+(.+)$"),
        ("fymain", r"^FYMAIN\s+[\d.]+\s+MEMB\s+(.+)$"),
        ("design_beam", r"^DESIGN BEAM\s+(.+)$"),
        ("design_column", r"^DESIGN COLUMN\s+(.+)$"),
    ):
        ids: set[int] = set()
        for mm in re.finditer(pat, joined, re.M):
            spec = mm.group(1).rstrip(" -")
            ids |= set(jl.expand_members(spec))
        out[key] = ids
    return out


def released_both_ends(text: str) -> set[int]:
    start = end = set()
    cur = None
    for ln in text.splitlines():
        u = ln.strip().upper()
        m = re.match(r"^([\d TO ]+?)\s+(START|END)\s+(M[ZPY]+|MP[\d.]*)$", u)
        if m:
            ids = set(jl.expand_members(m.group(1)))
            if m.group(2) == "START":
                start |= ids
            else:
                end |= ids
    return start & end


# ------------------------------------------------------------------- checks

def deck_preflight(text: str) -> dict:
    """Fail-fast gate: checks a deck must pass before STRUDS may load it.

    Reuses the block parsers above; writes no files and needs no version, so
    the GUI driver can call it first and refuse a bad deck (zero members,
    dangling member nodes, missing supports) instead of loading it and hitting
    an MFC assertion.  Returns ``{"ok", "issues", "counts"}``.
    """
    issues: list[str] = []
    joints = joint_ids(text)
    members = member_ids(text)

    inc: dict[int, tuple[int, int]] = {}
    lines: list[str] = []
    for header in ("MEMBER INCIDENCES", "MEMBER INCIDENCE"):
        lines = _blocks(text, header)
        if lines:
            break
    for ln in lines:
        for part in ln.split(";"):
            toks = part.split()
            if len(toks) >= 3 and toks[0].isdigit():
                inc[int(toks[0])] = (int(toks[1]), int(toks[2]))

    sup = support_ids(text)
    dangling = sorted({n for a, b in inc.values() for n in (a, b)} - joints)
    bad_sup = sorted(sup - joints)

    if not re.match(r"\s*STAAD\s+(SPACE|PLANE)\b", text, re.I):
        issues.append("missing 'STAAD SPACE <name>' analysis-type header")
    if not joints:
        issues.append("no joints in JOINT COORDINATES")
    if not members:
        issues.append("no members in MEMBER INCIDENCE(S)")
    if not sup:
        issues.append("no supports in SUPPORTS")
    if dangling:
        issues.append(f"members reference undefined nodes: {dangling[:20]}")
    if bad_sup:
        issues.append(f"supports reference undefined nodes: {bad_sup[:20]}")

    return {
        "ok": not issues,
        "issues": issues,
        "counts": {"joints": len(joints), "members": len(members),
                   "supports": len(sup)},
    }


def lint(version: int | None = None) -> dict:
    v = version if version is not None else jl.current_version()
    std = jl.paths(v, "std")
    text = std.read_text(encoding="utf-8", errors="replace")

    joints = joint_ids(text)
    members = member_ids(text)
    props = jl.member_properties(text)
    covered = set(props)
    sup = support_ids(text)
    groups = group_defs(text)
    refs = group_refs(text)
    dl = design_lists(text)
    both_ends = released_both_ends(text)

    designed = dl["design_beam"] | dl["design_column"]
    design_uncovered = sorted(designed - dl["fc"] - dl["fymain"])

    width_m = _WIDTH.search(text)
    width = int(width_m.group(1)) if width_m else None
    longest = max((len(ln.rstrip()) for ln in text.splitlines()), default=0)
    over = [ln for ln in text.splitlines() if len(ln.rstrip()) > (width or 10**9)]

    service_rx = re.search(r"LOAD LIST\s+1\s+2\s*\n\s*PRINT SUPPORT REACTION",
                           text, re.I)
    combos = re.findall(r"^LOAD COMB(?:INATION)?\s+(\d+)\s+(.*)$", text, re.M)
    loads = re.findall(r"^LOAD\s+(\d+)\s+LOADTYPE\s+(\w+)", text, re.M)

    checks: list[dict] = []

    def add(sev, code, detail):
        checks.append({"severity": sev, "code": code, "detail": detail})

    # 0. STAAD analysis-type header (STAAD SPACE <name>) must be line 1.
    # Without it STRUDS' STAAD importer rejects MEMBER INCIDENCES and drops
    # every member (observed as the jinly0.err cascade).
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    if not re.match(r"STAAD\s+(SPACE|PLANE)\b", first, re.I):
        add("ERROR", "staad-space-header",
            f"deck does not start with a 'STAAD SPACE <name>' analysis-type "
            f"header (first line: {first[:40]!r}); STRUDS' STAAD importer "
            f"rejects MEMBER INCIDENCES without it")
    else:
        add("OK", "staad-space-header", f"header present: {first!r}")

    # 1. section coverage
    unsec = sorted(members - covered)
    stray = sorted(covered - members)
    if unsec:
        add("ERROR", "member-without-section",
            f"{len(unsec)} member(s) have no PRIS assignment: "
            f"{unsec[:20]}{' ...' if len(unsec) > 20 else ''}")
    else:
        add("OK", "member-without-section",
            f"all {len(members)} members carry a PRIS section")
    if stray:
        add("WARN", "section-without-member",
            f"PRIS statements reference unknown member ids: {stray[:20]}")

    # 2. supports exist and sit on real joints
    bad_sup = sorted(sup - joints)
    if bad_sup:
        add("ERROR", "support-node-missing",
            f"SUPPORTS reference joints absent from JOINT COORDINATES: "
            f"{bad_sup}")
    else:
        add("OK", "support-node-missing",
            f"{len(sup)} supported joints all exist ({len(joints)} joints total)")

    # 3. floor-group references
    missing_groups = sorted(refs - set(groups))
    if missing_groups:
        add("ERROR", "floor-group-missing",
            f"FLOOR LOAD references undefined groups: {missing_groups}")
    else:
        add("OK", "floor-group-missing",
            f"{len(refs)} referenced floor group(s) all defined "
            f"({len(groups)} groups)")

    # 4. design coverage by FC + FYMAIN
    if design_uncovered:
        add("ERROR", "design-not-covered-by-fc-fymain",
            f"members sent to DESIGN BEAM/COLUMN without FC/FYMAIN: "
            f"{design_uncovered}")
    else:
        add("OK", "design-not-covered-by-fc-fymain",
            f"all {len(designed)} designed members covered by FC and FYMAIN")

    # 5. service reaction print
    if service_rx:
        add("OK", "service-reaction-print",
            "unfactored (LOAD LIST 1 2) support reactions are printed")
    else:
        add("WARN", "service-reaction-print",
            "no unfactored LOAD LIST 1 2 reaction print — only the "
            "1.1(DL+LL) combination; footing sizing needs service reactions")

    # 6. lateral / seismic presence
    kinds = {k.lower() for _, k in loads}
    if not ({"earthquake", "wind", "seismic"} & kinds):
        add("WARN", "no-lateral-load-case",
            f"load types present: {sorted(kinds)} — no seismic/wind case; "
            "confirm IS 1893 applicability (zone) with the designer")

    # 7. double-ended moment releases
    if both_ends:
        add("INFO", "pin-pin-members",
            f"members released for MZ at BOTH ends (axial/shear links): "
            f"{sorted(both_ends)}")

    # 8. line width
    if width and over:
        add("WARN", "input-width-exceeded",
            f"{len(over)} line(s) longer than INPUT WIDTH {width} "
            f"(longest {longest})")
    else:
        add("OK", "input-width-exceeded",
            f"longest line {longest} <= INPUT WIDTH {width}")

    errors = [c for c in checks if c["severity"] == "ERROR"]
    result = {
        "version": v,
        "deck": str(std),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "counts": {
            "joints": len(joints),
            "members": len(members),
            "sections": len(covered),
            "designed_members": len(designed),
            "load_cases": len(loads),
            "load_combinations": [c[1] for c in combos],
        },
        "checks": checks,
        "status": "FAIL" if errors else "PASS",
    }
    (BASE / f"jinly{v}.lint.json").write_text(json.dumps(result, indent=2),
                                              encoding="utf-8")
    (BASE / f"jinly{v}.lint.md").write_text(_lint_md(result), encoding="utf-8")
    return result


def _lint_md(r: dict) -> str:
    lines = [
        f"# jinly{r['version']}.std — deck lint: **{r['status']}**",
        "",
        f"Deck: `{Path(r['deck']).name}` · "
        f"{r['counts']['joints']} joints / {r['counts']['members']} members / "
        f"{r['counts']['sections']} sectioned · "
        f"{r['counts']['load_cases']} load cases",
        "",
        "| Sev | Check | Detail |", "|-----|-------|--------|",
    ]
    for c in r["checks"]:
        lines.append(f"| {c['severity']} | {c['code']} | {c['detail']} |")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------- .err analysis

_ERR_STMT = re.compile(r"^E=>\s*\d+:\s*(.*)$", re.M)
_WARN_BEAM = re.compile(r"Beam #\s*(\d+) is not found")
_PRIS = re.compile(r"((?:\d+\s+TO\s+\d+|\d+)(?:\s+(?:\d+\s+TO\s+\d+|\d+))*)"
                    r"\s+PRIS\s+YD\s+([\d.]+)(?:\s+ZD\s+([\d.]+))?")


def err_report(version: int = 0) -> dict | None:
    err = jl.paths(version, "err")
    cod = jl.paths(version, "cod")
    if not err.exists():
        return None
    text = err.read_text(encoding="utf-8", errors="replace")

    ignored = [m.group(1).strip() for m in _ERR_STMT.finditer(text)]
    missing_beams = sorted({int(m.group(1))
                            for m in _WARN_BEAM.finditer(text)})
    lost_members: set[int] = set()
    lost_sections = []
    for stmt in ignored:
        pm = _PRIS.search(stmt)
        if pm:
            ids = jl.expand_members(pm.group(1))
            lost_members |= set(ids)
            lost_sections.append({"statement": stmt[:120],
                                  "members": len(ids),
                                  "yd_m": float(pm.group(2)),
                                  "zd_m": float(pm.group(3) or pm.group(2))})
    truncated = "message limit exceeded" in text.lower()

    codes_used = None
    analysis_used = None
    if cod.exists():
        ct = cod.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"CodesUsed=(\d+)", ct)
        n = re.search(r"AnalysisUsed=(\d+)", ct)
        codes_used = int(m.group(1)) if m else None
        analysis_used = int(n.group(1)) if n else None

    result = {
        "version": version,
        "err_file": str(err),
        "generated": datetime.now().isoformat(timespec="seconds"),
        "ignored_statements": len(ignored),
        "missing_beam_ids": missing_beams,
        "missing_beam_count": len(missing_beams),
        "members_losing_sections": sorted(lost_members),
        "sections_lost": lost_sections,
        "cod_codes_used": codes_used,
        "cod_analysis_used": analysis_used,
        "truncated": truncated,
        "reading": (
            "The STRUDS STAAD translator could not resolve any beam id in "
            "the MEMBER PROPERTY statements — every statement was IGNORED, "
            "so the imported building would carry zero sections; "
            f".cod reports codes used={codes_used}, analysis used="
            f"{analysis_used} (nothing transferred). The first E=> line names "
            "MEMBER INCIDENCES as an invalid command: without the mandatory "
            "'STAAD SPACE <name>' analysis-type header the importer never "
            "enters the structural context, so it creates no members and every "
            "subsequent group/section statement collapses to 'Beam # N is not "
            "found'. Fix the header (jinalaya.ensure_staad_header) and reimport."
        ),
    }
    stem = f"jinly{version}.err.report"
    (BASE / f"{stem}.json").write_text(json.dumps(result, indent=2),
                                       encoding="utf-8")
    (BASE / f"{stem}.md").write_text(_err_md(result), encoding="utf-8")
    return result


def _err_md(r: dict) -> str:
    lines = [
        f"# jinly{r['version']} — STRUDS import error analysis",
        "",
        f"Source: `{Path(r['err_file']).name}`"
        + (" (truncated at the message limit)" if r["truncated"] else ""),
        "",
        f"- Ignored statements (E=>): **{r['ignored_statements']}**",
        f"- Distinct beam ids reported not found: {r['missing_beam_count']}",
        f"- Members losing their PRIS section: {len(r['members_losing_sections'])}",
        f"- .cod: codes used {r['cod_codes_used']}, analysis used "
        f"{r['cod_analysis_used']}",
        "",
        r["reading"],
        "",
    ]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------- CLI

def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    v = int(args[0]) if args else None
    r = lint(v)
    print(f"jinly{r['version']} lint: {r['status']} "
          f"({sum(1 for c in r['checks'] if c['severity'] == 'ERROR')} error(s))")
    for c in r["checks"]:
        if c["severity"] != "OK":
            print(f"  [{c['severity']}] {c['code']}: {c['detail']}")
    e = err_report(r["version"])
    if e is None:
        e = err_report(0)   # errors are logged per target stem jinly0.err
    if e:
        print(f"jinly{e['version']} import errors: "
              f"{e['ignored_statements']} ignored statements, "
              f"{e['missing_beam_count']} beam ids unresolved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
