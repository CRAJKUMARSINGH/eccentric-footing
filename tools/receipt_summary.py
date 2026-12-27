"""Emit a markdown CI summary from run receipts.

Usage: python tools/receipt_summary.py runs/ --out summary.md
Reads every ``*/receipt.json`` under the given roots and tabulates
run_id, phase, code, code_name, message.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def collect(roots: list[Path]) -> list[dict]:
    rows = []
    for root in roots:
        for receipt in sorted(root.rglob("receipt.json")):
            try:
                data = json.loads(receipt.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            data["_path"] = str(receipt)
            rows.append(data)
    return rows


def render(rows: list[dict]) -> str:
    if not rows:
        return "# Run receipts\n\nNo receipts found.\n"
    lines = ["# Run receipts", "",
             "| run | phase | code | name | message |",
             "|---|---|---|---|---|"]
    for r in rows:
        msg = str(r.get("message", "")).replace("|", "\\|")[:120]
        lines.append(f"| {r.get('run_id', '?')} | {r.get('phase', '?')} "
                     f"| {r.get('code', '?')} | {r.get('code_name', '?')} "
                     f"| {msg} |")
    fails = sum(1 for r in rows if r.get("code"))
    lines += ["", f"Total: {len(rows)} receipts, {fails} non-OK."]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("roots", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    text = render(collect(args.roots))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
