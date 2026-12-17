import re, pathlib
def next_rev(root: pathlib.Path) -> int:
    seen = [int(m.group(1)) for p in root.glob("JINLY*.*")
            if (m := re.fullmatch(r"JINLY(\d+)\.\w+", p.name))]
    return max(seen, default=0) + 1

def stem(rev: int, root: pathlib.Path) -> str:
    for p in root.glob(f"JINLY{rev}.*"):
        if rev and p.stat().st_mode & 0o200 == 0:
            raise FileExistsError(f"rev {rev} frozen: {p}")
    return f"JINLY{rev}"
