"""IS 1893-1:2016 seismic lateral-load block for a regular RCC frame deck.

Phase C (TASK-01) of the app-versatility roadmap: emit the proven IS 1893
``DEFINE 1893 LOAD`` definition, the EQ-X / EQ-Z load cases and the
gravity+seismic load combinations using exactly the statement syntax that is
already battle-tested by :mod:`Jinalaya.revise4` for the jinly4 deck.

TASK-01 defaults: seismic zone III (Z = 0.16), SMRF response reduction
R = 5.0, importance factor I = 1.2 (residential).  The jinly4 deck used
I = 1.5 for a temple, so ``i`` is exposed as a parameter here.

All output is deterministic (no timestamps) so it can be diffed and locked
down by tests.

CLI
    python design-projects/rajat-villa/jinalaya/seismic.py                      # TASK-01 defaults
    python design-projects/rajat-villa/jinalaya/seismic.py --zone 0.16 --rf 5.0 --i 1.2
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))


def seismic_define(zone: float = 0.16, rf: float = 5.0, i: float = 1.2,
                   ss: float = 1.0, st: float = 1.0, dm: float = 0.05,
                   dt: float = 1.0) -> str:
    """Return the IS 1893 ``DEFINE 1893 LOAD`` block, with a ``$`` header."""
    return (
        "$ ===== IS 1893-1:2016 SEISMIC LOAD DEFINITION (TASK-01) =====\n"
        f"$ Zone III, Z = {zone:.2f}, R = {rf:.1f} (SMRF), "
        f"I = {i:.1f} (residential).\n"
        "$\n"
        "DEFINE 1893 LOAD\n"
        f"ZONE {zone:.2f} RF {rf:.1f} I {i:.1f} SS {ss:.1f} ST {st:.1f} "
        f"DM {dm:.2f} DT {dt:.1f}\n"
        "END DEFINE 1893 LOAD\n"
    )


def seismic_load_cases(case_x: int = 5, case_z: int = 6) -> str:
    """Return the EQ-X / EQ-Z ``LOAD ... LOADTYPE SEISMIC`` load cases."""
    return (
        f"$ ===== IS 1893 seismic load cases {case_x} (EQ-X) / "
        f"{case_z} (EQ-Z) =====\n"
        f"LOAD {case_x} LOADTYPE SEISMIC TITLE EQ X\n"
        "1893 LOAD X 1.0\n"
        f"LOAD {case_z} LOADTYPE SEISMIC TITLE EQ Z\n"
        "1893 LOAD Z 1.0\n"
    )


def seismic_combinations(dl: int = 1, ll: int = 2, eqx: int = 5,
                         eqz: int = 6) -> str:
    """Return the IS 1893 gravity+seismic combinations (case numbers 7-14).

    ``dl``/``ll`` are the DL and LL load-case ids (default 1 and 2);
    ``eqx``/``eqz`` are the EQ-X / EQ-Z case ids (default 5 and 6).
    """
    return (
        "$ ===== IS 1893 gravity + seismic load combinations 7-14 =====\n"
        "LOAD COMBINATION 7 1.5(DL+EQX)\n"
        f"{dl} 1.5 {eqx} 1.5\n"
        "LOAD COMBINATION 8 1.5(DL-EQX)\n"
        f"{dl} 1.5 {eqx} -1.5\n"
        "LOAD COMBINATION 9 1.5(DL+EQZ)\n"
        f"{dl} 1.5 {eqz} 1.5\n"
        "LOAD COMBINATION 10 1.5(DL-EQZ)\n"
        f"{dl} 1.5 {eqz} -1.5\n"
        "LOAD COMBINATION 11 1.2(DL+LL+EQX)\n"
        f"{dl} 1.2 {ll} 1.2 {eqx} 1.2\n"
        "LOAD COMBINATION 12 1.2(DL+LL-EQX)\n"
        f"{dl} 1.2 {ll} 1.2 {eqx} -1.2\n"
        "LOAD COMBINATION 13 1.2(DL+LL+EQZ)\n"
        f"{dl} 1.2 {ll} 1.2 {eqz} 1.2\n"
        "LOAD COMBINATION 14 1.2(DL+LL-EQZ)\n"
        f"{dl} 1.2 {ll} 1.2 {eqz} -1.2\n"
    )


def seismic_block(zone: float = 0.16, rf: float = 5.0, i: float = 1.2,
                  ss: float = 1.0, st: float = 1.0, dm: float = 0.05,
                  dt: float = 1.0, case_x: int = 5, case_z: int = 6,
                  dl: int = 1, ll: int = 2) -> str:
    """define + load cases + combinations, concatenated."""
    return (
        seismic_define(zone, rf, i, ss, st, dm, dt)
        + seismic_load_cases(case_x, case_z)
        + seismic_combinations(dl, ll, case_x, case_z)
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--zone", type=float, default=0.16)
    ap.add_argument("--rf", type=float, default=5.0)
    ap.add_argument("--i", type=float, default=1.2)
    args = ap.parse_args(argv)
    sys.stdout.write(seismic_block(zone=args.zone, rf=args.rf, i=args.i))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
