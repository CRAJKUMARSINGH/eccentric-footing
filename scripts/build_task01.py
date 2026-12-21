#!/usr/bin/env python3
"""Build the TASK-01 5-storey RCC frame deck (Phase A+B+C).

Deterministic assembler — reproduces ``02_model/task01_full.std``::

    brief (01_brief/building_spec.json)
      -> design-projects/rajat-villa/jinalaya/building.build_spec        (grid x levels -> joints/members)
      -> design-projects/rajat-villa/jinalaya/generate_design.build_deck (base STAAD/STRUDS deck)
      -> + DEFINE MATERIAL (M25, IS 456 E = 5000√fck)
      -> + design-projects/rajat-villa/jinalaya/loads.load_block         (DL/LL per-beam tributary, IS 875)
      -> + design-projects/rajat-villa/jinalaya/seismic.seismic_block    (IS 1893-1, Zone III, SMRF)
      -> + design-projects/rajat-villa/jinalaya/wind.wind_block          (IS 875-3, 39 m/s Terrain 2)
      -> + gravity combos 3/4 + lateral combos 7-14, 17-20

Outputs (TASK-01 project folder only)::

    01_brief/building_spec.json
    02_model/task01.spec.json
    02_model/task01.std        (gravity only)
    02_model/task01_full.std   (gravity + seismic + wind)

Run from the repo root::

    python scripts/build_task01.py            # write decks
    python scripts/build_task01.py --check    # verify reproducibility (diff)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "design-projects/rajat-villa/jinalaya"))

import building as bmod       # noqa: E402
import loads as loads_mod     # noqa: E402
import seismic as seis_mod    # noqa: E402
import wind as wind_mod       # noqa: E402
import generate_design as gd  # noqa: E402
import jinly_lint             # noqa: E402

TASK01 = Path(r"F:\BUILDING DESIGN PROJECTS\TASK-01")

MATERIAL_BLOCK = """\
DEFINE MATERIAL START
ISOTROPIC CONCRETE
E 2.500000E+007
POISSON 0.17
DENSITY 25
ALPHA 1e-005
DAMP 0.05
TYPE CONCRETE
STRENGTH FCU 25000
END DEFINE MATERIAL
"""

GRAVITY_COMBOS = """\
LOAD COMBINATION 3 1.5(DL+LL)
1 1.5 2 1.5
LOAD COMBINATION 4 1.2(DL+LL)
1 1.2 2 1.2
"""

ANALYSIS_TAIL = """\
PERFORM ANALYSIS
LOAD LIST 1 2
PRINT SUPPORT REACTION ALL
CHANGE
LOAD LIST 1 2 3 4 7 TO 14 17 TO 20
PRINT SUPPORT REACTION ALL
CHANGE
PERFORM ANALYSIS
PRINT ANALYSIS RESULTS
FINISH
"""


def brief_path() -> Path:
    return TASK01 / "01_brief" / "building_spec.json"


def load_brief() -> dict:
    p = brief_path()
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else bmod.default_brief()


def base_deck(spec: dict) -> str:
    """Geometry deck with material block; no analysis tail."""
    spec = dict(spec)
    spec["analysis"] = {"perform": False, "print_results": False}
    deck = gd.build_deck(spec)
    head, sep, tail = deck.partition("CONSTANTS")
    return head + MATERIAL_BLOCK + sep + tail


def gravity_deck(spec: dict, brief: dict) -> str:
    """Geometry + material + DL/LL only (STRUDS-safe gravity model)."""
    deck = base_deck(spec)
    pre, sep, post = deck.partition("FINISH")
    body = loads_mod.load_block(brief)
    return pre + body + "PERFORM ANALYSIS\nPRINT ANALYSIS RESULTS\n" + sep + post


def full_deck(spec: dict, brief: dict) -> str:
    """Geometry + material + DL/LL + IS 1893 seismic + IS 875-3 wind."""
    deck = base_deck(spec)
    pre, sep, post = deck.partition("FINISH")
    body = (
        seis_mod.seismic_define()
        + wind_mod.wind_define()
        + loads_mod.load_block(brief)
        + seis_mod.seismic_load_cases()
        + wind_mod.wind_load_cases()
        + GRAVITY_COMBOS
        + seis_mod.seismic_combinations()
        + wind_mod.wind_combinations()
        + ANALYSIS_TAIL
    )
    return pre + body + sep + post


def write_outputs(spec: dict, brief: dict) -> dict[str, Path]:
    for d in ("01_brief", "02_model"):
        (TASK01 / d).mkdir(parents=True, exist_ok=True)
    brief_path().write_text(json.dumps(brief, indent=2), encoding="utf-8")
    spec_path = TASK01 / "02_model" / "task01.spec.json"
    spec_path.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    out = {
        "gravity": TASK01 / "02_model" / "task01.std",
        "full": TASK01 / "02_model" / "task01_full.std",
    }
    out["gravity"].write_text(gravity_deck(spec, brief), encoding="utf-8")
    out["full"].write_text(full_deck(spec, brief), encoding="utf-8")
    return out


def check(spec: dict, brief: dict) -> int:
    """Regenerate in memory and diff against the files on disk."""
    ok = True
    for key, text in (("gravity", gravity_deck(spec, brief)),
                      ("full", full_deck(spec, brief))):
        p = TASK01 / "02_model" / ("task01.std" if key == "gravity"
                                   else "task01_full.std")
        disk = p.read_text(encoding="utf-8") if p.exists() else ""
        if disk == text:
            print(f"{p.name}: reproducible")
        else:
            ok = False
            print(f"{p.name}: DIFFERS from regenerated deck")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true",
                    help="verify on-disk decks match regeneration")
    args = ap.parse_args(argv)

    brief = load_brief()
    spec = bmod.build_spec(brief)

    if args.check:
        return check(spec, brief)

    out = write_outputs(spec, brief)
    for name, p in out.items():
        pre = jinly_lint.deck_preflight(p.read_text(encoding="utf-8"))
        status = "lint-ok" if pre.get("ok") else f"lint-FAIL {pre.get('issues')}"
        print(f"{p}  joints={len(spec['joints'])} "
              f"members={len(spec['members'])}  {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
