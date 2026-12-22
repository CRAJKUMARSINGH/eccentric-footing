"""PDF comparison. Text exact, geometry within 0.5 mm, structure exact."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz

TOL_PT = 0.5 / 25.4 * 72        # 0.5 mm in points
FLOOR = 0.5


@dataclass(slots=True)
class Diff:
    page: int
    kind: str
    detail: str

    def __str__(self) -> str:
        return f"page {self.page} {self.kind}: {self.detail}"


@dataclass(slots=True)
class Result:
    ok: bool
    diffs: list[Diff] = field(default_factory=list)

    def text(self) -> str:
        return "match" if self.ok else "\n".join(str(d) for d in self.diffs[:40])


def _text(page) -> str:
    return "\n".join(sorted(line.strip() for line in page.get_text().splitlines() if line.strip()))


def _rects(page) -> list[tuple[float, float, float, float]]:
    out = []
    for d in page.get_drawings():
        r = d["rect"]
        out.append((round(r.x0, 1), round(r.y0, 1), round(r.x1, 1), round(r.y1, 1)))
    return sorted(out)


def _fonts(page) -> list[str]:
    return sorted(f[3] for f in page.get_fonts())


def compare(expected: Path, actual: Path) -> Result:
    res = Result(ok=True)
    a, b = fitz.open(expected), fitz.open(actual)

    if a.page_count != b.page_count:
        res.ok = False
        res.diffs.append(Diff(0, "pages", f"{a.page_count} != {b.page_count}"))
        return res

    for i in range(a.page_count):
        pa, pb = a[i], b[i]
        if (abs(pa.rect.width - pb.rect.width) > TOL_PT
                or abs(pa.rect.height - pb.rect.height) > TOL_PT):
            res.ok = False
            res.diffs.append(Diff(i, "size", f"{pa.rect} != {pb.rect}"))

        ta, tb = _text(pa), _text(pb)
        if ta != tb:
            res.ok = False
            res.diffs.append(Diff(i, "text", _first_line_delta(ta, tb)))

        ra, rb = _rects(pa), _rects(pb)
        if len(ra) != len(rb):
            res.ok = False
            res.diffs.append(Diff(i, "geometry-count", f"{len(ra)} != {len(rb)}"))
        else:
            moved = [f"{x}->{y}" for x, y in zip(ra, rb, strict=True)
                     if max(abs(x[k] - y[k]) for k in range(4)) > TOL_PT]
            if moved:
                res.ok = False
                res.diffs.append(Diff(i, "geometry", f"{len(moved)} paths moved, e.g. {moved[0]}"))

        if _fonts(pa) != _fonts(pb):
            res.ok = False
            res.diffs.append(Diff(i, "fonts", f"{_fonts(pa)} != {_fonts(pb)}"))

    return res


def _first_line_delta(a: str, b: str) -> str:
    la, lb = a.splitlines(), b.splitlines()
    for x, y in zip(la, lb, strict=False):
        if x != y:
            return f"{x!r} != {y!r}"
    return f"length {len(la)} != {len(lb)}"


def accept(expected: Path, actual: Path) -> None:
    import shutil
    expected.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(actual, expected)
    actual.unlink(missing_ok=True)


def index(root: Path) -> dict:
    f = root / "index.json"
    return json.loads(f.read_text()) if f.exists() else {}


def write_index(root: Path, data: dict) -> None:
    (root / "index.json").write_text(json.dumps(data, indent=2, sort_keys=True))