#!/usr/bin/env python3
"""Gate a STRUDS-dialect deck before it reaches file_first_import.

Exit codes: 0 clean, 1 ERROR findings, 2 unreadable/parse failure.
Never exits 5 (pytest owns that).

Dialect notes, taken from a real export (jinly3s.std) - do not "tidy" these:
  - keywords are plural: MEMBER INCIDENCES, JOINT COORDINATES
  - design blocks are `DESIGN BEAM -` followed by a `-`-continued id list
  - sections are `MEMBER PROPERTIES INDIAN` with PRI YD/ZD; there is no
    FC/FYMAIN section in this dialect
  - LOAD LIST is usually absent; LOAD n NAME and LOAD COMBINATION carry it
  - joint ids are non-contiguous and out of order
  - a member may appear in two property lines; STRUDS takes the last, so that
    is a WARN and the check must not assume uniqueness
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ERROR, WARN = "ERROR", "WARN"
DEFAULT_WIDTH = 79
Y_EPS = 1e-6
CAP = 5

# Section headers seen in the wild. Two dialects must parse cleanly:
#   STRUDS export : JOINT COORDINATES / MEMBER INCIDENCES /
#                   MEMBER PROPERTIES INDIAN ... PRI YD/ZD
#   STAAD native  : JOINT COORDINATE / MEMBER INCIDENCE /
#                   MEMBER PROPERTY AMERICAN ... PRIS YD/ZD,
#                   DEFINE 1893 LOAD ... END DEFINE blocks, '$' comments
SECTION = re.compile(
    r"^\s*(?:"
    r"STAAD\s+SPACE\b.*|"
    r"JOINT\s+COORDINATES?\b.*|"
    r"MEMBER\s+INCIDENCES?\b.*|"
    r"MEMBER\s+PROPERT(?:IES|Y)\b.*|"
    r"MEMBER\s+LOAD\b.*|JOINT\s+LOAD\b.*|ELEMENT\s+LOAD\b.*|"
    r"CONSTANTS\b.*|MATERIAL\b.*|"
    r"SUPPORTS?\b.*|"
    r"LOAD\s+COMBINATION\s+\d+.*|LOAD\s+LIST\b.*|LOAD\s+\d+\b.*|"
    r"LOAD\s+CASE\b.*|"
    r"PERFORM\b.*|PRINT\b.*|ANALYSIS\b.*|STEADY\s+STATE\b.*|"
    r"START\s+CONCRETE\s+DESIGN|END\s+CONCRETE\s+DESIGN|"
    r"DESIGN\s+(?:BEAM|COLUMN)\b.*|"
    r"DEFINE\b.*|END\s+DEFINE\b.*|"
    r"UNIT\b.*|INPUT\s+WIDTH\s+\d+.*|FINISH\b.*"
    r")\s*$"
)
COMMENT = re.compile(r"^\s*[$!*#]")
JOINT = re.compile(r"^(\d+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*$")
INCIDENCE = re.compile(r"^(\d+)\s+(\d+)\s+(\d+)\s*$")
IDSPEC = re.compile(
    r"^((?:\d+(?:\s+TO\s+\d+)?)(?:\s+\d+(?:\s+TO\s+\d+)?)*)\s+(.+)$"
)
YD = re.compile(r"\bYD\s+(-?[\d.]+)", re.I)
ZD = re.compile(r"\bZD\s+(-?[\d.]+)", re.I)


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str
    where: str
    msg: str


@dataclass
class Deck:
    path: Path
    header: str | None = None
    unit: str | None = None
    width: int = DEFAULT_WIDTH
    joints: dict[int, tuple[float, float, float]] = field(default_factory=dict)
    members: dict[int, tuple[int, int]] = field(default_factory=dict)
    supports: dict[int, str] = field(default_factory=dict)
    props: dict[int, tuple[float | None, float | None]] = field(default_factory=dict)
    design_beams: set[int] = field(default_factory=set)
    design_cols: set[int] = field(default_factory=set)
    load_cases: int = 0
    terminated: bool = False
    over_width: list[int] = field(default_factory=list)
    issues: list[Finding] = field(default_factory=list)


def expand(idspec: str) -> list[int]:
    """'1 TO 3 8' -> [1, 2, 3, 8]."""
    out, tok = [], idspec.split()
    i = 0
    while i < len(tok):
        if i + 2 < len(tok) and tok[i + 1].upper() == "TO":
            out.extend(range(int(tok[i]), int(tok[i + 2]) + 1))
            i += 3
        else:
            out.append(int(tok[i]))
            i += 1
    return out


def parse(path: Path) -> Deck:
    deck = Deck(path)
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    section, i = "", 0

    while i < len(lines):
        raw = lines[i]
        lineno = i + 1
        i += 1
        line = raw.rstrip()

        # Width is measured on the raw physical line, not the rstripped one:
        # only then does trailing padding count, which is the point.
        if len(raw) > deck.width:
            deck.over_width.append(lineno)
        if not line.strip():
            continue

        if COMMENT.match(line):
            continue
        if SECTION.match(line):
            head = line.strip().upper()
            if head.startswith("STAAD SPACE"):
                deck.header = line.strip()
                section = ""
            elif head.startswith("INPUT WIDTH"):
                deck.width = int(head.split()[-1])
            elif head.startswith("UNIT"):
                deck.unit = head
                section = ""
            elif head.startswith("JOINT COORDINATE"):
                section = "joint"
            elif head.startswith("MEMBER INCIDENCE"):
                section = "member"
            elif head.startswith("MEMBER PROPERT"):
                section = "prop"
            elif head.startswith("SUPPORT"):
                section = "support"
            elif head.startswith("LOAD COMBINATION"):
                section = "combo"
            elif head.startswith("LOAD LIST"):
                section = ""
            elif head.startswith("LOAD "):
                deck.load_cases += 1
                section = "load"
            elif head.startswith("DESIGN BEAM"):
                section = "design_beam"
            elif head.startswith("DESIGN COLUMN"):
                section = "design_col"
            elif head == "FINISH":
                deck.terminated = True
                section = ""
            else:
                section = ""
            continue

        # join '-' continuations before dispatch
        while line.rstrip().endswith("-") and i < len(lines):
            line = line.rstrip()[:-1] + " " + lines[i].strip()
            i += 1

        body = line.strip()
        if section == "joint":
            m = JOINT.match(body)
            if not m:
                deck.issues.append(Finding("joint-malformed", ERROR, f"L{lineno}", body[:40]))
                continue
            jid = int(m.group(1))
            if jid in deck.joints:
                deck.issues.append(Finding("joint-duplicate", ERROR, f"L{lineno}", f"joint {jid}"))
            deck.joints[jid] = (float(m.group(2)), float(m.group(3)), float(m.group(4)))
        elif section == "member":
            m = INCIDENCE.match(body)
            if not m:
                deck.issues.append(Finding("member-malformed", ERROR, f"L{lineno}", body[:40]))
                continue
            mid, j1, j2 = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if j1 == j2:
                deck.issues.append(
                    Finding("member-degenerate", ERROR, f"L{lineno}", f"member {mid}"))
            if mid in deck.members:
                deck.issues.append(
                    Finding("member-duplicate", ERROR, f"L{lineno}", f"member {mid}"))
            deck.members[mid] = (j1, j2)
        elif section == "prop":
            m = IDSPEC.match(body)
            if not m:
                deck.issues.append(Finding("prop-malformed", WARN, f"L{lineno}", body[:40]))
                continue
            ids, rest = expand(m.group(1)), m.group(2)
            yd, zd = YD.search(rest), ZD.search(rest)
            if not yd or not zd:
                deck.issues.append(Finding("prop-yzd-missing", WARN, f"L{lineno}", rest[:40]))
            for mid in ids:
                if mid in deck.props:
                    deck.issues.append(
                        Finding("member-prop-duplicate", WARN, f"L{lineno}",
                                f"member {mid} re-propertied (last wins)"))
                deck.props[mid] = (float(yd.group(1)) if yd else None,
                                   float(zd.group(1)) if zd else None)
        elif section == "support":
            m = IDSPEC.match(body)
            if not m:
                deck.issues.append(Finding("support-malformed", ERROR, f"L{lineno}", body[:40]))
                continue
            for jid in expand(m.group(1)):
                if jid in deck.supports:
                    deck.issues.append(
                        Finding("support-duplicate", WARN, f"L{lineno}", f"joint {jid}"))
                deck.supports[jid] = m.group(2).strip()
        elif section in ("design_beam", "design_col"):
            target = deck.design_beams if section == "design_beam" else deck.design_cols
            try:
                target.update(expand(body))
            except ValueError:
                deck.issues.append(Finding("design-malformed", ERROR, f"L{lineno}", body[:40]))

    return deck


def check(deck: Deck) -> list[Finding]:
    f: list[Finding] = list(deck.issues)

    if not deck.header:
        f.append(Finding("no-header", ERROR, "head", "no STAAD SPACE line"))
    if not deck.unit:
        f.append(Finding("no-unit", ERROR, "head", "no UNIT line"))
    elif "KNS" in deck.unit.upper():
        # jinly0s.std is a STRUDS round-trip export in KNS and re-imports
        # fine (jinly0s.bld exists) — warn, don't block.
        f.append(Finding("unit-kns", WARN, "unit", f"{deck.unit} - prefer KN"))
    elif "METER" not in deck.unit.upper():
        f.append(Finding("unit-not-metre", ERROR, "unit", deck.unit))
    if not deck.terminated:
        f.append(Finding("no-terminator", ERROR, "tail", "deck has no FINISH"))

    if not deck.joints:
        f.append(Finding("joint-empty", ERROR, "joints", "no joints"))
    if not deck.members:
        f.append(Finding("member-empty", ERROR, "members", "no members"))
    if not deck.supports:
        f.append(Finding("support-empty", ERROR, "supports", "no supports"))
    if not deck.load_cases:
        f.append(Finding("load-empty", ERROR, "loads", "no load cases"))
    if not deck.design_beams and not deck.design_cols:
        f.append(Finding("no-design", WARN, "design", "no concrete design block"))
    if not re.search(r"^\s*LOAD\s+LIST\b", deck.path.read_text(encoding="utf-8",
                                                                errors="replace"), re.M | re.I):
        f.append(Finding("load-list-missing", WARN, "loads", "no LOAD LIST"))

    for mid, (j1, j2) in deck.members.items():
        for j in (j1, j2):
            if j not in deck.joints:
                f.append(Finding("member-dangling", ERROR, f"member {mid}", f"joint {j} undefined"))

    for jid in deck.supports:
        if jid not in deck.joints:
            f.append(
                Finding("support-unknown-joint", ERROR, f"joint {jid}", "supported but undefined"))
            continue
        y = deck.joints[jid][1]
        if abs(y) > Y_EPS:
            f.append(Finding("support-y-nonzero", ERROR, f"joint {jid}",
                             f"Y={y:.3f} - shift not applied"))

    for mid in sorted(deck.design_beams):
        if mid not in deck.props:
            f.append(Finding("beam-uncovered", ERROR, f"member {mid}", "designed, no properties"))
        elif mid in deck.members:
            yd, zd = deck.props[mid]
            if yd is not None and zd is not None and yd < zd:
                f.append(Finding("beam-depth-lt-width", WARN, f"member {mid}",
                                 f"YD {yd} < ZD {zd}"))
    for mid in sorted(deck.design_cols):
        if mid not in deck.props:
            f.append(Finding("column-uncovered", ERROR, f"member {mid}", "designed, no properties"))

    for mid in sorted(deck.design_beams | deck.design_cols):
        if mid not in deck.members:
            f.append(Finding(
                "design-not-a-member", ERROR, f"member {mid}", "designed, not in incidences"))

    for lineno in deck.over_width:
        # STRUDS itself emits lines past INPUT WIDTH (jinly2s.std L495 = 85
        # chars, and jinly2s.bld imported fine) — WARN, not ERROR.
        f.append(Finding("over-width", WARN, f"L{lineno}", f"over {deck.width} chars"))
    return f


def gate(path: Path) -> list[Finding]:
    return check(parse(path))


def render(findings: list[Finding], cap: int = CAP) -> None:
    by: dict[str, list[Finding]] = {}
    for x in findings:
        by.setdefault(x.code, []).append(x)
    for code in sorted(by):
        group = by[code]
        for x in group[:cap]:
            print(f"  {x.severity} {code} {x.where}: {x.msg}")
        if len(group) > cap:
            print(f"  {code} ... (+{len(group) - cap} more)")


def load_accept(path: Path) -> set[str]:
    """Accepted finding codes. Coarse by design: accepting a code accepts every
    instance of it, same as design_baseline.json."""
    if not path.exists():
        return set()
    return {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("decks", nargs="+", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true", help="WARN also fails")
    ap.add_argument("--accept", type=Path, help="codes that do not fail")
    ap.add_argument("--write-baseline", type=Path, help="record current codes and exit")
    a = ap.parse_args()
    accepted = load_accept(a.accept) if a.accept else set()

    worst, report = 0, {}
    for path in a.decks:
        try:
            findings = gate(path)
        except OSError as exc:
            print(f"== {path.name}: UNREADABLE {exc}")
            worst = max(worst, 2)
            continue
        if a.write_baseline:
            codes = sorted({x.code for x in findings})
            a.write_baseline.parent.mkdir(parents=True, exist_ok=True)
            a.write_baseline.write_text(
                "# accepted deck findings - shrink only, never append casually\n"
                + "".join(f"{c}\n" for c in codes), encoding="utf-8")
            print(f"== {path.name}: baseline written ({len(codes)} codes) -> {a.write_baseline}")
            continue
        suppressed = [x for x in findings if x.code in accepted]
        errs = [x for x in findings if x.severity == ERROR and x.code not in accepted]
        warns = [x for x in findings if x.severity == WARN and x.code not in accepted]
        report[path.name] = {"errors": len(errs), "warns": len(warns),
                             "suppressed": len(suppressed),
                             "findings": [f"{x.severity} {x.code} {x.where}: {x.msg}"
                                          for x in findings]}
        print(f"== {path.name}: {len(errs)} ERROR, {len(warns)} WARN, "
              f"{len(suppressed)} accepted")
        render(errs + warns)
        if errs or (a.strict and warns):
            worst = max(worst, 1)
    if a.json:
        print(json.dumps(report, indent=2))
    return worst


if __name__ == "__main__":
    sys.exit(main())
