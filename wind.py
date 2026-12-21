"""IS 875 (Part 3):2015 wind lateral-load block for a regular RCC frame deck.

Phase C (TASK-01) of the app-versatility roadmap: emit a STAAD
``DEFINE WIND LOAD`` block plus the WL-X / WL-Z load cases and a couple of
tentative gravity+wind combinations, in the statement style used by the
JINLY design decks (``JINLY/05_design/JINLY2.STD``).

TASK-01 defaults: basic wind speed Vb = 39 m/s, terrain category 2.

IMPORTANT — the STAAD wind block is an APPROXIMATION.  STAAD derives member
pressures from the exposure block below; the exposed areas and the
k1.k2.k3.k4.ka factors must be confirmed before the deck is issued.  The
``terrain`` -> ``LR`` factor map below is a first-cut proxy, not a code
computation.

All output is deterministic (no timestamps) so it can be diffed and locked
down by tests.

CLI
    python design-projects/rajat-villa/jinalaya/wind.py                     # TASK-01 defaults
    python design-projects/rajat-villa/jinalaya/wind.py --vb 39.0 --terrain 2
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

# terrain category -> longitudinal (h <= 10 m) velocity factor proxy (k2-ish)
_TERRAIN_LR = {1: 1.05, 2: 1.0, 3: 0.91, 4: 0.80}


def wind_define(vb: float = 39.0, terrain: int = 2,
                lrfactor: float | None = None, x_coeff: float = 1.0,
                z_coeff: float = 1.0) -> str:
    """Return the STAAD ``DEFINE WIND LOAD`` block, with a ``$`` header.

    ``vb`` is the basic wind speed (m/s), ``terrain`` the IS 875-3 terrain
    category.  ``lrfactor`` overrides the terrain-derived ``LR`` proxy;
    ``x_coeff``/``z_coeff`` are the X / Z exposure coefficients.

    The block is an approximation — the k1.k2.k3.k4.ka factors and exposed
    areas must be confirmed before issue.
    """
    lr = _TERRAIN_LR.get(terrain, 1.0) if lrfactor is None else lrfactor
    return (
        "$ ===== IS 875 (Part 3):2015 WIND LOAD DEFINITION (TASK-01) =====\n"
        f"$ Basic wind speed Vb = {vb:.1f} m/s; terrain category {terrain}.\n"
        "$ STAAD-derived member pressures are an approximation; the\n"
        "$ k1.k2.k3.k4.ka factors and exposed areas must be confirmed.\n"
        "DEFINE WIND LOAD\n"
        "TYPE 1\n"
        f"INT {vb:.1f} LR {lr:.2f}\n"
        f"X {x_coeff:.2f} Z {z_coeff:.2f}\n"
        "END DEFINE WIND LOAD\n"
    )


def wind_load_cases(case_x: int = 15, case_z: int = 16) -> str:
    """Return the WL-X / WL-Z ``LOAD ... LOADTYPE WIND`` load cases.

    Numbered 15/16 by default so they do not collide with the seismic
    cases 5/6.
    """
    return (
        f"$ ===== IS 875-3 wind load cases {case_x} (WL-X) / "
        f"{case_z} (WL-Z) =====\n"
        f"LOAD {case_x} LOADTYPE WIND TITLE WL X\n"
        "WIND LOAD X 1.0\n"
        f"LOAD {case_z} LOADTYPE WIND TITLE WL Z\n"
        "WIND LOAD Z 1.0\n"
    )


def wind_combinations(dl: int = 1, ll: int = 2, wlx: int = 15, wlz: int = 16,
                      start: int = 17) -> str:
    """Return tentative gravity+wind combinations (case numbers from 17).

    ``dl``/``ll`` are the DL and LL load-case ids (default 1 and 2);
    ``wlx``/``wlz`` are the WL-X / WL-Z case ids (default 15 and 16).
    """
    c = start
    return (
        f"$ ===== gravity + wind load combinations {start}-{start + 3} =====\n"
        f"LOAD COMBINATION {c} 1.2(DL+LL+WLX)\n"
        f"{dl} 1.2 {ll} 1.2 {wlx} 1.2\n"
        f"LOAD COMBINATION {c + 1} 1.2(DL+LL-WLX)\n"
        f"{dl} 1.2 {ll} 1.2 {wlx} -1.2\n"
        f"LOAD COMBINATION {c + 2} 1.2(DL+LL+WLZ)\n"
        f"{dl} 1.2 {ll} 1.2 {wlz} 1.2\n"
        f"LOAD COMBINATION {c + 3} 1.2(DL+LL-WLZ)\n"
        f"{dl} 1.2 {ll} 1.2 {wlz} -1.2\n"
    )


def wind_block(vb: float = 39.0, terrain: int = 2,
               lrfactor: float | None = None, x_coeff: float = 1.0,
               z_coeff: float = 1.0, case_x: int = 15, case_z: int = 16,
               dl: int = 1, ll: int = 2, start: int = 17) -> str:
    """define + load cases + combinations, concatenated."""
    return (
        wind_define(vb, terrain, lrfactor, x_coeff, z_coeff)
        + wind_load_cases(case_x, case_z)
        + wind_combinations(dl, ll, case_x, case_z, start)
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--vb", type=float, default=39.0)
    ap.add_argument("--terrain", type=int, default=2)
    args = ap.parse_args(argv)
    sys.stdout.write(wind_block(vb=args.vb, terrain=args.terrain))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
