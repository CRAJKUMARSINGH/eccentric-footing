SCOPE = ROOT / "docs" / "design" / "SCOPE.md"
SCOPED_ROW = re.compile(r"^\|\s*`(src/[\w/]+)`", re.MULTILINE)


def _scoped_trees() -> tuple[Path, ...]:
    if not SCOPE.exists():
        return ()
    return tuple(ROOT / m.group(1) for m in SCOPED_ROW.finditer(
        SCOPE.read_text(encoding="utf-8")))


def _modules() -> list[Path]:
    out: list[Path] = []
    for tree in _scoped_trees():
        out += [p for p in sorted(tree.rglob("*.py")) if p.name != "__init__.py"]
    return out
