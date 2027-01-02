"""Render docs pages into build/docs, checking links."""

import argparse
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = {
    "docs": ROOT / "docs",
    "notes": ROOT / "docs" / "notes",
    "tutorials": ROOT / "docs" / "tutorials",
}
OUT = ROOT / os.environ.get("BUILD", "build") / "docs"

LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$", re.M)
SKIP = ("http://", "https://", "mailto:", "#")


class DocsError(Exception):
    pass


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def headings(path):
    return {slug(m.group(2)) for m in HEADING.finditer(path.read_text(encoding="utf-8"))}


def pages():
    for kind, root in SOURCES.items():
        if not root.is_dir():
            raise DocsError(f"missing source directory: {root.relative_to(ROOT)}")
        for path in sorted(root.glob("*.md")):
            yield kind, path


INLINE_CODE = re.compile(r"`[^`]*`")


def check_links(found):
    errors = []
    for _kind, path in found:
        text = INLINE_CODE.sub("", path.read_text(encoding="utf-8"))
        for target in LINK.findall(text):
            if target.startswith(SKIP):
                continue
            file_part, _, anchor = target.partition("#")
            dest = (path.parent / file_part).resolve() if file_part else path
            if not dest.exists():
                errors.append(f"{path.relative_to(ROOT)}: dead link {target!r}")
            elif anchor and anchor not in headings(dest):
                errors.append(f"{path.relative_to(ROOT)}: dead anchor #{anchor} in {target!r}")
    if errors:
        raise DocsError("\n".join(errors))


def build_index(found, out):
    rows = []
    for kind in SOURCES:
        items = [p for k, p in found if k == kind]
        rows.append(f"<h2>{kind}</h2><ul>")
        rows += [f'<li><a href="{kind}/{p.stem}.html">{p.stem}</a></li>' for p in items]
        rows.append("</ul>")
    (out / "index.html").write_text(
        "<!doctype html><meta charset=utf-8><title>struds docs</title>"
        "<h1>struds docs</h1>" + "".join(rows), encoding="utf-8")


def render(found, out):
    import markdown

    for kind, path in found:
        dest = out / kind / f"{path.stem}.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(markdown.markdown(path.read_text(encoding="utf-8"),
                                          extensions=["tables", "fenced_code"]),
                        encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="links only, no output")
    args = ap.parse_args(argv)
    try:
        found = list(pages())
        check_links(found)
        if args.check:
            print(f"{len(found)} page(s), links ok")
            return 0
        OUT.mkdir(parents=True, exist_ok=True)
        render(found, OUT)
        build_index(found, OUT)
        print(f"{len(found)} page(s) -> {OUT.relative_to(ROOT)}/index.html")
        return 0
    except DocsError as exc:
        print(f"docs: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
