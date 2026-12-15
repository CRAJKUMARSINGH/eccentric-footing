"""Shared path resolution for the prose tools.

Both tools take the same positional paths, resolve them the same way, and fall
back to the same default scope. That is the whole point: `make prosefix` and
`make lint-docs` cannot cover different files.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = ("docs", "readme.md")

#: Frozen prose. Linted, never rewritten — a dated note describes a release and
#: must keep matching it. The changelog would be frozen by the same rule but is
#: not present in this tree.
FROZEN = ("docs/notes",)

#: Tool output. Never rewritten by ``prosefix`` — the generator is the editor.
#: Generators pass their render through ``_prose.fix_body``, so this list is a
#: backstop, not the mechanism.
GENERATED = ("docs/clauses.md", "docs/codes.md")


class ScopeError(Exception):
    pass


def resolve(args):
    """Markdown files under ``args``, or under the default scope.

    Absolute paths are taken as given (tests use temp trees); relative ones are
    anchored at the repo root and must stay inside it.
    """
    out = []
    for item in list(args or DEFAULT):
        given = Path(item)
        if given.is_absolute():
            path = given.resolve()
        else:
            path = (ROOT / given).resolve()
            if ROOT not in path.parents and path != ROOT:
                raise ScopeError(f"{item} escapes the repo")
        if path.is_file():
            out.append(path)
        elif path.is_dir():
            out.extend(sorted(path.rglob("*.md")))
        else:
            raise ScopeError(f"{item} does not exist")
    if not out:
        raise ScopeError("no markdown files in scope")
    return out


def frozen(path) -> bool:
    """True when ``path`` sits under a frozen directory."""
    return any(root in path.parents for root in (ROOT / r for r in FROZEN))


def generated(path) -> bool:
    """True when ``path`` is tool output."""
    return path in {(ROOT / g) for g in GENERATED}


def split(paths):
    """``(live, frozen, generated)``. All three lists preserve order.

    Generated wins over frozen, so a file that is both is reported as generated.
    """
    live, still, made = [], [], []
    for path in paths:
        if generated(path):
            made.append(path)
        elif frozen(path):
            still.append(path)
        else:
            live.append(path)
    return live, still, made
