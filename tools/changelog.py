"""Structural checks for CHANGELOG.md. `check` exits 1 on any problem."""

import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
NOTES = ROOT / "docs" / "notes"
LEDGER = ROOT / "docs" / "releases" / "INDEX.md"

HEADING = re.compile(
    r"^## \[(?P<version>[^\]]+)\](?: - (?P<date>\d{4}-\d{2}-\d{2})"
    r"(?: — (?P<title>.+?))?)?\s*$")
TITLE_HEADING = re.compile(
    r"^## \[(\d+\.\d+\.\d+)\] - \d{4}-\d{2}-\d{2} — .+$", re.M)
BULLET = re.compile(r"^- ")
CODE = re.compile(r"`([^`]+)`")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
ROW = re.compile(r"^\|\s*(\d+\.\d+\.\d+)\s*\|\s*`([^`]+)`\s*\|\s*`([^`]+)`", re.M)
# Title-less headings are tolerated only for releases before 0.1.2.
TITLED_FROM = (0, 1, 2)


class NotesError(Exception):
    pass


def parse(text):
    out, current = [], None
    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            current = (match.group("version"), match.group("date"), [])
            out.append(current)
            continue
        if BULLET.match(line) and current is not None:
            current[2].append(line[2:].strip())
    return out


def versions(entries):
    return [v for v, _, _ in entries if v != "Unreleased"]


def tags():
    proc = subprocess.run(["git", "tag", "--sort=-creatordate"],
                          capture_output=True, text=True)
    return [t for t in proc.stdout.split() if t.startswith("v")]


def commits_since(tag):
    """Bodies and changed paths of every commit since ``tag``.

    ``--name-only`` is included so a changelog entry that names a file is
    judged against the paths the release actually touched, not only the words
    a commit message happened to use.
    """
    proc = subprocess.run(["git", "log", "--format=%B", "--name-only",
                           f"{tag}..HEAD"], capture_output=True, text=True,
                          check=True)
    return proc.stdout


def marker(bullet):
    """The bullet's first code span, or ``None`` when it carries none.

    Only a code span (a path, symbol or clause id) can be matched against the
    commit log. A prose summary has nothing to match, so it is left
    unverifiable (``None``) rather than flagged on a guess.
    """
    code = CODE.search(bullet)
    return code.group(1) if code else None


def checks(text, entries, log=None, version=None, tagged=None):
    problems = []
    names = [v for v, _, _ in entries]
    released = versions(entries)
    scoped = [version] if version else released

    if version and version not in names:
        problems.append(f"no heading for {version}")
    if names.count("Unreleased") != 1:
        problems.append(f"expected one [Unreleased], found {names.count('Unreleased')}")
    if names and names[0] != "Unreleased":
        problems.append("first heading is not [Unreleased]")
    if entries and entries[0][1] is not None:
        problems.append("[Unreleased] has a date")

    undated = [v for v in scoped if v in names and not dict(
        (n, d) for n, d, _ in entries).get(v)]
    if undated:
        problems.append(f"undated releases: {', '.join(undated)}")

    bad = [v for v in scoped if not SEMVER.match(v)]
    if bad:
        problems.append(f"non-semver versions: {', '.join(bad)}")
    if not version and len(released) != len(set(released)):
        problems.append("duplicate version")

    nums = [tuple(int(p) for p in v.split(".")) for v in released if SEMVER.match(v)]
    if nums != sorted(nums, reverse=True):
        problems.append("versions do not descend")

    dates = [d for _, d, _ in entries if d]
    if dates != sorted(dates, reverse=True):
        problems.append("dates do not descend")
    if [d for d in dates if d > date.today().isoformat()]:
        problems.append("date in the future")

    missing = [v for v in scoped if v in names and not (NOTES / f"{v}.md").exists()]
    if missing:
        problems.append(f"no notes for: {', '.join(missing)}")

    if tagged is not None:
        untagged = [v for v in released if v != version and f"v{v}" not in tagged]
        if untagged:
            problems.append(f"no tag for: {', '.join(untagged)}")

    before = text.split("\n## [", 1)[0]
    if [line for line in before.splitlines() if BULLET.match(line)]:
        problems.append("bullet before the first heading")

    if log is not None:
        pending = entries[0][2] if entries else []
        stale = [b for b in pending
                 if (m := marker(b)) is not None and m not in log]
        if stale:
            problems.append(f"{len(stale)} unreleased entr(y/ies) predate the newest tag")

    return problems


def ledger():
    if not LEDGER.exists():
        return []
    return ROW.findall(LEDGER.read_text(encoding="utf-8"))


def _tup(version):
    return tuple(int(x) for x in version.split("."))


def check_ledger(releases, text, problems):
    rows = ledger()
    numbers = [n for n, _, _ in rows]
    slugs = [s for _, _, s in rows]
    if len(numbers) != len(set(numbers)):
        problems.append("ledger repeats a number")
    if len(slugs) != len(set(slugs)):
        problems.append("ledger repeats a slug")
    known = set(numbers)
    titled = set(TITLE_HEADING.findall(text))
    for version in releases:
        if _tup(version) < TITLED_FROM:
            continue
        if version not in known:
            problems.append(f"{version} has no ledger row")
        if version not in titled:
            problems.append(f"{version} heading carries no title")


def check_text(text, git=True, version=None):
    entries = parse(text)
    log = tagged = None
    if git:
        found = tags()
        if found:
            log = commits_since(found[0])
        tagged = found
    problems = checks(text, entries, log, version, tagged)
    check_ledger(versions(entries), text, problems)
    return problems


def check(git=True, version=None):
    return check_text(CHANGELOG.read_text(encoding="utf-8"), git=git, version=version)


def notes_body(path, version, title=None):
    p = Path(path)
    if not p.exists():
        raise NotesError(f"{path} does not exist")
    text = p.read_text(encoding="utf-8").strip()
    if not text:
        raise NotesError(f"{path} is empty")
    first = text.splitlines()[0]
    if not first.startswith("# "):
        raise NotesError(f"{path} must open with an H1")
    prefix = f"# struds {version}"
    rest = first[len(prefix):] if first.startswith(prefix) else None
    if rest is None or (rest and not rest.startswith(" — ")):
        raise NotesError(f"{path} H1 must be '# struds {version}' or "
                         f"'# struds {version} — <title>', got {first!r}")
    if title and title not in first:
        raise NotesError(f"{path} first line must carry the title {title!r}")
    return text


def sections(text):
    out, current = {}, None
    for line in text.splitlines():
        match = HEADING.match(line)
        if match:
            current = match.group("version")
            out[current] = []
            continue
        if current is not None:
            out[current].append(line)
    return {version: "\n".join(lines) for version, lines in out.items()}


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] != "check":
        print(f"changelog: unknown command {args[0]!r}", file=sys.stderr)
        return 2
    version = None
    if "--version" in args:
        index = args.index("--version")
        if index + 1 >= len(args):
            print("changelog: --version needs a value", file=sys.stderr)
            return 2
        version = args[index + 1]
    try:
        problems = check(git="--no-git" not in args, version=version)
    except subprocess.CalledProcessError as exc:
        print(f"changelog: git failed ({exc.returncode})", file=sys.stderr)
        return 2
    for problem in problems:
        print(f"changelog: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
