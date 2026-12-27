#!/usr/bin/env python3
"""Generate peb/sections.py and peb/anchors.py from the CSVs.

    python -m tools.gen_peb_sections            # write
    python -m tools.gen_peb_sections --check    # exit 1 if stale

Output is deterministic: rows sorted by designation, floats via repr, header
carries a digest of the source CSV and no timestamp. `P02` compares the rendered
text against the committed file byte for byte.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import sys
from pathlib import Path

from tools._gate import ROOT, fail, ok

SECTIONS_CSV = ROOT / "peb" / "sections_is800.csv"
ANCHORS_CSV = ROOT / "peb" / "anchors.csv"
SECTIONS_PY = ROOT / "peb" / "sections.py"
ANCHORS_PY = ROOT / "peb" / "anchors.py"

SECTION_FIELDS = ("b_mm", "d_mm", "tf_mm", "tw_mm", "area_mm2",
                  "ixx_mm4", "zxx_mm3", "zyy_mm3", "ryy_mm", "fy_mpa")
ANCHOR_FIELDS = ("d_mm", "hef_mm", "capacity_shear_kn", "capacity_tension_kn")

HEADER = '''"""{title}

GENERATED from {source} — do not edit. Regenerate with
`python -m tools.gen_peb_sections`; `gate_peb` P02 fails while this file is stale.

source-sha256: {digest}
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class {cls}:
    designation: str
{fields}
    source: str
    page: str
    verified: bool


{const}: dict[str, {cls}] = {{
{rows}}}


def get(designation: str) -> {cls}:
    try:
        return {const}[designation]
    except KeyError:
        raise KeyError(
            f"{{designation!r}} not in the library — see peb/{source}"
        ) from None


def unverified() -> frozenset[str]:
    return frozenset(k for k, v in {const}.items() if not v.verified)
'''


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path.name}: no rows")
    return rows


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _num(value: str, where: str) -> str:
    try:
        return repr(float(value))
    except ValueError:
        raise ValueError(f"{where}: {value!r} is not a number") from None


def _render(path: Path, fields: tuple[str, ...], cls: str, const: str,
            title: str) -> str:
    rows = sorted(_rows(path), key=lambda r: r["designation"])
    seen: set[str] = set()
    body = []
    for row in rows:
        name = row["designation"].strip()
        if not name or name in seen:
            raise ValueError(f"{path.name}: blank or duplicate {name!r}")
        seen.add(name)
        if not row["source"].strip() or not row["page"].strip():
            raise ValueError(f"{path.name}: {name} missing source or page")
        nums = ", ".join(f"{f}={_num(row[f], name)}" for f in fields)
        body.append(
            f'    {name!r}: {cls}(designation={name!r}, {nums},\n'
            f'        source={row["source"].strip()!r}, page={row["page"].strip()!r},\n'
            f'        verified={bool(row["verified_by"].strip())}),'
        )
    field_defs = "\n".join(f"    {f}: float" for f in fields)
    return HEADER.format(
        title=title, source=path.name, digest=_digest(path), cls=cls,
        const=const, fields=field_defs, rows="\n".join(body),
    )


def render_sections(rows: list[dict[str, str]] | None = None) -> str:
    return _render(SECTIONS_CSV, SECTION_FIELDS, "Section", "SECTIONS",
                   "IS 800 rolled sections. Mill dimensions, not design values.")


def render_anchors(rows: list[dict[str, str]] | None = None) -> str:
    return _render(ANCHORS_CSV, ANCHOR_FIELDS, "Anchor", "ANCHORS",
                   "Cast-in anchors. Plate-edge capacity only (see AUDIT-PACK).")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--check", action="store_true")
    g.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)
    try:
        pairs = ((SECTIONS_PY, render_sections()), (ANCHORS_PY, render_anchors()))
    except ValueError as exc:
        return fail(str(exc))
    if args.write:
        for path, text in pairs:
            path.write_text(text, encoding="utf-8")
        return ok(f"wrote {', '.join(p.name for p, _ in pairs)}")
    stale = [p.name for p, text in pairs
             if not p.exists() or p.read_text(encoding="utf-8") != text]
    return fail(f"stale: {', '.join(stale)}") if stale else ok("generated files in sync")


if __name__ == "__main__":
    sys.exit(main())
