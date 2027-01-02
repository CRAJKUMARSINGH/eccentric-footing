#!/usr/bin/env python3
"""Check a patched eccentric-footing folder.

Usage, from inside the project folder, with its usual Python:
    python path/to/reassess_check.py

All checks run on a temporary copy. The only file written to your folder is
reassess_report.txt. Live STRUDS / STAAD automation is NOT exercised.
"""
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RESERVED = ("nul", "con", "aux", "prn",
            *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10)))
SKIP = ("node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", ".ruff_cache", "dist", ".git",
        *RESERVED)
COL = "COLUMN C1 size=230x450 grade=M25 steel=Fe415 from=+0.000 to=+3.000 grid=A1\n"
lines = []


def say(status, name, detail=""):
    line = f"[{status:4}] {name}" + (f" -- {detail}" if detail else "")
    lines.append(line)
    print(line.encode("ascii", "replace").decode())


def run(args, cwd, timeout=300):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", MPLBACKEND="Agg",
               PYTHONPATH=os.pathsep.join([str(cwd / "src"), str(cwd)]))
    try:
        p = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=timeout,
                           encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, f"timed out after {timeout}s"
    except OSError as exc:
        return -1, str(exc)


def last(text):
    rows = [r for r in text.strip().splitlines() if r.strip()]
    return rows[-1][:200] if rows else "no output"


def tail(text, n=25):
    rows = [r for r in text.strip().splitlines() if r.strip()]
    return rows[-n:]


DATA_SAMPLES = ("Makefile", "fixtures/valid.txt", "fixtures/invalid.txt",
                "design-projects/rajat-villa/input/RAJAT.std",
                "design-projects/rajat-villa/input/RAJAT_FIXED.std",
                "design-projects/rajat-villa/input/RAJATFDR.html",
                "design-projects/rajat-villa/input/DETAILED FOOTING DESIGN.html",
                "fg_boundary_map.py", "tools/verify.py", "struds.db")


def probe(copy, name, code):
    """Run a snippet in the copy; it must print PASS or FAIL as its last line."""
    rc, out = run([sys.executable, "-c", code], copy)
    verdict = last(out)
    if rc == 0 and verdict.startswith(("PASS", "FAIL")):
        say(verdict[:4], name, verdict[5:])
        if verdict.startswith("FAIL"):
            lines.extend("         " + r[:220] for r in tail(out, 20))
    else:
        say("FAIL", name, "could not run: " + verdict)
        lines.extend("         " + r[:400] for r in tail(out, 25))


def robust_copy(root, dst):
    """Copy the tree file-by-file with retries; return the list of failures.

    shutil.copytree aborts (or silently strands whole subtrees) when a single
    source file is transiently locked or rewritten mid-run on this machine,
    which produced copy runs that lost different root files each time. A manual
    walk with per-file retries converts that into either a complete copy or an
    explicit, itemised failure list in the report.
    """
    import fnmatch
    import time as _time

    failures = []
    for folder, dirs, files in os.walk(root):
        keep = []
        for d in dirs:
            if d == ".git" or d in SKIP or any(fnmatch.fnmatch(d, p) for p in SKIP):
                continue
            keep.append(d)
        dirs[:] = keep
        rel = Path(folder).relative_to(root)
        target = dst / rel
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            failures.append(f"{rel or '.'}/ (mkdir): {exc}")
            dirs[:] = []
            continue
        for f in files:
            if f in SKIP or any(fnmatch.fnmatch(f, p) for p in SKIP):
                continue
            src = Path(folder, f)
            out = target / f
            err = None
            for _ in range(4):
                try:
                    shutil.copy2(src, out)
                    err = None
                    break
                except OSError as exc:
                    err = exc
                    _time.sleep(1.5)
            if err is not None:
                failures.append(f"{rel / f}: {err}")
    return failures


def leftovers(root):
    bad = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP and d != ".git"]
        for f in files:
            path = Path(folder, f)
            rel = str(path.relative_to(root))
            if path.suffix in (".rej", ".orig"):
                bad.append(rel)
            elif path.suffix in (".py", ".lark", ".toml", ".md", ".html", ".js", ".json", ".yml", ".ts", ".tsx"):
                text = path.read_text(encoding="utf-8", errors="replace")
                if re.search(r"^<{7} ", text, re.M) and re.search(r"^>{7} ", text, re.M):
                    bad.append(rel + " (conflict markers)")
    return bad


def main():
    root = Path.cwd()
    if not (root / "app_server.py").exists():
        sys.exit("Run this from inside the eccentric-footing project folder.")

    say("INFO", "system", f"{platform.system()} {platform.release()}, Python {platform.python_version()} at {sys.executable}")
    for label, args in [("last commit", ["git", "log", "-1", "--format=%h %ad %s", "--date=iso"]),
                        ("uncommitted files", ["git", "status", "--porcelain"])]:
        rc, out = run(args, root)
        rows = out.strip().splitlines()
        if label == "uncommitted files" and rc == 0:
            say("INFO", label, str(len(rows)))
            lines.extend("         " + r for r in rows[:80])
        else:
            say("INFO", label, last(out))

    bad = leftovers(root)
    say("FAIL" if bad else "PASS", "no half-applied patches", ", ".join(bad[:15]))

    broken = []
    for path in root.rglob("*.py"):
        if any(part in SKIP or part == ".git" for part in path.relative_to(root).parts):
            continue
        try:
            compile(path.read_bytes(), str(path), "exec")
        except (SyntaxError, ValueError) as exc:
            broken.append(f"{path.relative_to(root)}: {exc}")
    say("FAIL" if broken else "PASS", "all Python files are readable", "; ".join(broken[:8]))

    rc, out = run(["git", "ls-files"], root)
    names = out.splitlines() if rc == 0 else []
    lowered = [n.lower() for n in names]
    clash = sorted({n for n in names if lowered.count(n.lower()) > 1})
    say("FAIL" if clash else "PASS", "no file names that collide on Windows", ", ".join(clash[:10]))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        copy = Path(tmp, "r")
        print("Copying the project to a temporary folder (file-by-file, with retries)...")
        failures = robust_copy(root, copy)
        say("FAIL" if failures else "PASS", "copy the project",
            f"{len(failures)} files could not be copied: " + "; ".join(failures[:15]) if failures else "")

        missing = [s for s in DATA_SAMPLES if not (copy / s).exists()]
        say("FAIL" if missing else "PASS", "copy carries the test data files", ", ".join(missing))

        post = ("import app_server\n"
                "c = app_server.app.test_client()\n"
                "def ok(t): return c.post('/parse', json={'text': t}).get_json()\n")
        probe(copy, "nonsense instruction is rejected",
              post + "r = ok('TOTAL GARBAGE'); print('PASS' if r['ok'] is False else 'FAIL approved as valid')")
        probe(copy, "correct instruction is accepted",
              post + f"r = ok({COL!r}); print('PASS' if r['ok'] is True else 'FAIL ' + str(r.get('errors'))[:150])")
        probe(copy, "beam on a missing column is rejected",
              post + f"r = ok({COL!r} + 'BEAM B1 size=230x450 grade=M25 steel=Fe415 from=A1 to=B1 "
              "load=UDL10 support=C1,C9\\n'); print('PASS' if r['ok'] is False else 'FAIL approved')")
        probe(copy, "project name cannot write outside the output folder",
              "import app_server, pathlib\n"
              f"base = pathlib.Path({tmp!r}, 'trav'); out = base / 'x' / 'out'; out.mkdir(parents=True)\n"
              "app_server.NEW_BUILDING_OUT_DIR = out\n"
              "form = dict(name='../../zz_escaped', grid_x='0 4', grid_z='0 4', storeys='1', storey_height='3',\n"
              "  column_yd='0.45', column_zd='0.3', beam_yd='0.45', beam_zd='0.23', floor_ll='2', floor_finish='1',\n"
              "  partition='1', sbc_net='250', founding_depth='1.5', seismic_r='5', seismic_i='1')\n"
              "app_server.app.test_client().post('/new-building', data=form)\n"
              f"found = [p for p in pathlib.Path({tmp!r}).rglob('*zz_escaped*') if out not in p.parents]\n"
              "print('FAIL wrote outside the folder' if found else 'PASS')")
        probe(copy, "home page calculator link works",
              "import app_server\n"
              "r = app_server.app.test_client().get('/calculator/')\n"
              "print('PASS' if r.status_code == 200 and b'brief-import' in r.data else 'FAIL the link does not reach the calculator')")
        probe(copy, "no web address is defined twice",
              "import app_server, collections\n"
              "n = collections.Counter((r.rule, m) for r in app_server.app.url_map.iter_rules()\n"
              "                        for m in r.methods if m in ('GET', 'POST'))\n"
              "d = sorted({k[0] for k, v in n.items() if v > 1})\n"
              "print('FAIL ' + ', '.join(d) if d else 'PASS')")
        probe(copy, "a rejected design can report its reason",
              "from struds.errors import CodeViolation\n"
              "CodeViolation('too thin', field='wall_mm'); print('PASS')")

        for script in ("shear_wall_design.py", "staircase_design.py", "lintel_design.py",
                       "sunshade_design.py", "plinth_beam_design.py", "lift_design.py"):
            if (copy / script).exists():
                rc, out = run([sys.executable, script], copy)
                say("PASS" if rc == 0 else "FAIL", f"{script} runs", "" if rc == 0 else last(out))
                if rc != 0:
                    lines.extend("         " + r[:400] for r in tail(out, 25))
            else:
                say("FAIL", f"{script} runs", "file is missing")

        print("Running the test suite (live STRUDS tests stay off); this can take several minutes...")
        rc, out = run([sys.executable, "-m", "pytest", "tests", "-rfE", "-p", "no:cacheprovider", "--tb=line"],
                      copy, timeout=1800)
        say("PASS" if rc == 0 else "FAIL", "test suite", last(out))
        lines.extend("         " + r[:400] for r in tail(out, 60))

        rc, out = run([sys.executable, "-m", "ruff", "check", "src/struds", "tools"], copy)
        say("PASS" if rc == 0 else "FAIL", "style check (ruff)", last(out))
        if rc != 0:
            lines.extend("         " + r[:400] for r in tail(out, 25))

    (root / "reassess_report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\nSaved reassess_report.txt - upload it in the chat.")


if __name__ == "__main__":
    main()
