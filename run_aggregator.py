#!/usr/bin/env python3
"""Run-level aggregator — one index over every artefact of a run.

Each run lives in `output/runs/<run-id>/`. This module walks it, groups the
files by phase folder and writes `index.html` (DESIGN.md tokens, mono voice,
1 px rules, no shadows) plus `index.json`. Read-only over the artefacts; it
only writes the two index files.
"""
from __future__ import annotations

import argparse
import html
import json
from datetime import UTC, datetime
from pathlib import Path

PHASES = ("decode", "draft", "run", "list", "design", "aggregate")
SKIP = {"index.html", "index.json", "manifest.json"}

CSS = """
body{margin:0;background:#fafafa;color:#414141;font:16px/1.5 ui-monospace,Consolas,monospace}
header{border-bottom:1px solid #c1c1c1}
header .bar{max-width:1088px;margin:auto;padding:24px;border-left:2px solid #f35815}
h1{font-size:16px;font-weight:700;color:#000;margin:0}
main{max-width:1088px;margin:0 auto;padding:32px 24px 96px}
h2{font-size:16px;font-weight:700;color:#000;margin:32px 0 8px;
   border-bottom:1px dotted #c1c1c1;padding-bottom:4px}
table{width:100%;border-collapse:collapse}
th,td{text-align:left;padding:4px;border-bottom:1px solid #c1c1c1}
th{color:#737373;font-weight:700}
a{color:#0b6ec5}
.miss{color:#737373}
"""


def collect(run_dir: Path) -> dict:
    groups: dict[str, list[dict]] = {}
    for path in sorted(run_dir.rglob("*")):
        if not path.is_file() or path.name in SKIP:
            continue
        rel = path.relative_to(run_dir)
        phase = rel.parts[0] if len(rel.parts) > 1 else "root"
        groups.setdefault(phase, []).append({
            "name": str(rel), "bytes": path.stat().st_size,
            "mtime": datetime.fromtimestamp(path.stat().st_mtime, UTC).isoformat(timespec="seconds"),
        })
    receipts = run_dir / "receipts"
    return {
        "run": run_dir.name,
        "generated": datetime.now(UTC).isoformat(timespec="seconds"),
        "phases": [{"phase": p, "receipt": (receipts / f"{p}.json").exists(),
                    "files": groups.get(p, [])} for p in PHASES],
        "other": [{"phase": p, "files": f} for p, f in groups.items() if p not in PHASES],
    }


def to_html(data: dict) -> str:
    rows = []
    for block in data["phases"]:
        mark = "receipt present" if block["receipt"] else "no receipt"
        rows.append(f"<h2>{html.escape(block['phase'])} — <span class='miss'>{mark}</span></h2>")
        if not block["files"]:
            rows.append("<p class='miss'>no artefacts</p>")
            continue
        rows.append("<table><tr><th>Artefact</th><th>Bytes</th><th>Written</th></tr>")
        for item in block["files"]:
            rows.append(f"<tr><td><a href='{html.escape(item['name'])}'>"
                        f"{html.escape(item['name'])}</a></td>"
                        f"<td>{item['bytes']}</td><td>{item['mtime']}</td></tr>")
        rows.append("</table>")
    for block in data["other"]:
        rows.append(f"<h2>{html.escape(block['phase'])}</h2><table>")
        for item in block["files"]:
            rows.append(f"<tr><td><a href='{html.escape(item['name'])}'>"
                        f"{html.escape(item['name'])}</a></td><td>{item['bytes']}</td></tr>")
        rows.append("</table>")
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Run {html.escape(data['run'])}</title><style>{CSS}</style></head><body>"
            f"<header><div class='bar'><h1>RUN {html.escape(data['run'])}</h1></div></header>"
            f"<main><p>Aggregated {data['generated']}.</p>{''.join(rows)}</main></body></html>\n")


def aggregate(run_dir: Path) -> Path:
    data = collect(run_dir)
    index = run_dir / "index.html"
    index.write_text(to_html(data), encoding="utf-8")
    (run_dir / "index.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return index


def latest_run(root: Path = Path("output/runs")) -> Path | None:
    if not root.exists():
        return None
    dirs = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.name)
    return dirs[-1] if dirs else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("run_dir", nargs="?", type=Path)
    ap.add_argument("--latest", action="store_true")
    ap.add_argument("--root", type=Path, default=Path("output/runs"))
    args = ap.parse_args(argv)
    run_dir = args.run_dir or (latest_run(args.root) if args.latest else None)
    if run_dir is None or not run_dir.is_dir():
        print("no run folder — pass one, or use --latest after a run")
        return 2
    print(aggregate(run_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
