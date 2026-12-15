"""Prose rules: name, message, detector, optional fix.

Leaf module — imports only ``_mask``. The two CLIs and the generators all read
this one table, so a rule cannot be detectable-but-unfixable by accident; that
is spelled ``fix=None``.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from tools._mask import code_mask

SMART = {"\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'"}

#: `` -- `` between spaces. A flag (``--over``) has no trailing space, so it is
#: not matched; the rule is review-only because the two are indistinguishable in
#: the general case.
DASH = re.compile(r"\s--\s")

#: Line endings, longest first, so ``\r\n`` is never read as a bare ``\r``.
ENDINGS = ("\r\n", "\n", "\r")

#: Fix loops are bounded so a rule that does not converge still terminates.
ROUNDS = 5


class Rule:
    """One defect. ``fix`` is ``None`` for review-only rules."""

    __slots__ = ("name", "message", "detect", "fix")

    def __init__(self, name: str, message: str, detect: Callable[[str], bool],
                 fix: Callable[[str], str] | None = None):
        self.name = name
        self.message = message
        self.detect = detect
        self.fix = fix

    @property
    def fixable(self) -> bool:
        return self.fix is not None

    def apply(self, line: str) -> str:
        """Apply the fix until the line stops changing, at most ``ROUNDS``."""
        if self.fix is None:
            return line
        for _ in range(ROUNDS):
            new = self.fix(line)
            if new == line:
                return line
            line = new
        return line

    def __repr__(self) -> str:
        return f"Rule({self.name!r})"


def _has(chars: Iterable[str]) -> Callable[[str], bool]:
    chars = tuple(chars)
    return lambda line: any(c in line for c in chars)


def _sub(pairs) -> Callable[[str], str]:
    pairs = tuple(pairs)

    def run(line: str) -> str:
        for old, new in pairs:
            line = line.replace(old, new)
        return line

    return run


def _split(line: str) -> tuple[str, str]:
    """``(content, ending)``. ``ending`` is ``""`` on an unterminated last line."""
    for end in ENDINGS:
        if line.endswith(end):
            return line[: -len(end)], end
    return line, ""


def read(path) -> str:
    """Read ``path`` with no newline translation.

    ``Path.read_text`` uses universal newlines, which collapses the endings
    ``_split`` exists to preserve.
    """
    with path.open(encoding="utf-8", newline="") as fh:
        return fh.read()


def write(path, body: str) -> None:
    """Write ``body`` to ``path`` with no newline translation."""
    with path.open("w", encoding="utf-8", newline="") as fh:
        fh.write(body)


def _mixed(body: str) -> bool:
    bare = body.replace("\r\n", "")
    return "\r\n" in body and ("\n" in bare or "\r" in bare)


def _unterminated(body: str) -> bool:
    return bool(body) and not body.endswith(ENDINGS)


#: Whole-body rules, ``(name, message, detect)``. Review-only: neither is
#: repairable per line, and neither is worth rewriting a file to settle.
BODY_RULES: tuple[tuple[str, str, Callable[[str], bool]], ...] = (
    ("mixed-ending", "mixed line endings", _mixed),
    ("no-final-newline", "file does not end with a newline", _unterminated),
)

#: Inline code spans are code too: ``code_mask`` only sees fenced and
#: indented blocks, so `` `git checkout a -- b` `` would otherwise trip
#: prose rules on the ``--``.
INLINE_CODE = re.compile(r"`[^`\n]*`")


def _prose_view(line: str) -> str:
    """``line`` with inline code spans blanked, for rule detection only.

    Blanked with NUL, not spaces: a trailing span would otherwise read as
    trailing whitespace to the ``trailing-space`` rule.
    """
    return INLINE_CODE.sub(lambda m: "\x00" * len(m.group(0)), line)


def _segments(line: str):
    """``(text, is_code)`` parts of ``line``; inline code stays untouched."""
    pos = 0
    for m in INLINE_CODE.finditer(line):
        if m.start() > pos:
            yield line[pos:m.start()], False
        yield m.group(0), True
        pos = m.end()
    if pos < len(line):
        yield line[pos:], False

RULES: tuple[Rule, ...] = (
    Rule("tab", "tab, use spaces",
         _has("\t"), lambda line: line.replace("\t", "    ")),
    Rule("smart-quote", "curly quote",
         _has(SMART), _sub(SMART.items())),
    Rule("trailing-space", "trailing whitespace",
         lambda line: _split(line)[0] != _split(line)[0].rstrip(),
         lambda line: _split(line)[0].rstrip() + _split(line)[1]),
    Rule("comma-gap", "space between commas",
         _has((", ,",)), lambda line: line.replace(", ,", ",")),
    Rule("comma-space", "space before comma after an abbreviation",
         _has((". ,",)), lambda line: line.replace(". ,", ".,")),
    Rule("comma-double", "doubled comma after an abbreviation",
         _has((".,,",)), lambda line: line.replace(".,,", ".,")),
    Rule("bare-dash", "`--` used as a dash; em dash or a flag?",
         lambda line: DASH.search(line) is not None),
)

BY_NAME = {r.name: r for r in RULES}


def apply_line(line: str) -> str:
    """Every fix, in order. Inline code spans are never rewritten.

    ``trailing-space`` is end-anchored, so it runs once on the joined line —
    per segment it would eat the space before a code span.
    """
    if "`" not in line:
        for rule in RULES:
            line = rule.apply(line)
        return line
    out = []
    for text, is_code in _segments(line):
        if not is_code:
            for rule in RULES:
                if rule.name != "trailing-space":
                    text = rule.apply(text)
        out.append(text)
    line = "".join(out)
    return BY_NAME["trailing-space"].apply(line)


def check_text(body: str) -> list[tuple[int, str, str, bool]]:
    """``(line, name, message, fixable)`` for each defect outside code."""
    lines = body.splitlines()
    mask = list(code_mask(lines))
    out = []
    for n, (line, is_code) in enumerate(zip(lines, mask, strict=True), 1):
        if is_code:
            continue
        view = _prose_view(line)
        for rule in RULES:
            if rule.detect(view):
                out.append((n, rule.name, rule.message, rule.fixable))
    for name, message, detect in BODY_RULES:
        if detect(body):
            out.append((0, name, message, False))
    return out


def fix_body(body: str) -> tuple[str, int, int]:
    """``(body, changed lines, review findings)``.

    Fenced and indented lines are left alone. ``review`` counts findings from
    rules with no fix, so a caller can report them without claiming to fix them.
    """
    lines = body.splitlines(keepends=True)
    mask = list(code_mask(lines))
    review = sum(1 for _, _, d in BODY_RULES if d(body))
    out, n = [], 0
    for line, is_code in zip(lines, mask, strict=True):
        if is_code:
            out.append(line)
            continue
        review += sum(1 for r in RULES
                      if not r.fixable and r.detect(_prose_view(line)))
        new = apply_line(line)
        n += new != line
        out.append(new)
    return "".join(out), n, review
