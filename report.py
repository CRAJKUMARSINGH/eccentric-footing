"""Jinalaya (JINLY) - calculation report / binder (Phase F).

Phase F of the app-versatility roadmap: compose an already-computed set of
plain dicts (building brief, structural-model summary, tributary load table,
member schedules, foundation rows) into a deterministic calculation report -
a Markdown source plus a self-contained HTML page styled with the DESIGN.md
tokens (light canvas, one monospace voice, hairline tables, square corners).

The module is deliberately dependency-light: it consumes plain data and
imports only the standard library (plus :mod:`building` inside :func:`main`
for the default brief).  It never touches foundation / schedules / struds and
never emits a timestamp, so its output can be diffed and locked down by tests.

Sections
--------
1. Project & basis       - brief name, grid, storeys, materials, cover, basis
2. Structural model      - joint / member / support counts
3. Loads                 - tributary DL / LL / wall line loads
4. Member schedules      - beams / columns / slabs release tables
5. Foundation            - footing mark, L/B/D, qmax/qmin, checks
6. Summary & status      - PASS / FAIL roll-up derived from row status fields

CLI
    python design-projects/rajat-villa/jinalaya/report.py --out output/report
    python design-projects/rajat-villa/jinalaya/report.py --brief brief.json --out output/report
    python design-projects/rajat-villa/jinalaya/report.py
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

CONCRETE_GRADE = "M25"
STEEL_GRADE = "Fe415"
COVER = {"footing": 50, "column": 40, "beam": 25, "slab": 20}

_SECTION_TITLES = (
    "1. Project & basis",
    "2. Structural model",
    "3. Loads",
    "4. Member schedules",
    "5. Foundation",
    "6. Summary & status",
)

_MARKDOWN_KEYS = ("model_summary", "load_table", "foundation_rows",
                  "member_schedules", "title")

_PIPE_SPLIT = re.compile(r"(?<!\\)\|")
_INLINE_TOKEN = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


# --------------------------------------------------------------------- helpers

def _fmt_num(v, nd: int = 3) -> str:
    """Fixed-notation number, or the raw value when it is not numeric."""
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return str(v)


def _cell(v) -> str:
    """Render a table cell: escaped pipe, single line."""
    if v is None:
        return ""
    return str(v).replace("|", "\\|").replace("\n", " ")


def markdown_table(rows: list[dict], columns: list[str] | None = None) -> str:
    """Render *rows* as a GitHub-style pipe table.

    ``columns`` fixes the column order / subset; when omitted the first row's
    keys (sorted) are used.  Unknown keys become blank cells.  An empty
    ``rows`` returns an empty string.
    """
    rows = [r for r in (rows or []) if isinstance(r, dict)]
    if not rows:
        return ""
    if columns is None:
        columns = sorted(rows[0].keys())
    columns = list(columns)
    header = "| " + " | ".join(_cell(c) for c in columns) + " |"
    sep = "|" + "|".join("---" for _ in columns) + "|"
    lines = [header, sep]
    for r in rows:
        lines.append("| " + " | ".join(_cell(r.get(c, "")) for c in columns) + " |")
    return "\n".join(lines)


# ------------------------------------------------------------- markdown report

def _status_values(row: dict):
    """Yield the values of any ok / *_ok / *_status keys in *row*."""
    if not isinstance(row, dict):
        return
    for k, v in row.items():
        kl = str(k).lower()
        if kl == "ok" or kl.endswith("_ok") or kl.endswith("_status"):
            yield v


def _classify(v) -> str | None:
    """Map a status value to ``"pass"`` / ``"fail"`` / ``None`` (unknown)."""
    if isinstance(v, bool):
        return "pass" if v else "fail"
    if v is None:
        return None
    s = str(v).strip().upper()
    if not s:
        return None
    if "NOT OK" in s or "FAIL" in s or s in {"NG", "NO", "FALSE", "0"}:
        return "fail"
    if "OK" in s or "PASS" in s or "SAFE" in s or s in {"TRUE", "YES", "1"}:
        return "pass"
    return None


def _section_project(brief: dict) -> list[str]:
    lines = [f"## {_SECTION_TITLES[0]}", ""]
    lines.append(f"**Project:** {brief.get('name', '(unnamed)')}")
    gx = brief.get("grid_x") or []
    gz = brief.get("grid_z") or []
    lines.append("**Grid X (m):** " +
                 (", ".join(_fmt_num(v) for v in gx) if gx else "(not supplied)"))
    lines.append("**Grid Z (m):** " +
                 (", ".join(_fmt_num(v) for v in gz) if gz else "(not supplied)"))
    storeys = brief.get("storeys")
    lines.append(f"**Storeys:** {storeys if storeys is not None else '(not supplied)'}")
    sh = brief.get("storey_height")
    lines.append(f"**Storey height (m):** "
                 f"{_fmt_num(sh) if sh is not None else '(not supplied)'}")
    lines.append(f"**Materials:** concrete {CONCRETE_GRADE}, steel {STEEL_GRADE}")
    lines.append("**Cover (mm):** footing {f} / column {c} / beam {b} / slab {s}".format(
        f=COVER["footing"], c=COVER["column"], b=COVER["beam"], s=COVER["slab"]))
    basis = brief.get("basis") or {}
    if basis:
        lines.append("")
        lines.append("**Design basis:**")
        for k in sorted(basis):
            v = basis[k]
            lines.append(f"- {k}: {_fmt_num(v) if isinstance(v, (int, float)) else v}")
    return lines


def _section_model(model_summary: dict | None) -> list[str]:
    lines = [f"## {_SECTION_TITLES[1]}", ""]
    if model_summary:
        for key, label in (("joints", "Joints"), ("members", "Members"),
                           ("supports", "Supports")):
            if key in model_summary:
                lines.append(f"**{label}:** {model_summary[key]}")
        for k in sorted(model_summary):
            if k not in ("joints", "members", "supports"):
                lines.append(f"**{k}:** {model_summary[k]}")
    else:
        lines.append("(not supplied)")
    return lines


def _section_loads(load_table: list[dict] | None) -> list[str]:
    lines = [f"## {_SECTION_TITLES[2]}", ""]
    if load_table:
        lines.append("Tributary dead, live and wall line loads.")
        lines.append("")
        lines.append(markdown_table(load_table))
    else:
        lines.append("(not supplied)")
    return lines


def _section_schedules(member_schedules: dict | None) -> list[str]:
    lines = [f"## {_SECTION_TITLES[3]}", ""]
    if member_schedules:
        order = ["beams", "columns", "slabs"]
        keys = ([k for k in order if k in member_schedules] +
                [k for k in sorted(member_schedules) if k not in order])
        rendered = False
        for k in keys:
            rows = member_schedules.get(k) or []
            if not rows:
                continue
            rendered = True
            lines.append(f"### {str(k).replace('_', ' ').title()}")
            lines.append("")
            lines.append(markdown_table(rows))
            lines.append("")
        if not rendered:
            lines.append("(not supplied)")
    else:
        lines.append("(not supplied)")
    return lines


def _section_foundation(foundation_rows: list[dict] | None) -> list[str]:
    lines = [f"## {_SECTION_TITLES[4]}", ""]
    if foundation_rows:
        lines.append(markdown_table(foundation_rows))
    else:
        lines.append("(not supplied)")
    return lines


def _section_summary(rows_by_section: list[tuple[str, list[dict] | None]],
                     missing: list[str]) -> list[str]:
    lines = [f"## {_SECTION_TITLES[5]}", ""]
    roll: list[dict] = []
    for name, rows in rows_by_section:
        if not rows:
            continue
        n_pass = n_fail = 0
        for row in rows:
            for v in _status_values(row):
                c = _classify(v)
                if c == "pass":
                    n_pass += 1
                elif c == "fail":
                    n_fail += 1
        roll.append({"section": name, "checks": n_pass + n_fail,
                     "pass": n_pass, "fail": n_fail})

    if roll:
        lines.append(markdown_table(roll, ["section", "checks", "pass", "fail"]))
        lines.append("")
        total_fail = sum(r["fail"] for r in roll)
        total_pass = sum(r["pass"] for r in roll)
        if total_fail:
            status = "FAIL"
        elif total_pass:
            status = "PASS"
        else:
            status = "NO DATA"
        lines.append(f"**Overall status:** {status}")
    else:
        lines.append("(no check data supplied)")
        lines.append("")
        lines.append("**Overall status:** NO DATA")

    if missing:
        lines.append("")
        lines.append("No data supplied for: " + ", ".join(missing) + ".")
    return lines


def build_report_markdown(brief: dict, *, model_summary: dict | None = None,
                          load_table: list[dict] | None = None,
                          foundation_rows: list[dict] | None = None,
                          member_schedules: dict | None = None,
                          title: str | None = None) -> str:
    """Compose the numbered calculation report as Markdown (deterministic).

    Any section whose input is ``None`` / empty is annotated ``(not supplied)``
    rather than skipped, so the numbering stays stable.  Missing data never
    raises.
    """
    brief = brief or {}
    name = brief.get("name") or "(unnamed)"
    heading = title or f"Calculation Report - {name}"

    load_table = load_table or None
    foundation_rows = foundation_rows or None

    member_rows: list[dict] | None = None
    if member_schedules:
        flat: list[dict] = []
        for k in member_schedules:
            flat.extend(member_schedules[k] or [])
        member_rows = flat or None

    model_rows: list[dict] | None = [model_summary] if model_summary else None

    out: list[str] = [f"# {heading}"]
    generated = brief.get("generated")
    if generated:
        out.append(f"Generated: {generated}")
    out.append("")

    out.extend(_section_project(brief))
    out.append("")
    out.extend(_section_model(model_summary))
    out.append("")
    out.extend(_section_loads(load_table))
    out.append("")
    out.extend(_section_schedules(member_schedules))
    out.append("")
    out.extend(_section_foundation(foundation_rows))
    out.append("")

    missing = [n for n, rows in (("Structural model", model_rows),
                                 ("Loads", load_table),
                                 ("Member schedules", member_rows),
                                 ("Foundation", foundation_rows)) if not rows]
    out.extend(_section_summary(
        [("Loads", load_table),
         ("Member schedules", member_rows),
         ("Foundation", foundation_rows)], missing))

    return "\n".join(out).rstrip() + "\n"


# --------------------------------------------------------------- html report

_CSS = """\
:root {
  --canvas: #fafafa;
  --ink: #414141;
  --ink-contrast: #000000;
  --ink-muted: #737373;
  --hairline: #e5e5e5;
  --primary: #f35815;
  --link: #0b6ec5;
  --soft: #ebebeb;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  background: var(--canvas);
  color: var(--ink);
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas,
    "Liberation Mono", monospace;
  font-size: 16px;
  line-height: 1.5;
  max-width: 1088px;
  margin: 0 auto;
  padding: 48px 24px;
}
h1, h2, h3 {
  color: var(--ink-contrast);
  font-weight: 700;
  font-size: 16px;
  line-height: 1.5;
  letter-spacing: 0;
  margin: 24px 0 8px;
}
h1 { border-left: 2px solid var(--primary); padding-left: 16px; }
h2 { border-bottom: 1px solid var(--hairline); padding-bottom: 4px; margin-top: 48px; }
h3 { color: var(--ink); margin-top: 24px; }
p { margin: 8px 0; }
strong { color: var(--ink-contrast); font-weight: 600; }
code { background: var(--soft); padding: 0 4px; }
table.resource-table {
  border-collapse: collapse;
  width: 100%;
  margin: 16px 0;
  border: 1px solid var(--hairline);
}
table.resource-table th {
  color: var(--ink-muted);
  font-weight: 600;
  text-align: left;
}
table.resource-table th,
table.resource-table td {
  border: 1px solid var(--hairline);
  padding: 4px 8px;
  vertical-align: top;
}
"""


def _inline(text: str) -> str:
    """Escape *text*, converting ``**bold**`` and `` `code` `` spans."""
    parts: list[str] = []
    for part in _INLINE_TOKEN.split(text):
        if not part:
            continue
        if len(part) >= 4 and part.startswith("**") and part.endswith("**"):
            parts.append("<strong>" + html.escape(part[2:-2]) + "</strong>")
        elif len(part) >= 2 and part.startswith("`") and part.endswith("`"):
            parts.append("<code>" + html.escape(part[1:-1]) + "</code>")
        else:
            parts.append(html.escape(part))
    return "".join(parts)


def _is_table_line(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.endswith("|") and s.count("|") >= 2


def _is_sep_line(line: str) -> bool:
    s = line.strip()
    return bool(s) and "-" in s and set(s) <= set("|-: ")


def _split_row(line: str) -> list[str]:
    cells = _PIPE_SPLIT.split(line.strip())
    if cells and cells[0] == "":
        cells = cells[1:]
    if cells and cells[-1] == "":
        cells = cells[:-1]
    return [c.strip().replace("\\|", "|") for c in cells]


def _render_table(header: list[str], rows: list[list[str]]) -> str:
    parts = ['<table class="resource-table">', "<thead><tr>"]
    parts.extend("<th>" + _inline(c) + "</th>" for c in header)
    parts.append("</tr></thead><tbody>")
    for row in rows:
        cells = [row[i] if i < len(row) else "" for i in range(len(header))]
        parts.append("<tr>")
        parts.extend("<td>" + _inline(c) + "</td>" for c in cells)
        parts.append("</tr>")
    parts.append("</tbody></table>")
    return "".join(parts)


def _render_blocks(md: str) -> str:
    lines = md.splitlines()
    n = len(lines)
    out: list[str] = []
    i = 0
    while i < n:
        s = lines[i].strip()
        if not s:
            i += 1
            continue
        if _is_table_line(lines[i]) and i + 1 < n and _is_sep_line(lines[i + 1]):
            header = _split_row(lines[i])
            i += 2
            rows: list[list[str]] = []
            while i < n and _is_table_line(lines[i]):
                rows.append(_split_row(lines[i]))
                i += 1
            out.append(_render_table(header, rows))
            continue
        if s.startswith("### "):
            out.append("<h3>" + _inline(s[4:].strip()) + "</h3>")
        elif s.startswith("## "):
            out.append("<h2>" + _inline(s[3:].strip()) + "</h2>")
        elif s.startswith("# "):
            out.append("<h1>" + _inline(s[2:].strip()) + "</h1>")
        else:
            out.append("<p>" + _inline(s) + "</p>")
        i += 1
    return "\n".join(out)


def build_report_html(markdown_or_sections: str,
                      title: str = "Calculation Report") -> str:
    """Wrap a report Markdown string in a self-contained HTML page.

    All styling comes from the DESIGN.md tokens; there is no external CSS, JS
    or network request, and the output is deterministic.
    """
    body = _render_blocks(markdown_or_sections or "")
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>{html.escape(str(title))}</title>\n"
        "<style>\n" + _CSS + "</style>\n"
        "</head>\n"
        "<body>\n" + body + "\n</body>\n"
        "</html>\n"
    )


# ------------------------------------------------------------------- writer

def write_report(brief: dict, out_dir, **kwargs) -> dict:
    """Write ``report.md`` + ``report.html`` into *out_dir*.

    Returns ``{"markdown": Path, "html": Path}``.
    """
    brief = brief or {}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    md_kwargs = {k: v for k, v in kwargs.items() if k in _MARKDOWN_KEYS}
    markdown = build_report_markdown(brief, **md_kwargs)
    title = kwargs.get("title") or f"Calculation Report - {brief.get('name') or '(unnamed)'}"
    html_doc = build_report_html(markdown, title=title)

    md_path = out / "report.md"
    html_path = out / "report.html"
    md_path.write_text(markdown, encoding="utf-8")
    html_path.write_text(html_doc, encoding="utf-8")
    return {"markdown": md_path, "html": html_path}


# -------------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--brief", type=Path, help="brief JSON file (default: built-in)")
    ap.add_argument("--out", type=Path,
                    help="write report.md + report.html into this directory")
    ap.add_argument("--title", help="report title")
    args = ap.parse_args(argv)

    if args.brief:
        brief = json.loads(args.brief.read_text(encoding="utf-8"))
    else:
        import building
        brief = building.default_brief()

    if args.out:
        res = write_report(brief, args.out, title=args.title)
        print(f"wrote {res['markdown']} and {res['html']}")
        return 0

    sys.stdout.write(build_report_markdown(brief, title=args.title))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
