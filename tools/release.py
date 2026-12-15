"""Cut a release. Mechanical only: bump, changelog heading, commit, tag."""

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

SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
VERSION_LINE = re.compile(r'^__version__ = "([^"]+)"$', re.M)
UNRELEASED = re.compile(r"^## \[Unreleased\]\s*$", re.M)
ADDED = re.compile(r"^\s*[-*]\s*(Added|Changed)\b", re.M | re.I)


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


def guards(version, allow_dirty=False):
    if not SEMVER.match(version):
        raise ReleaseError(f"not a semver: {version!r}")
    if version == current_version():
        raise ReleaseError(f"already at {version}")
    if git("status", "--porcelain").stdout.strip() and not allow_dirty:
        raise ReleaseError("working tree is dirty — commit or stash first")
    if git("tag", "-l", f"v{version}").stdout.strip():
        raise ReleaseError(f"tag v{version} already exists")


def guard_changelog():
    problems = changelog.check()
    if problems:
        raise ReleaseError("changelog: " + "; ".join(problems))


def guard_ci():
    if shutil.which("gh") is None:
        print("release: gh not found, skipping CI check", file=sys.stderr)
        return
    proc = subprocess.run(
        ["gh", "run", "list", "--branch", "main", "--limit", "1",
         "--json", "conclusion,status,headSha"],
        capture_output=True, text=True)
    if proc.returncode != 0:
        raise ReleaseError("gh run list failed — check CI by hand")
    runs = json.loads(proc.stdout or "[]")
    if not runs:
        raise ReleaseError("no CI run on main")
    run = runs[0]
    if run["status"] != "completed":
        raise ReleaseError(f"CI still {run['status']} on {run['headSha'][:8]}")
    if run["conclusion"] != "success":
        raise ReleaseError(f"CI {run['conclusion']} on {run['headSha'][:8]}")


def rewrite_changelog(text, version, date):
    body = pending_section(text)
    released = f"## [{version}] - {date}\n\n{body}\n\n"
    return UNRELEASED.sub(lambda _: "## [Unreleased]\n\n" + released.rstrip("\n"),
                          text, count=1)


def tag(version, notes):
    git("tag", "-a", f"v{version}", "-F", str(notes))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("version", nargs="?")
    ap.add_argument("--bump", choices=["patch", "minor", "major"])
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--notes", metavar="FILE",
                    help="default: docs/notes/<version>.md")
    ap.add_argument("--no-ci", action="store_true",
                    help="skip the newest-main-CI-run guard")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        text = CHANGELOG.read_text(encoding="utf-8")
        body = pending_section(text)
        current = current_version()
        version = args.version or bump(current, args.bump or infer_kind(body))
        notes = args.notes or f"docs/notes/{version}.md"
        changelog.notes_body(notes, version)
        guard_changelog()
        guards(version, allow_dirty=args.dry_run)
        if not args.no_ci:
            guard_ci()

        print(f"{current} -> {version}")
        print(f"  {len(body.splitlines())} changelog line(s)")
        if args.dry_run:
            print(f"would tag v{version} from {notes}")
            return 0

        verify = (["make", "verify"] if shutil.which("make")
                  else [sys.executable, "-m", "tools.verify"])
        subprocess.run(verify, cwd=ROOT, check=True)
        INIT.write_text(VERSION_LINE.sub(f'__version__ = "{version}"',
                                         INIT.read_text(encoding="utf-8")),
                        encoding="utf-8")
        CHANGELOG.write_text(rewrite_changelog(text, version, args.date),
                             encoding="utf-8")
        git("add", str(INIT), str(CHANGELOG))
        git("commit", "-m", f"release {version}")
        tag(version, notes)
        print(f"\ntagged v{version}. push with:")
        print(f"  git push origin HEAD v{version}")
        return 0
    except (ReleaseError, changelog.NotesError, subprocess.CalledProcessError) as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
