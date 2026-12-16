"""Cut a release. Mechanical only: bump, changelog heading, commit, tag.

Every release carries a unique semver number and a unique title; both are
recorded in docs/releases/INDEX.md before anything is written.
"""

import argparse
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tools import changelog  # noqa: E402

INIT = ROOT / "src" / "struds" / "__init__.py"
CHANGELOG = ROOT / "CHANGELOG.md"
LEDGER = ROOT / "docs" / "releases" / "INDEX.md"

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
VERSION_LINE = re.compile(r'^__version__ = "([^"]+)"$', re.M)
UNRELEASED = re.compile(r"^## \[Unreleased\]\s*$", re.M)
ADDED = re.compile(r"^\s*[-*]\s*(Added|Changed)\b", re.M | re.I)
ROW = re.compile(r"^\|\s*(\d+\.\d+\.\d+)\s*\|\s*`([^`]+)`\s*\|\s*`([^`]+)`", re.M)
TITLE = re.compile(r"^[a-z][a-z0-9 ,/+-]{2,59}[a-z0-9]$")


class ReleaseError(Exception):
    pass


def git(*args, check=True):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                          text=True, check=check)


def current_version():
    m = VERSION_LINE.search(INIT.read_text(encoding="utf-8"))
    if not m:
        raise ReleaseError(f"no __version__ literal in {INIT}")
    return m.group(1)


def bump(current, kind):
    major, minor, patch = (int(x) for x in current.split("."))
    if kind == "major":
        return f"{major + 1}.0.0"
    if kind == "minor":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}"


def pending_section(text):
    """Body of [Unreleased], or raise."""
    m = UNRELEASED.search(text)
    if not m:
        raise ReleaseError("CHANGELOG.md has no '## [Unreleased]' heading")
    rest = text[m.end():]
    nxt = re.search(r"^## ", rest, re.M)
    body = (rest[:nxt.start()] if nxt else rest).strip()
    if not body:
        raise ReleaseError("'## [Unreleased]' is empty — nothing to release")
    return body


def infer_kind(body):
    return "minor" if ADDED.search(body) else "patch"


def slugify(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def ledger_rows():
    if not LEDGER.exists():
        raise ReleaseError(f"missing ledger {LEDGER.relative_to(ROOT)}")
    return [(n, t, s) for n, t, s in ROW.findall(LEDGER.read_text(encoding="utf-8"))]


def guard_title(title):
    if not title:
        raise ReleaseError("--title is required")
    if not TITLE.match(title):
        raise ReleaseError(f"title {title!r} must be a lowercase noun phrase, 3-60 chars")
    rows = ledger_rows()
    slug = slugify(title)
    for number, existing, existing_slug in rows:
        if existing.lower() == title.lower():
            raise ReleaseError(f"title already used by {number}: {existing!r}")
        if existing_slug == slug:
            raise ReleaseError(f"slug already used by {number}: {slug!r}")
    return slug


def guards(version, allow_dirty=False):
    if not SEMVER.match(version):
        raise ReleaseError(f"not a semver: {version!r}")
    if version == current_version():
        raise ReleaseError(f"already at {version}")
    if any(number == version for number, _, _ in ledger_rows()):
        raise ReleaseError(f"{version} is already in the ledger — numbers are not reused")
    if git("status", "--porcelain").stdout.strip() and not allow_dirty:
        raise ReleaseError("working tree is dirty — commit or stash first")
    if git("tag", "-l", f"v{version}").stdout.strip():
        raise ReleaseError(f"tag v{version} already exists")


def guard_changelog():
    problems = changelog.check()
    if problems:
        raise ReleaseError("changelog: " + "; ".join(problems))


def current_branch():
    branch = git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if branch in ("", "HEAD"):
        raise ReleaseError(
            f"detached HEAD at {git('rev-parse', '--short', 'HEAD').stdout.strip()} "
            f"— check out the branch first")
    return branch


def guard_remote(branch):
    """The tag must not point past an unpushed parent."""
    if git("rev-parse", "--verify", f"origin/{branch}", check=False).returncode:
        raise ReleaseError(f"no origin/{branch} — push the branch first")
    ahead = git("rev-list", "--count", f"origin/{branch}..HEAD").stdout.strip()
    if ahead and ahead != "0":
        raise ReleaseError(
            f"{ahead} commit(s) not on origin/{branch} — push, then release")


def guard_ci(branch="main"):
    if shutil.which("gh") is None:
        print("release: gh not found, skipping CI check", file=sys.stderr)
        return
    proc = subprocess.run(
        ["gh", "run", "list", "--branch", branch, "--limit", "1",
         "--json", "conclusion,status,headSha"],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise ReleaseError("gh run list failed — check CI by hand")
    runs = json.loads(proc.stdout or "[]")
    if not runs:
        raise ReleaseError(f"no CI run on {branch}")
    run = runs[0]
    head = git("rev-parse", "HEAD").stdout.strip()
    if run["headSha"] != head:
        raise ReleaseError(
            f"newest CI run is {run['headSha'][:8]}, HEAD is {head[:8]} — "
            f"wait for the run on this commit")
    if run["status"] != "completed":
        raise ReleaseError(f"CI still {run['status']} on {run['headSha'][:8]}")
    if run["conclusion"] != "success":
        raise ReleaseError(f"CI {run['conclusion']} on {run['headSha'][:8]}")


def rewrite_changelog(text, version, date, title=None):
    body = pending_section(text)
    heading = f"## [{version}] - {date}"
    if title:
        heading += f" — {title}"
    released = f"{heading}\n\n{body}\n\n"
    return UNRELEASED.sub(lambda _: "## [Unreleased]\n\n" + released.rstrip("\n"),
                          text, count=1)


def record(number, title, slug, date):
    text = LEDGER.read_text(encoding="utf-8")
    row = f"| {number} | `{title}` | `{slug}` | {date} | cut |\n"
    marker = "## Amendments"
    text = text.replace(marker, row + "\n" + marker, 1)
    LEDGER.write_text(text, encoding="utf-8")


def retitle(version, title):
    """Amend the title of an already-recorded release; numbers never move."""
    slug = guard_title(title)
    text = LEDGER.read_text(encoding="utf-8")
    pattern = re.compile(
        r"^(\|\s*" + re.escape(version) + r"\s*\|\s*)`[^`]+`(\s*\|\s*)`[^`]+`",
        re.M)
    if not pattern.search(text):
        raise ReleaseError(f"{version} has no ledger row to retitle")
    LEDGER.write_text(
        pattern.sub(lambda m: f"{m.group(1)}`{title}`{m.group(2)}`{slug}`",
                    text, count=1),
        encoding="utf-8")
    print(f"{version} retitled to {title!r} ({slug})")
    amendment = f"- {version} retitled to `{title}` ({slug})\n"
    text = LEDGER.read_text(encoding="utf-8")
    LEDGER.write_text(text.replace("## Amendments\n\nNone.\n",
                                    "## Amendments\n\n" + amendment, 1),
                      encoding="utf-8")
    return 0


def tag(version, notes, title=None):
    if title:
        git("tag", "-a", f"v{version}", "-F", str(notes),
            "-m", f"{version} — {title}")
    else:
        git("tag", "-a", f"v{version}", "-F", str(notes))


def push(version, branch):
    """Push the release commit and tag; drop the tag if the push fails."""
    proc = git("push", "origin", "HEAD", f"v{version}", check=False)
    if proc.returncode == 0:
        print(f"\npushed v{version} to origin/{branch}")
        return 0
    git("tag", "-d", f"v{version}", check=False)
    head = git("rev-parse", "--short", "HEAD").stdout.strip()
    print(f"\npush failed, tag v{version} dropped. Commit {head} is local:\n"
          f"  retry:  git push origin HEAD v{version}\n"
          f"  undo:   git reset --soft HEAD~1", file=sys.stderr)
    print(proc.stderr.strip(), file=sys.stderr)
    return 1


def verify_tree(version):
    """Verify the bumped tree, not the one the release started from."""
    subprocess.run([sys.executable, "-c",
                    f"import struds; assert struds.__version__ == '{version}', "
                    f"struds.__version__"], cwd=ROOT, check=True)
    problems = changelog.check_text(
        CHANGELOG.read_text(encoding="utf-8"), git=False)
    if problems:
        raise ReleaseError("rewritten changelog: " + "; ".join(problems))
    verify = (["make", "verify"] if shutil.which("make")
              else [sys.executable, "-m", "tools.verify"])
    subprocess.run(verify, cwd=ROOT, check=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("version", nargs="?")
    ap.add_argument("--bump", choices=["patch", "minor", "major"])
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--notes", metavar="FILE",
                    help="default: docs/notes/<version>.md")
    ap.add_argument("--title", metavar="TITLE",
                    help="required: unique lowercase noun phrase, 3-60 chars")
    ap.add_argument("--retitle", metavar="TITLE",
                    help="amend the title of an already-recorded release")
    ap.add_argument("--branch", metavar="NAME",
                    help="default: the checked-out branch")
    ap.add_argument("--push", action="store_true",
                    help="push HEAD and the tag; drop the tag on failure")
    ap.add_argument("--no-ci", action="store_true",
                    help="skip the newest-branch-CI-run guard")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        if args.retitle:
            if not args.version:
                raise ReleaseError("--retitle needs the release version")
            return retitle(args.version, args.retitle)

        text = CHANGELOG.read_text(encoding="utf-8")
        body = pending_section(text)
        current = current_version()
        version = args.version or bump(current, args.bump or infer_kind(body))
        notes = args.notes or f"docs/notes/{version}.md"
        slug = guard_title(args.title)
        changelog.notes_body(notes, version, args.title)
        guard_changelog()
        guards(version, allow_dirty=args.dry_run)
        branch = args.branch or current_branch()
        guard_remote(branch)
        if not args.no_ci:
            guard_ci(branch)

        print(f"{current} -> {version}")
        print(f"  {version} — {args.title}  ({slug})")
        print(f"  branch {branch}")
        print(f"  {len(body.splitlines())} changelog line(s)")
        if args.dry_run:
            print(f"would tag v{version} from {notes}")
            return 0

        INIT.write_text(VERSION_LINE.sub(f'__version__ = "{version}"',
                                         INIT.read_text(encoding="utf-8")),
                        encoding="utf-8")
        rewritten = rewrite_changelog(text, version, args.date, args.title)
        CHANGELOG.write_text(rewritten, encoding="utf-8")
        record(version, args.title, slug, args.date)

        verify_tree(version)

        git("add", str(INIT), str(CHANGELOG), str(LEDGER))
        git("commit", "-m", f"release {version}", "--signoff")
        tag(version, notes, args.title)
        if args.push:
            return push(version, branch)
        print(f"\ntagged v{version}. push with:")
        print(f"  git push origin HEAD v{version}")
        return 0
    except (ReleaseError, changelog.NotesError, subprocess.CalledProcessError) as exc:
        print(f"release: {exc}", file=sys.stderr)
        print("tree may be dirty from a partial cut — inspect, then "
              "git checkout -- src/struds/__init__.py CHANGELOG.md "
              "docs/releases/INDEX.md", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
