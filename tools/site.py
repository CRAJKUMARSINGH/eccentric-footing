"""Check the published tree for references that resolve to nothing.

Netlify serves clean URLs (``/about`` -> ``about.html``), directory indexes and
``[[redirects]]``; all three are honoured so a passing run means a live tree, not
a tree that merely looks tidy.
"""

from __future__ import annotations

import re
import sys
import tomllib
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PUBLISH = "site"
DEFAULT_ENTRIES = ("index.html", "404.html")
DEFAULT_PARTIAL = "_"
DOC = "DEPLOY-NETLIFY.md"
SKIP_DIRS = {".git", "node_modules", ".trae-html-share-packages"}
SKIP_FILES = {"_headers", "_redirects", "netlify.toml"}
SCHEMES = ("http://", "https://", "mailto:", "tel:", "data:")

REF = re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']""")
CSS_URL = re.compile(r"""url\(\s*["']?([^"')]+)["']?\s*\)""")
FRAGMENT = re.compile(r"""\s(?:id|name)\s*=\s*["']([^"']+)["']""")
DECL = re.compile(r"""^\s*publish\s*=\s*["']?([^\s"'`]+)["']?\s*$""")
FENCE = re.compile(r"^\s*(?:```|~~~)")


class SiteError(Exception):
    pass


def config(root: Path) -> dict:
    path = root / "netlify.toml"
    if not path.is_file():
        raise SiteError("netlify.toml is missing — no publish directory to check")
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise SiteError(f"netlify.toml does not parse: {exc}") from exc


def publish_dir(root: Path) -> Path:
    data = config(root)
    name = data.get("build", {}).get("publish")
    if not name:
        raise SiteError("netlify.toml has no [build] publish")
    pub = (root / name).resolve()
    if not pub.is_dir():
        raise SiteError(f"publish directory {name!r} does not exist")
    if root.resolve() not in pub.parents and pub != root.resolve():
        raise SiteError(f"publish directory {name!r} escapes the repository")
    return pub


def redirects(root: Path) -> set[str]:
    """``from`` paths of every rewrite or redirect, normalised to a leading slash."""
    data = config(root)
    out = set()
    for rule in data.get("redirects", []):
        source = rule.get("from")
        if source:
            out.add(source if source.startswith("/") else f"/{source}")
    return out


def pages(pub: Path) -> list[Path]:
    found = []
    for path in sorted(pub.rglob("*")):
        if not path.is_file():
            continue
        if SKIP_DIRS & set(path.relative_to(pub).parts):
            continue
        if path.name in SKIP_FILES:
            continue
        if path.suffix.lower() in {".html", ".htm", ".css"}:
            found.append(path)
    return found


def refs(path: Path):
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        for match in REF.finditer(line):
            yield number, match.group(1)
        if path.suffix.lower() == ".css":
            for match in CSS_URL.finditer(line):
                yield number, match.group(1)


def candidates(pub: Path, page: Path, value: str) -> list[Path]:
    value = value.split("#", 1)[0].split("?", 1)[0]
    if not value:
        return []
    base = pub / value.lstrip("/") if value.startswith("/") else page.parent / value
    base = Path(*base.parts)
    out = [base / "index.html"] if value.endswith("/") else [base]
    if not base.suffix:
        out += [base.with_suffix(".html"), base / "index.html"]
    return out


def target(pub: Path, page: Path, value: str) -> Path | None:
    """The file ``value`` resolves to, or ``None`` for a dead ref, scheme or fragment."""
    if value.startswith(SCHEMES):
        return None
    if value.startswith("#"):
        return None
    for candidate in candidates(pub, page, value):
        if candidate.is_file():
            return candidate
    return None


def served(pub: Path, root: Path, page: Path, value: str) -> bool:
    if value.startswith(SCHEMES):
        return True
    if value.startswith("#"):
        page_text = page.read_text(encoding="utf-8")
        return f'"{value[1:]}"' in page_text or f"'{value[1:]}'" in page_text
    if target(pub, page, value):
        return True
    path = value.split("#", 1)[0].split("?", 1)[0]
    if not path.startswith("/"):
        return False
    for rule in redirects(root):
        if rule == path or (rule.endswith("/*") and path.startswith(rule[:-1])):
            return True
    return False


def settings(root: Path) -> dict:
    path = root / "pyproject.toml"
    data = {}
    if path.is_file():
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise SiteError(f"pyproject.toml does not parse: {exc}") from exc
    table = data.get("tool", {}).get("site", {})
    names = tuple(table.get("entries", DEFAULT_ENTRIES))
    if not names or not all(isinstance(n, str) and n for n in names):
        raise SiteError("[tool.site] entries must be a non-empty list of names")
    return {"entries": names, "partial": table.get("partial-prefix", DEFAULT_PARTIAL)}


def declared(text: str) -> set[str]:
    """Publish directories the deploy doc claims, normalised for comparison."""
    out, stack = set(), []
    for line in text.splitlines():
        mark = fence(line)
        if mark:
            if not stack:
                stack.append(mark)
                continue
            top = stack[-1]
            if mark[0] == top[0] and mark[1] <= top[1]:
                stack.pop()
                continue
            if mark[1] > top[1]:
                stack.append(mark)
                continue
            # a differently marked fence at this depth is an example, not a delimiter
        if not stack:
            continue
        match = DECL.match(line.split("#", 1)[0])
        if not match:
            continue
        value = match.group(1).rstrip("/")
        while value.startswith("./"):
            value = value[2:]
        out.add(value or ".")
    return out


def fence(line: str) -> tuple[str, int] | None:
    """Marker and indent of a fence line, or ``None``."""
    if not FENCE.match(line):
        return None
    return line.strip()[:3], len(line) - len(line.lstrip())


def doc_drift(root: Path, pub: Path) -> list[str]:
    doc = root / DOC
    rel = pub.relative_to(root.resolve()).as_posix()
    if not doc.is_file():
        return [f"site: {DOC} is missing — the deploy is undocumented"]
    said = declared(doc.read_text(encoding="utf-8"))
    if not said:
        return [f"site: {DOC} has no publish declaration — add a fenced 'publish = {rel}' block"]
    if len(said) > 1:
        dirs = ", ".join(sorted(said))
        return [f"site: {DOC} declares {len(said)} different publish directories: {dirs}"]
    if rel not in said:
        return [f"site: {DOC} declares publish = {next(iter(said))!r}, netlify.toml sets {rel!r}"]
    return []


def entries(pub: Path, root: Path, conf: dict) -> tuple[set[Path], list[str]]:
    """Configured entry points plus every redirect target, and any entry that vanished."""
    found, missing = set(), []
    for name in conf["entries"]:
        path = pub / name
        (found.add(path) if path.is_file() else missing.append(name))
    for rule in config(root).get("redirects", []):
        to = rule.get("to", "")
        if to and not to.startswith(SCHEMES):
            hit = target(pub, pub / "index.html", to)
            if hit:
                found.add(hit)
    return found, missing


def orphans(pub: Path, root: Path, starts: set[Path], conf: dict) -> list[str]:
    """Pages and stylesheets no reachable page references."""
    if not starts:
        return []
    edges = {}
    for page in pages(pub):
        out = set()
        for _, value in refs(page):
            hit = target(pub, page, value)
            if hit:
                out.add(hit)
        edges[page] = out
    seen, queue = set(starts), deque(starts)
    while queue:
        for hit in edges.get(queue.popleft(), ()):
            if hit not in seen:
                seen.add(hit)
                queue.append(hit)
    return [
        f"orphan: {page.relative_to(root).as_posix()}"
        for page in pages(pub)
        if page not in seen and not page.name.startswith(conf["partial"])
    ]


def scan(root: Path = ROOT, want_orphans: bool = False) -> list[str]:
    try:
        pub = publish_dir(root)
        found = pages(pub)
        conf = settings(root)
        starts, missing = entries(pub, root, conf)
        drift = doc_drift(root, pub)
    except SiteError as exc:
        return [f"site: {exc}"]
    rel_pub = pub.relative_to(root.resolve()).as_posix()
    problems = [] if found else [f"site: {rel_pub} holds no pages"]
    problems += [f"site: entry {name!r} is missing" for name in missing]
    problems += drift
    for page in found:
        where = page.relative_to(root).as_posix()
        for number, value in refs(page):
            if not served(pub, root, page, value):
                problems.append(f"{where}:{number}: {value}")
    if want_orphans:
        problems += orphans(pub, root, starts, conf)
    return problems


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    check = "--check" in argv
    problems = scan(ROOT, want_orphans="--orphans" in argv)
    for line in problems:
        print(line)
    if problems:
        broken = sum(not p.startswith("orphan:") for p in problems)
        loose = len(problems) - broken
        parts = []
        if broken:
            parts.append(f"{broken} broken reference(s)")
        if loose:
            parts.append(f"{loose} orphan page(s)")
        print(f"\nsite: {', '.join(parts)}", file=sys.stderr)
        return 1
    if not check:
        print("site: every reference resolves")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
