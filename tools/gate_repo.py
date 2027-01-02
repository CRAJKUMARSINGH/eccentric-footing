#!/usr/bin/env python3
"""Repository invariants. Exit 1 on any failure.

These are the structural rules, not the design ones: workflow paths that exist,
markers that are used, packages that parse, and the packaged tree's known gap.
Run bare for everything, `--only R03` for one, `--list` to index.
"""
from __future__ import annotations

import argparse
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml")) if (
    ROOT / ".github" / "workflows").is_dir() else []
PYPROJECTS = sorted(ROOT.rglob("pyproject.toml"))
TEST_PATH = re.compile(r"\bpytest\s+((?:tests|\./tests)\S*)")

#: Top-level entries that exist only in the frozen packaged tree. Compared as
#: ENTRIES, not as file paths — a directory here is one entry, not its contents.
#: The set may not grow: a new packaged-only entry means the canonical tree lost
#: something.
#:
#: The set is now empty: every entry the packaged tree once held alone
#: (`binder/`, `draw/`, `design/`, `sched/`, `opt/`, `projects/`, `review/`,
#: `web/`, `diff.py`, `doctor.py`, `txn.py`, `pipeline.py`, `column_symmetry.py`,
#: `grouping.py`, `gate.py`) has a canonical counterpart, so the gap has closed
#: (see `struds-design-automation/FROZEN.md`). It stays empty; a new
#: packaged-only entry fails R07 because the gap may not reopen.
PACKAGED_ONLY = frozenset()


@dataclass(frozen=True)
class Gate:
    id: str
    about: str
    fn: object


def _p(cond, detail):
    return ("pass" if cond else "fail", detail)


def r01():
    return _p(bool(WORKFLOWS), f"{len(WORKFLOWS)} workflow file(s) under .github/workflows")


def r02():
    bad = []
    for path in PYPROJECTS:
        try:
            tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            bad.append(f"{path.relative_to(ROOT)}: {exc}")
    return _p(not bad, "; ".join(bad) or f"{len(PYPROJECTS)} parsed")


def r03():
    """A workflow that names a test path which does not exist is a red build.

    `defaults.run.working-directory` scopes every `run:` step, so a packaged
    workflow's `pytest tests/unit` resolves under that directory, not the root.
    """
    bad = []
    for wf in WORKFLOWS:
        text = wf.read_text(encoding="utf-8")
        cwd = re.search(r"working-directory:\s*(\S+)", text)
        base = ROOT / cwd.group(1) if cwd else ROOT
        for target in TEST_PATH.findall(text):
            rel = target.rstrip("/").split()[0]
            if not (base / rel).exists():
                bad.append(f"{wf.name}: {rel}")
    return _p(not bad, ", ".join(bad) or "every named path exists")


def r04():
    """A declared marker with no test is a claim about coverage that is not real."""
    bad = []
    for path in PYPROJECTS:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        markers = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("markers", [])
        tests = path.parent / "tests"
        if not markers or not tests.is_dir():
            continue
        corpus = "\n".join(p.read_text(encoding="utf-8", errors="ignore")
                           for p in tests.rglob("test_*.py"))
        for marker in markers:
            name = marker.split(":")[0].strip()
            if not re.search(rf"mark\.{name}\b", corpus):
                bad.append(f"{path.relative_to(ROOT)}: {name}")
    return _p(not bad, ", ".join(bad) or "every declared marker is used")


def r05():
    """--maxfail=1 on a multi-path step hides every failure after the first."""
    bad = []
    for wf in WORKFLOWS:
        for line in wf.read_text(encoding="utf-8").splitlines():
            if "--maxfail" in line and len(TEST_PATH.findall(line)) > 1:
                bad.append(f"{wf.name}: {line.strip()}")
    return _p(not bad, "; ".join(bad) or "no maxfail on multi-path steps")


def r06():
    """An upload-artifact step with no producing step uploads nothing."""
    bad = []
    for wf in WORKFLOWS:
        text = wf.read_text(encoding="utf-8")
        for block in text.split("- name:"):
            if "upload-artifact" in block and "if-no-files-found" not in block:
                bad.append(wf.name)
                break
    return _p(not bad, ", ".join(bad) or "artifacts declare a missing-file policy")


def r07():
    """A packaged-only entry the canonical tree lacks — the gap may not grow."""
    canonical = ROOT / "src" / "struds"
    packaged = ROOT / "struds-design-automation" / "src" / "struds"
    if not packaged.is_dir():
        return "skip", "no packaged tree"
    found = {p.name for p in packaged.iterdir()
             if p.name != "__init__.py" and not (canonical / p.name).exists()}
    new = found - PACKAGED_ONLY
    gone = PACKAGED_ONLY - found
    return _p(not new and not gone,
              f"new {sorted(new) or '-'} / vanished {sorted(gone) or '-'}")


def r08():
    """Two packages both named `struds` with the same console script collide."""
    names = []
    for path in PYPROJECTS:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        name = data.get("project", {}).get("name")
        scripts = data.get("project", {}).get("scripts", {})
        if name:
            names.append((name, tuple(sorted(scripts)), path.relative_to(ROOT)))
    collisions = [(n, s) for n, s, _ in names
                  for n2, s2, _ in names if n == n2 and s == s2 and (n, s) < (n2, s2)]
    return _p(not collisions, f"collide: {collisions}")


def r09():
    """Every tools/ module is runnable as `python -m tools.x`."""
    bad = [p.name for p in (ROOT / "tools").glob("*.py")
           if not p.name.startswith("_") and p.name != "__init__.py"
           and '__name__ == "__main__"' not in p.read_text(encoding="utf-8")]
    return _p(not bad, f"no __main__ guard: {bad}")


def r10():
    """Console-script targets resolve to a file that exists."""
    bad = []
    for path in PYPROJECTS:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        src = path.parent / "src"
        for target in data.get("project", {}).get("scripts", {}).values():
            module = target.split(":")[0]
            if src.is_dir() and not any(
                    (src / Path(*module.split("."))).with_suffix(s).exists()
                    for s in (".py",)):
                bad.append(f"{path.relative_to(ROOT)}: {module}")
    return _p(not bad, ", ".join(bad) or "every target resolves")


def r11():
    """Root scratch files are tracked and must not accumulate.

    The ceiling is what survives the triage. It is deliberately low: the cost
    of a false failure is one deletion, the cost of a loose ceiling is a root
    that quietly fills again.
    """
    loose = [p.name for p in ROOT.glob("_*.py")] + [p.name for p in ROOT.glob("_*.txt")]
    return _p(len(loose) <= 6, f"{len(loose)} underscore-prefixed root files")


def r12():
    """The clause doc is generated; a stale copy is caught by pre-commit too."""
    doc = ROOT / "docs" / "clauses.md"
    return _p(doc.is_file() and doc.stat().st_size > 0, "docs/clauses.md present")


def r13():
    """Each layer declares itself, and the two declarations differ.

    The console scripts now differ, but the import name `struds` still does not,
    so a wrong-layer import is silent. This is the tripwire: a test or a tool
    that loads the frozen copy under the canonical package name fails here.
    """
    marks = {}
    for label, path in (("canonical", ROOT / "src" / "struds" / "__init__.py"),
                        ("legacy", ROOT / "struds-design-automation" / "src" / "struds"
                         / "__init__.py")):
        if not path.is_file():
            continue
        match = re.search(r'^__layer__\s*=\s*"([^"]+)"', path.read_text(encoding="utf-8"),
                          re.MULTILINE)
        marks[label] = match.group(1) if match else None
    ok = marks.get("canonical") == "canonical" and marks.get("legacy") == "legacy"
    return _p(ok, str(marks))


def r14():
    """The analysis phases must be gated on verified sections."""
    path = ROOT / "run_struds_pipeline.py"
    if not path.is_file():
        return "skip", "no pipeline"
    text = path.read_text(encoding="utf-8")
    need = ("def verify_attach", "def last_verify_ok",
            "ANALYSIS_PHASES", "--force")
    missing = [token for token in need if token not in text]
    return _p(not missing, f"missing {missing}")


def r15():
    """Verification must take its requirement from the caller, not a constant."""
    path = ROOT / "run_struds_pipeline.py"
    if not path.is_file():
        return "skip", "no pipeline"
    text = path.read_text(encoding="utf-8")
    return _p("def verify_attach(sections)" in text
              and "SECTIONS_REQUIRED" not in text, "signature is parameterised")


def r16():
    """Verification exports beside the model, never over it."""
    path = ROOT / "run_struds_pipeline.py"
    if not path.is_file():
        return "skip", "no pipeline"
    text = path.read_text(encoding="utf-8")
    return _p("VERIFY_STD" in text and "export_std(target=VERIFY_STD" in text,
              "scratch export target")


def r17():
    """The `.std` readers live outside the pipeline so they test without a desktop."""
    path = ROOT / "run_struds_pipeline.py"
    if not path.is_file():
        return "skip", "no pipeline"
    text = path.read_text(encoding="utf-8")
    return _p("from tools.std_sections import" in text
              and "def sections_in_std" not in text, "parsers are imported")


def r18():
    """Every export outcome `export_std` can report is handled by the caller."""
    path = ROOT / "run_struds_pipeline.py"
    if not path.is_file():
        return "skip", "no pipeline"
    text = path.read_text(encoding="utf-8")
    missing = [how for how in ("'target'", "'discovered'", "'model'", "'none'")
               if how not in text]
    handled = "how in ('discovered', 'model')" in text
    return _p(not missing and handled, f"unhandled {missing} handled={handled}")


def r19():
    """Phase 6 must require an advancing export and record a digest."""
    path = ROOT / "run_struds_pipeline.py"
    if not path.is_file():
        return "skip", "no pipeline"
    text = path.read_text(encoding="utf-8")
    need = ("def phase6_save", "remove_first=False", "digest(STD)", "PHASE6_STATE")
    missing = [token for token in need if token not in text]
    return _p(not missing, f"missing {missing}")


def r20():
    """Demotions are quarantined, and the quarantine is never imported back."""
    q = ROOT / "_quarantine"
    if not q.is_dir():
        return "fail", "_quarantine/ missing"
    problems = []
    for scope in ("src", "tools", "scripts"):
        for path in (ROOT / scope).rglob("*.py"):
            if path.name == "gate_repo.py":
                continue  # this gate names the quarantine in its own rule text
            text = path.read_text(encoding="utf-8", errors="ignore")
            if "_quarantine" in text or "quarantine." in text:
                problems.append(path.relative_to(ROOT).as_posix())
    if not (q / "README.md").is_file():
        problems.append("_quarantine/README.md missing")
    return _p(not problems, f"importers {problems or '-'}")


def r21():
    """Oracles stay independent: no engine import inside tests/oracles."""
    oracle_dir = ROOT / "tests" / "oracles"
    if not oracle_dir.is_dir():
        return "fail", "tests/oracles/ missing"
    bad = []
    for path in sorted(oracle_dir.glob("*.py")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"(?m)^\s*(from|import)\s+struds", text):
            bad.append(path.name)
    differential = ROOT / "tests" / "test_oracles.py"
    return _p(not bad and differential.is_file(),
              f"engine-coupled oracles {bad or '-'}; differential "
              f"{'present' if differential.is_file() else 'missing'}")


def r22():
    """R22: a phase module writes only under its declared ARTEFACT_PREFIX."""
    import ast
    phase_dir = ROOT / "src" / "struds" / "struds"
    writers = {"write_text", "write_bytes", "mkdir", "touch", "replace", "rename"}

    def declared(tree):
        for node in tree.body:
            if (isinstance(node, ast.AnnAssign)
                    and getattr(node.target, "id", "") == "ARTEFACT_PREFIX"
                    or isinstance(node, ast.Assign)
                    and any(getattr(t, "id", "") == "ARTEFACT_PREFIX"
                            for t in node.targets)):
                value = node.value
                if isinstance(value, (ast.Tuple, ast.List)):
                    return tuple(e.value for e in value.elts
                                 if isinstance(e, ast.Constant))
        return ()

    problems = []
    for path in sorted(phase_dir.glob("phase_*.py")):
        text = path.read_text(encoding="utf-8")
        tree = ast.parse(text)
        prefixes = declared(tree)
        if not prefixes:
            problems.append(f"{path.name}: no ARTEFACT_PREFIX")
            continue
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call)
                    and getattr(node.func, "attr", "") in writers):
                continue
            literal = (node.args[0].value if node.args
                       and isinstance(node.args[0], ast.Constant) else None)
            if literal is None:
                if "noqa: r22" not in (ast.get_source_segment(text, node) or ""):
                    problems.append(f"{path.name}:{node.lineno} non-literal path")
            elif not literal.startswith(prefixes):
                problems.append(f"{path.name}:{node.lineno} writes {literal!r} "
                                f"outside {prefixes}")
    return _p(not problems, "; ".join(problems) or "phase write scopes declared")


def r23():
    """R23: no two tracked paths differ only by case (README.md / readme.md).

    Git on Linux tracks both; a Windows or macOS checkout keeps one and the
    other shows as permanently modified.  The repo was bitten once already.
    """
    import subprocess
    try:
        out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True,
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=60).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        return "skip", f"git unavailable ({type(exc).__name__})"
    seen: dict[str, str] = {}
    clashes = []
    for path in filter(None, out.split("\0")):
        key = path.casefold()
        if key in seen and seen[key] != path:
            clashes.append(f"{seen[key]} ~ {path}")
        seen.setdefault(key, path)
    return _p(not clashes, "; ".join(clashes[:5]) or "no case-colliding paths")


def r24():
    """R24: the drawing catalogue renders — every entry resolves, none pending.

    ``peb.drawing_catalog`` builds its entries from ``peb.drawings``
    attributes, so a missing sheet body fails the import here rather than
    inside a run.  Pending slugs must stay out of the selectable catalogue.
    """
    try:
        from peb import drawing_catalog as catalog
        from peb import drawings
    except Exception as exc:                          # noqa: BLE001
        return "fail", f"catalogue import failed: {type(exc).__name__}: {exc}"
    problems = []
    for entry in catalog.CATALOG:
        owner = getattr(entry.fn, "__module__", "")
        if not owner.startswith("peb.drawings"):
            problems.append(f"{entry.slug}: fn from {owner or 'unknown'}")
    pending = {slug for slug, _ in catalog.PENDING}
    overlap = sorted(pending & set(catalog.BY_SLUG))
    if overlap:
        problems.append(f"pending slugs also selectable: {overlap}")
    if not catalog.CORE or "sheet_register" not in catalog.CORE:
        problems.append("core set missing or has no register sheet")
    register = getattr(drawings, "sheet_register", None)
    if register is None or len(register([])) < 200:
        problems.append("register sheet missing or empty")
    return _p(not problems, "; ".join(problems) or
              f"{len(catalog.CATALOG)} entries, {len(pending)} pending")


GATES = (
    Gate("R01", "a workflow exists at the repository root", r01),
    Gate("R02", "every pyproject parses", r02),
    Gate("R03", "workflow test paths exist", r03),
    Gate("R04", "declared markers are used", r04),
    Gate("R05", "no maxfail on multi-path steps", r05),
    Gate("R06", "artifacts declare a missing-file policy", r06),
    Gate("R07", "the packaged-only gap has not grown", r07),
    Gate("R08", "no duplicate package name and script", r08),
    Gate("R09", "tools modules are runnable", r09),
    Gate("R10", "console-script targets resolve", r10),
    Gate("R11", "root scratch files are bounded", r11),
    Gate("R12", "the clause doc exists", r12),
    Gate("R13", "each layer declares itself", r13),
    Gate("R14", "analysis is gated on verified sections", r14),
    Gate("R15", "the verify requirement is parameterised", r15),
    Gate("R16", "verification does not overwrite the model export", r16),
    Gate("R17", "the .std readers are importable without a desktop", r17),
    Gate("R18", "every export outcome is handled", r18),
    Gate("R19", "phase 6 requires an advancing export", r19),
    Gate("R20", "demoted code stays quarantined", r20),
    Gate("R21", "oracles are independent of the engine", r21),
    Gate("R22", "phases write only under ARTEFACT_PREFIX", r22),
    Gate("R23", "no tracked paths collide by case", r23),
    Gate("R24", "the drawing catalogue renders and stays honest", r24),
)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only")
    args = ap.parse_args(argv)
    if args.list:
        for g in GATES:
            print(f"{g.id}  {g.about}")
        return 0
    chosen = [g for g in GATES if not args.only or g.id == args.only]
    if not chosen:
        print(f"unknown gate {args.only}", file=sys.stderr)
        return 2
    failed = 0
    for g in chosen:
        try:
            status, detail = g.fn()
        except Exception as exc:                       # noqa: BLE001
            status, detail = "fail", f"{type(exc).__name__}: {exc}"
        print(f"{g.id} {status.upper():4s} {g.about}: {detail}")
        failed += status == "fail"
    print(f"\n{len(chosen) - failed}/{len(chosen)} not failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
