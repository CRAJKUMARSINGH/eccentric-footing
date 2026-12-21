"""Jinalaya — one-command design-review runner.

Sequences the offline Jinalaya review spine into a single verdict artefact.
Nothing here is new analysis: it runs the existing modules in order and folds
their outputs into one rolled-up status, action list and artefact index, so a
reviewer has one command and one file to read.

  1. design_review.verdict()   submitted design: OK / NOT OK
  2. jinly_lint.err_report()   STRUDS import-loss analysis (jinly0.err)
  3. jinly_lint.lint()         deck structural self-checks for jinlyN.std
  4. design_review.compare()   submitted vs jinlyN section delta
  5. review_enrich.enrich()    fold every artefact into the enriched verdict

Output: ``jinly_review.{json,md}`` — one rolled-up status + the action list,
with pointers to each sub-artefact. Mirrors the manual review a design office
runs; the .std / assessment / report triplet is the input.

CLI
    python design-projects/rajat-villa/jinalaya/review_runner.py                 # latest deck
    python design-projects/rajat-villa/jinalaya/review_runner.py --version 2
    python design-projects/rajat-villa/jinalaya/review_runner.py --assessment PATH --json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import design_review as dr  # noqa: E402
import jinalaya as jl  # noqa: E402
import jinly_lint as lint_mod  # noqa: E402
import review_enrich as en  # noqa: E402


def overall_status(verdict_status: str, deck_lint: dict | None) -> str:
    """Roll the engineering verdict and the deck lint into one status.

    Any FAIL either way is blocking. A CONDITIONAL verdict, or a WARN in the
    deck lint, needs engineering sign-off. Otherwise the review is OK.
    """
    if verdict_status == "NOT OK" or (deck_lint or {}).get("status") == "FAIL":
        return "NOT OK"
    warns = any(c.get("severity") == "WARN"
                for c in (deck_lint or {}).get("checks", []))
    if verdict_status == "CONDITIONAL" or warns:
        return "CONDITIONAL"
    return "OK"


def review(version: int | None = None, assessment: Path | str | None = None,
           out_stem: str = "jinly_review") -> dict:
    """Run the whole spine and write the consolidated review artefact."""
    v = version if version is not None else jl.current_version()

    verdict = dr.verdict(assessment)
    err = lint_mod.err_report(0)          # STRUDS logs import errors per jinly0.err
    deck_lint = lint_mod.lint(v)

    cmp: dict | None = None
    cmp_error: str | None = None
    try:
        cmp = dr.compare(version=v)
    except FileNotFoundError as exc:      # deck absent for the requested version
        cmp_error = str(exc)

    enriched = en.enrich()                # reads jinly_verdict + jinly0.err.report

    status = overall_status(verdict["status"], deck_lint)
    required = list(enriched.get("required_actions")
                    or verdict.get("required_actions") or [])

    result = {
        "generated": datetime.now().isoformat(timespec="seconds"),
        "building": jl.BUILDING,
        "version": v,
        "status": status,
        "verdict": verdict["status"],
        "deck_lint": deck_lint["status"],
        "counts": {
            "fail_members": verdict["counts"]["FAIL"],
            "warn_findings": verdict["counts"]["WARN"],
            "changed_sections": cmp["counts"]["changed"] if cmp else None,
            "import_ignored_statements": err["ignored_statements"] if err else None,
        },
        "blocking_members": verdict["blocking_members"],
        "required_actions": required,
        "struds_import": ({
            "ignored_statements": err["ignored_statements"],
            "beam_ids_unresolved": err["missing_beam_count"],
        } if err else None),
        "artefacts": {
            "verdict": "jinly_verdict.json",
            "deck_lint": f"jinly{v}.lint.json",
            "compare": f"jinly{v}_compare.json" if cmp else None,
            "import_errors": "jinly0.err.report.json" if err else None,
            "enriched": "jinly_verdict_enriched.json",
        },
        "compare_note": cmp_error,
    }
    (BASE / f"{out_stem}.json").write_text(json.dumps(result, indent=2),
                                           encoding="utf-8")
    (BASE / f"{out_stem}.md").write_text(_md(result), encoding="utf-8")
    return result


def _md(r: dict) -> str:
    lines = [
        f"# Jinalaya — design review: **{r['status']}**",
        "",
        f"Building `{r['building']}` · deck version {r['version']}  ",
        f"Engineering verdict: **{r['verdict']}** · "
        f"deck lint: **{r['deck_lint']}**",
        "",
        f"- Blocking members: {r['blocking_members'] or 'none'}",
        f"- FAIL findings: {r['counts']['fail_members']}, "
        f"WARN findings: {r['counts']['warn_findings']}",
        f"- Section changes vs submitted: "
        f"{r['counts']['changed_sections']}"
        + ("" if r["counts"]["changed_sections"] is not None
           else f" (n/a: {r['compare_note']})"),
        "",
        "## Required actions",
        "",
    ]
    lines += [f"{i}. {a}" for i, a in enumerate(r["required_actions"], 1)]
    imp = r["struds_import"]
    if imp:
        lines += ["", "## STRUDS import status", "",
                  f"{imp['ignored_statements']} statements ignored, "
                  f"{imp['beam_ids_unresolved']} beam ids unresolved."]
    lines += ["", "## Artefacts", "", "| Role | File |", "|------|------|"]
    lines += [f"| {role} | `{name}` |" for role, name in r["artefacts"].items() if name]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--version", type=int, default=None,
                    help="deck version to lint/compare (default: latest)")
    ap.add_argument("--assessment", default=None,
                    help="submitted-design assessment JSON (default: bundled)")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--report", metavar="STEM", default="jinly_review",
                    help="output artefact stem (default: jinly_review)")
    args = ap.parse_args(argv)

    r = review(version=args.version, assessment=args.assessment,
               out_stem=args.report)
    if args.json:
        print(json.dumps(r, indent=2))
        return 0
    print(f"review: {r['status']} — verdict {r['verdict']}, "
          f"deck lint {r['deck_lint']}")
    print(f"  blocking members: {r['blocking_members'] or 'none'}")
    for a in r["required_actions"]:
        print(f"  - {a}")
    print(f"  -> {args.report}.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
