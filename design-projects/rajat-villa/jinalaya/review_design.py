"""Jinalaya — design review & refinement engine (spec: CODE-JUNCTION/Ec deepseek.txt S3).

This is the module name the brief asks for. It is a thin, documented façade over
the existing review spine ([design_review.py]) — it does **not** re-implement the
parsing or the revision pass. What it adds is the machine-readable decision
object of Section 3.5::

    {"design_ok": bool, "reasons": [...], "recommended_revisions": [...]}

plus the PDF-report cross-check hook (Section 3.3) and the
``ENABLE_REVIEW_ENGINE`` feature flag (Section 6).

Pipeline
--------
    PDF design report  ──parse──►  pdj_report.json / DESIGN_REPORT_01.assessment.json
                                              │
                       review() ──────────────┴──────────────►  review_decision.json
                         │  design_review.verdict()  -> OK / CONDITIONAL / NOT OK
                         │  design_review.compare()  -> per-member section deltas
                         └─ design_ok == False  ──►  generate_design.py (Section 4)

CLI
    python design-projects/rajat-villa/jinalaya/review_design.py review [--version N] [--report pdj_report.json]
    python design-projects/rajat-villa/jinalaya/review_design.py cross-check [--version N]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jinalaya as jl  # noqa: E402
import design_review as dr  # noqa: E402

ENABLE_FLAG = "ENABLE_REVIEW_ENGINE"
BASE = Path(__file__).resolve().parent


def _enabled() -> bool:
    return os.environ.get(ENABLE_FLAG, "1") != "0"


def cross_check(version: int | None = None,
                report_json: Path | str | None = None) -> dict:
    """PDF-report values vs the jinlyN deck (Section 3.3).

    Reuses ``design_review.compare``: per-member PRIS section deltas between the
    parsed report (``pdj_report.json``) and the current deck.
    """
    return dr.compare(version=version, report_json=report_json)


def review(assessment: Path | str | None = None,
           version: int | None = None,
           report_json: Path | str | None = None,
           out_stem: str = "review_decision") -> dict:
    """Return the Section 3.5 decision object and write ``review_decision.json``.

    ``design_ok`` is true only for a clean verdict; ``CONDITIONAL`` (warnings that
    need sign-off) and ``NOT OK`` (blocking IR failures) both set it false, and
    the distinct ``status`` is preserved for the operator.
    """
    if not _enabled():
        raise RuntimeError(f"{ENABLE_FLAG}=0 — review engine disabled")

    v = dr.verdict(assessment)                       # writes jinly_verdict.{json,md}
    design_ok = v["status"] == "OK"

    reasons: list[str] = []
    if v["blocking_members"]:
        reasons.append(
            f"{v['counts']['FAIL']} member(s) exceed the IS 456 interaction limit "
            f"(IR > 1.0): {v['blocking_members']}")
    reasons += v["required_actions"]

    # recommended_revisions — actionable deltas for the Section 4 generator
    revisions: list[dict] = []
    cross: dict
    try:
        cmp = cross_check(version=version, report_json=report_json)
        for row in cmp["changed"]:
            revisions.append({
                "kind": "member",
                "member": row["member"],
                "was": [row["submitted_y_m"], row["submitted_z_m"]],
                "now": [row["revised_y_m"], row["revised_z_m"]],
                "detail": (f"ΔY {row['delta_y_mm']:+.1f} mm / "
                           f"ΔZ {row['delta_z_mm']:+.1f} mm"),
            })
        cross = {"baseline": cmp["baseline"], "deck": cmp["deck"],
                 "changed_members": cmp["counts"]["changed"]}
    except FileNotFoundError as exc:
        cross = {"skipped": str(exc)}

    result = {
        "design_ok": design_ok,
        "status": v["status"],
        "version": version,
        "reasons": reasons,
        "recommended_revisions": revisions,
        "counts": v["counts"],
        "blocking_members": v["blocking_members"],
        "cross_check": cross,
        "generated": datetime.now().isoformat(timespec="seconds"),
    }
    (BASE / f"{out_stem}.json").write_text(json.dumps(result, indent=2),
                                           encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    pr = sub.add_parser("review", help="verdict + decision object (Section 3.5)")
    pr.add_argument("assessment", nargs="?", default=None)
    pr.add_argument("--version", type=int, default=None)
    pr.add_argument("--report", dest="report_json", default=None,
                    help="parsed PDF report JSON (default: pdj_report.json)")

    pc = sub.add_parser("cross-check", help="PDF report vs deck section deltas")
    pc.add_argument("--version", type=int, default=None)
    pc.add_argument("--report", dest="report_json", default=None)

    args = ap.parse_args(argv)
    if args.cmd == "review":
        r = review(args.assessment, version=args.version,
                   report_json=args.report_json)
        print(f"design_ok={r['design_ok']}  status={r['status']}  "
              f"(FAIL={r['counts']['FAIL']} WARN={r['counts']['WARN']})")
        for reason in r["reasons"]:
            print(f"  - {reason}")
        print(f"{len(r['recommended_revisions'])} recommended revision(s)")
    else:
        r = cross_check(version=args.version, report_json=args.report_json)
        print(f"jinly{r['version']}: {r['counts']['changed']} member(s) differ "
              f"from {Path(r['baseline']).name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
