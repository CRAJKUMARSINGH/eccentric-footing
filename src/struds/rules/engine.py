"""Rule runner. Produces a report and a verdict; never mutates design data."""
from __future__ import annotations

import dataclasses
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from struds.checks import Finding, Sev
from struds.ir import Base, Beam, Column, Footing, Slab
from struds.rules import is456

RULESETS = {"IS456": is456.REGISTRY}


class RuleError(Exception):
    pass


@dataclass(slots=True)
class Report:
    project: str
    rev: str
    input_hash: str
    findings: list[Finding] = field(default_factory=list)
    rules_run: int = 0

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.sev is Sev.ERROR]

    @property
    def warns(self) -> list[Finding]:
        return [f for f in self.findings if f.sev is Sev.WARN]

    def verdict(self, fail_on: Sev = Sev.ERROR) -> str:
        if self.errors:
            return "FAIL"
        if fail_on is Sev.WARN and self.warns:
            return "FAIL"
        if self.warns:
            return "WARN"
        return "PASS"

    def to_text(self) -> str:
        head = (f"CHECK RUN  project={self.project} rev={self.rev}\n"
                f"input {self.input_hash[:16]}  rules {self.rules_run}  "
                f"errors {len(self.errors)}  warns {len(self.warns)}\n" + "-" * 78 + "\n")
        body = "\n".join(
            str(f) for f in sorted(self.findings, key=lambda f: (-f.sev, f.code, f.mark))
        )
        return head + (body or "no findings") + "\n"


def _fields(node: Base) -> dict:
    """Every declared field, including slots ones, as plain data."""
    if dataclasses.is_dataclass(node):
        return dataclasses.asdict(node)
    return dict(vars(node))


def input_hash(nodes: list[Base], project: str, rev: str) -> str:
    """Hash of the design content a report is valid for. Any edit invalidates it."""
    payload = json.dumps(
        {"p": project, "r": rev,
         "n": [[type(n).__name__, _fields(n)] for n in nodes]},
        sort_keys=True, default=str,
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def run(nodes: list[Base], project: str, rev: str,
        rulesets: list[str] | None = None, ast_of=None,
        resolve: bool = True) -> Report:
    names = rulesets or ["IS456"]
    for n in names:
        if n not in RULESETS:
            raise RuleError(f"unknown ruleset {n}")

    resolved: list[Finding] = []
    if resolve:
        from struds import resolve as resolve_pass
        resolved = resolve_pass.resolve(nodes)
    rep = Report(project=project, rev=rev, input_hash=input_hash(nodes, project, rev))
    rep.findings += resolved
    by_mark = {n.mark: n for n in nodes if isinstance(n, (Column, Beam, Slab, Footing))}

    for node in nodes:
        for rule in RULESETS["IS456"].get(type(node), []):
            rep.rules_run += 1
            rep.findings += rule(node)

        # rules needing computed steel
        if isinstance(node, Column) and ast_of:
            rep.rules_run += 1
            rep.findings += is456.col_steel_ratio(node, ast_of(node))
        if isinstance(node, Slab) and ast_of:
            rep.rules_run += 2
            ast = ast_of(node)
            rep.findings += is456.slab_min_steel(node, ast)
            sp = int(node.flags.get("spacing", ["150"])[0])
            rep.findings += is456.slab_spacing(node, sp)
        if isinstance(node, Footing):
            rep.rules_run += 1
            rep.findings += is456.foot_design(node)

    rep.findings.sort(key=lambda f: (-f.sev, f.code, f.mark))
    return rep


def write(rep: Report, out_dir: Path) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"check-{rep.rev}-{rep.input_hash[:12]}.txt"
    path.write_text(rep.to_text())
    return path
