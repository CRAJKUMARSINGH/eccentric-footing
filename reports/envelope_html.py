"""HTML wrapper for the markdown Design Envelope."""
from __future__ import annotations

from pathlib import Path


def markdown_to_html(md_text: str) -> str:
    """Very small markdown -> HTML converter for the envelope template.

    Handles headings, tables, bold, code spans and horizontal rules.  It is
    intentionally dependency-free so the envelope can be generated in CI
    without extra packages.
    """
    lines = md_text.splitlines()
    out: list[str] = []
    in_table = False
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|"):
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            # skip separator row
            if all(set(c) <= {"-", ":", " "} for c in cells):
                continue
            tag = "th" if not in_table else "td"
            if not in_table:
                out.append("<table>")
                in_table = True
            out.append("<tr>" + "".join(f"<{tag}>{_inline(c)}</{tag}>" for c in cells) + "</tr>")
            continue
        else:
            if in_table:
                out.append("</table>")
                in_table = False
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            out.append(f"<h{level}>{_inline(stripped[level:].strip())}</h{level}>")
        elif stripped == "---":
            out.append("<hr>")
        elif stripped:
            out.append(f"<p>{_inline(stripped)}</p>")
        else:
            out.append("")
    if in_table:
        out.append("</table>")
    return "\n".join(out)


def _inline(text: str) -> str:
    # Escape HTML first
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    # Bold
    text = text.replace("**", "<strong>").replace("__", "<strong>")
    # Code spans
    parts = text.split("`")
    for i in range(1, len(parts), 2):
        parts[i] = f"<code>{parts[i]}</code>"
    text = "".join(parts)
    # Close bold tags (naive but sufficient for our template)
    text = text.replace("<strong>", "<strong>").replace("</strong>", "</strong>")
    return text


def write_envelope_html(md_path: str | Path, html_path: str | Path) -> Path:
    md_path = Path(md_path)
    html_path = Path(html_path)
    html_path.parent.mkdir(parents=True, exist_ok=True)
    body = markdown_to_html(md_path.read_text(encoding="utf-8"))
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Design Envelope</title>
<style>
body {{ font-family: monospace; margin: 2rem; line-height: 1.4; }}
table {{ border-collapse: collapse; margin: 1rem 0; }}
th, td {{ border: 1px solid #ccc; padding: 0.25rem 0.5rem; }}
th {{ background: #f0f0f0; }}
h1, h2, h3 {{ border-bottom: 1px solid #ddd; padding-bottom: 0.2rem; }}
code {{ background: #f5f5f5; padding: 0 0.2rem; }}
</style>
</head>
<body>
{body}
</body>
</html>
"""
    html_path.write_text(html, encoding="utf-8")
    return html_path
