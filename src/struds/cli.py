#!/usr/bin/env python3
"""struds CLI — the gate lives here, not in the library.

Legacy list-dispatch commands (kept for the console-script contract):

    struds parse     <file>   — list the parsed IR nodes
    struds check     <file>   — validate + IS 456 semantic checks
    struds component <name>   — design a component (staircase, lift_well, …)
    struds gen       <type> [key=value …] [--out FILE] — emit a STAAD .STD
    struds staad     [--execute] — OpenSTAAD preflight / live bridge
    struds version            — print version

Ported from the packaged engine (argparse subcommands, ``main(argv) -> int``):

    struds group     <file>   — justify and audit component groups
    struds apply     <file>   — apply instruction lines, journalled and reversible
    struds undo      <txid>   — reverse a transaction
    struds review    --project --rev — set the issue-review gate
    struds binder    A|B <file> — compile one binder
    struds build     <file>   — full sheet + binder build
    struds draw-dxf  <file> --sheet --scope --project --rev --out — native DXF
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from struds import parser, txn

DB = Path("struds.db")
OUT = Path("out")


# ── legacy list-dispatch commands (console-script contract) ───────────────────
def cmd_parse(args):
    from struds.parser import parse_safe
    path = Path(args[0]) if args else None
    text = path.read_text(encoding="utf-8") if path else sys.stdin.read()
    nodes, err = parse_safe(text)
    if err:
        print(f"PARSE ERROR:\n{err}", file=sys.stderr)
        sys.exit(1)
    for n in nodes:
        print(f"{type(n).__name__:10} {n.mark}")


def cmd_check(args):
    """Parse + semantic validate, print diagnostics, exit 1 on errors."""
    from struds.ir import transform, validate_all
    from struds.parser import parse_safe
    path = Path(args[0]) if args else None
    text = path.read_text(encoding="utf-8") if path else sys.stdin.read()
    tree, err = parse_safe(text)
    if err:
        print(f"PARSE ERROR:\n{err}", file=sys.stderr)
        sys.exit(1)
    nodes = transform(tree)
    diags = validate_all(nodes)
    errors = [d for d in diags if d.sev.value == "ERROR"]
    warns  = [d for d in diags if d.sev.value == "WARN"]
    for d in diags:
        print(d)
    if errors:
        print(f"\nFAIL — {len(errors)} error(s), {len(warns)} warning(s)")
        sys.exit(1)
    print(f"OK — {len(nodes)} node(s), 0 errors, {len(warns)} warning(s)")
    sys.exit(0)


def cmd_version(_):
    from struds import __version__
    print(f"struds {__version__}")


def cmd_staad(args):
    """OpenSTAAD bridge — preflight by default, --execute to drive the live GUI."""
    from struds.staad_openstaad import main as staad_main
    sys.exit(staad_main(args))


def cmd_component(args):
    """Design a component via the struds.components REGISTRY.

    Usage: ``struds component <name> [key=value ...]`` — values are parsed as
    JSON when possible, else kept as strings. Prints the design dict as JSON.
    """
    from struds.components import REGISTRY

    if not args or args[0] in ("-h", "--help"):
        print("Usage: struds component <name> [key=value ...]")
        for name, (_fn, desc) in REGISTRY.items():
            print(f"  {name:20s} {desc}")
        sys.exit(0)
    name = args[0]
    if name not in REGISTRY:
        print(f"Unknown component {name!r}. Valid: {', '.join(REGISTRY)}", file=sys.stderr)
        sys.exit(1)
    params = {}
    for token in args[1:]:
        key, sep, value = token.partition("=")
        if not sep:
            print(f"Malformed parameter {token!r} (expected key=value)", file=sys.stderr)
            sys.exit(1)
        try:
            params[key] = json.loads(value)
        except json.JSONDecodeError:
            params[key] = value
    try:
        result = REGISTRY[name][0](**params)
    except (TypeError, ValueError) as exc:
        print(f"Design failed: {exc}", file=sys.stderr)
        sys.exit(2)
    print(json.dumps(result, indent=2))


def cmd_gen(args):
    """Emit a parametric STAAD.Pro .STD command file.

    Usage: ``struds gen <type> [key=value ...] [--out FILE]`` where ``type`` is
    one of the STAAD generators (shear-wall, lift-core, stair, sunshade). Without
    ``--out`` the file text is written to stdout.
    """
    from struds.staad_generators import GENERATORS

    if not args or args[0] in ("-h", "--help"):
        print("Usage: struds gen <type> [key=value ...] [--out FILE]")
        for name in GENERATORS:
            print(f"  {name}")
        sys.exit(0)

    out_path, tokens, i = None, [], 0
    while i < len(args):
        if args[i] == "--out" and i + 1 < len(args):
            out_path = Path(args[i + 1])
            i += 2
        else:
            tokens.append(args[i])
            i += 1

    name = tokens[0]
    if name not in GENERATORS:
        print(f"Unknown generator {name!r}. Valid: {', '.join(GENERATORS)}", file=sys.stderr)
        sys.exit(1)
    params = {}
    for token in tokens[1:]:
        key, sep, value = token.partition("=")
        if not sep:
            print(f"Malformed parameter {token!r} (expected key=value)", file=sys.stderr)
            sys.exit(1)
        try:
            params[key] = json.loads(value)
        except json.JSONDecodeError:
            params[key] = value
    try:
        result = GENERATORS[name](**params)
    except (TypeError, ValueError) as exc:
        print(f"Generation failed: {exc}", file=sys.stderr)
        sys.exit(2)
    if out_path:
        out_path.write_text(result.text, encoding="utf-8")
        print(f"wrote {out_path} ({result.filename})")
    else:
        print(result.text)


CMDS = {"parse": cmd_parse, "check": cmd_check, "version": cmd_version,
        "staad": cmd_staad, "component": cmd_component, "gen": cmd_gen}


# ── ported packaged commands (argparse) ───────────────────────────────────────
def _load(path: Path) -> list:
    nodes = parser.parse(path.read_text(encoding="utf-8-sig"))
    diags = parser.validate(nodes)
    for d in diags:
        print(d, file=sys.stderr)
    if any(d.sev.value == "ERROR" for d in diags):
        raise SystemExit(2)
    return nodes


def _write(nodes: list) -> list[txn.Op]:
    con = sqlite3.connect(DB)
    ops: list[txn.Op] = []
    with con:
        con.execute("""CREATE TABLE IF NOT EXISTS element(
            mark TEXT PRIMARY KEY, kind TEXT, data TEXT)""")
        for n in nodes:
            kind = type(n).__name__
            key = {"mark": n.mark}
            before = con.execute(
                "SELECT kind, data FROM element WHERE mark=?", (n.mark,)).fetchone()
            data = json.dumps(
                {k: v for k, v in vars(n).items() if k != "flags"}, default=str)
            con.execute("INSERT OR REPLACE INTO element VALUES (?,?,?)", (n.mark, kind, data))
            ops.append(txn.Op("update" if before else "insert", "element", key,
                              {"kind": before[0], "data": before[1]} if before else None,
                              {"kind": kind, "data": data}))
    con.close()
    return ops


def _apply_ops(ops: list[txn.Op]) -> None:
    with closing(sqlite3.connect(DB)) as con, con:
        con.execute("""CREATE TABLE IF NOT EXISTS element(
            mark TEXT PRIMARY KEY, kind TEXT, data TEXT)""")
        con.execute("BEGIN IMMEDIATE")
        for op in ops:
            mark = op.key["mark"]
            current = con.execute(
                "SELECT kind, data FROM element WHERE mark=?", (mark,)
            ).fetchone()
            expected = op.before
            if expected is not None and (
                current is None or current[1] != expected["data"]
                or current[0] != expected.get("kind", current[0])
            ):
                raise txn.TxnError(f"{mark} changed since this transaction")
            if expected is None and current is not None:
                raise txn.TxnError(f"{mark} already exists")
            if op.kind == "delete":
                con.execute("DELETE FROM element WHERE mark=?", (mark,))
            else:
                restored = op.after
                kind = restored.get("kind", current[0] if current else "?")
                con.execute("INSERT OR REPLACE INTO element VALUES (?,?,?)",
                            (mark, kind, restored["data"]))


def cmd_apply(a) -> int:
    nodes = _load(Path(a.file))
    if a.dry_run:
        for n in nodes:
            print("would apply", type(n).__name__, n.mark)
        return 0
    j = txn.Journal(Path("."))
    txid = j.open()
    ops = _write(nodes)
    j.commit(txid, ops, a.note)
    print(f"applied {len(nodes)} line(s)  {txid}")
    return 0


def cmd_undo(a) -> int:
    j = txn.Journal(Path("."))
    try:
        _apply_ops(j.reverse(a.txid))
    except txn.TxnError as exc:
        print(f"UNDO: {exc}", file=sys.stderr)
        return 2
    print(f"reverted {a.txid}")
    return 0


def cmd_review(a) -> int:
    from struds.gate import Gate

    Gate(DB).set_review(a.project, a.rev, a.required, a.status)
    print(f"review {a.required} {a.status}")
    return 0


def cmd_group(a) -> int:
    from struds.column_symmetry import group_columns
    from struds.grouping import report_text, review_groups

    try:
        evidence = json.loads(a.evidence.read_text(encoding="utf-8-sig")) if a.evidence else None
        nodes = _load(Path(a.file))
        report = review_groups(nodes, evidence)
        report["input_diagnostics"] = [str(diag) for diag in parser.validate(nodes)]
        if a.column_loads:
            inputs = json.loads(a.column_loads.read_text(encoding="utf-8-sig"))
            report["column_symmetry"] = group_columns(nodes, inputs)
        text = json.dumps(report, indent=2) + "\n" if a.json else report_text(report)
        if a.output:
            a.output.write_text(text, encoding="utf-8")
        else:
            print(text, end="")
    except (OSError, ValueError) as exc:
        print(f"GROUP: {exc}", file=sys.stderr)
        return 2
    return 2 if report["conflicting_declarations"] or any(
        group["failed_checks"] for group in report["groups"]
    ) else 0


def cmd_bindera(a) -> int:
    from struds.binder import compile as binder_build
    from struds.binder.registry import Registry, SheetRecord
    from struds.gate import Gate, GateError
    from struds.rules import engine
    nodes = _load(Path(a.file))
    h = engine.input_hash(nodes, a.project, a.rev)
    try:
        Gate(DB).require(a.project, a.rev, h)
    except GateError as e:
        print(f"GATE: {e}", file=sys.stderr)
        return 3
    reg = Registry()
    for s in a.sheet:
        t, scope, inc = s.split(":")
        reg.add(SheetRecord(t, scope, a.project, tuple(inc.split(",")), "1:100", 0, a.rev,
                            str(OUT / "sheets" / f"{t}-{scope}.pdf")))
    res = binder_build.build(binder_build.BuildRequest(
        code=a.code, project=a.project, rev=a.rev, title=a.title,
        approver=a.approver, pdfa=a.pdfa, out_dir=OUT), reg)
    print(res["binder"], res["pages"], "pages")
    return 0


def cmd_build(a) -> int:
    from struds import pipeline
    from struds.design.adapter import AdapterError
    from struds.gate import Gate, GateError
    from struds.rules import engine
    nodes = _load(Path(a.file))
    rep = engine.run(nodes, a.project, a.rev, ["IS456"])
    engine.write(rep, OUT / "checks")
    v = Gate(DB).record_check(a.project, a.rev, rep)
    print("check verdict:", v)
    if not a.no_gate:
        h = engine.input_hash(nodes, a.project, a.rev)
        try:
            Gate(DB).require(a.project, a.rev, h)
        except GateError as e:
            print(f"GATE: {e}", file=sys.stderr)
            return 3
    codes = tuple(c for c in a.code if c in "AB") or ("A", "B")
    try:
        res = pipeline.run(nodes, a.project, a.rev, a.title, a.approver, OUT,
                           codes=codes, pdfa=a.pdfa)
    except AdapterError as exc:
        print(f"MODEL: {exc}", file=sys.stderr)
        return 4
    for code in codes:
        r = res["binders"][code]
        print(f"BINDER-{code}: {r['binder']}  ({r['pages']} pages, {r['sheets']} sheets)")
    print(f"sheets: {len(res['sheets'])} rendered under {OUT / 'sheets'}")
    return 0


def cmd_draw_dxf(a) -> int:
    from struds.binder.registry import SheetRecord
    from struds.design import adapter, marks
    from struds.draw import dispatch

    nodes = _load(Path(a.file))
    if a.sheet not in dispatch.RENDER:
        print(f"Unknown sheet type: {a.sheet}", file=sys.stderr)
        return 2
    if a.sheet.endswith("_SECTION") and a.scope == "ALL":
        print("Select an individual element with --scope for a section sheet", file=sys.stderr)
        return 2
    try:
        model = adapter.build(nodes, a.project, a.rev, "FOR REVIEW",
                              marks.Ledger(a.out.with_suffix(".marks.json")))
        record = SheetRecord(a.sheet, a.scope, a.project, ("A",), "NTS", 0, a.rev, "")
        dispatch.render_dxf(record, model, a.out)
    except (adapter.AdapterError, dispatch.DispatchError, OSError) as exc:
        print(f"DXF: {exc}", file=sys.stderr)
        return 2
    print(a.out)
    return 0


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="struds")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("group", help="justify and audit component groups")
    s.add_argument("file")
    s.add_argument("--evidence", type=Path, help="optional member check evidence in JSON")
    s.add_argument("--column-loads", type=Path,
                   help="grid coordinates and column load cases in JSON")
    s.add_argument("--json", action="store_true", help="write a machine-readable report")
    s.add_argument("--output", type=Path, help="save the report to a file")
    s.set_defaults(fn=cmd_group)

    s = sub.add_parser("apply")
    s.add_argument("file")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--note", default="")
    s.set_defaults(fn=cmd_apply)

    s = sub.add_parser("undo")
    s.add_argument("txid")
    s.set_defaults(fn=cmd_undo)

    s = sub.add_parser("review")
    s.add_argument("--project", required=True)
    s.add_argument("--rev", required=True)
    s.add_argument("--required", default="PE_1")
    s.add_argument("--status", choices=["HOLD", "CLEAR"], default="HOLD")
    s.set_defaults(fn=cmd_review)

    s = sub.add_parser("binder")
    s.add_argument("code", choices=["A", "B"])
    s.add_argument("file")
    s.add_argument("--project", required=True)
    s.add_argument("--rev", required=True)
    s.add_argument("--title", required=True)
    s.add_argument("--approver", required=True)
    s.add_argument("--pdfa", default="2b")
    s.add_argument("--sheet", action="append", default=[])
    s.set_defaults(fn=cmd_bindera)

    s = sub.add_parser("build")
    s.add_argument("file")
    s.add_argument("--project", required=True)
    s.add_argument("--rev", required=True)
    s.add_argument("--title", required=True)
    s.add_argument("--approver", required=True)
    s.add_argument("--pdfa", default="2b")
    s.add_argument("--code", default="AB")
    s.add_argument("--no-gate", action="store_true")
    s.set_defaults(fn=cmd_build)

    s = sub.add_parser("draw-dxf", help="export a native editable sheet in paper millimetres")
    s.add_argument("file")
    s.add_argument("--sheet", required=True)
    s.add_argument("--scope", default="ALL")
    s.add_argument("--project", required=True)
    s.add_argument("--rev", required=True)
    s.add_argument("--out", type=Path, required=True)
    s.set_defaults(fn=cmd_draw_dxf)

    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help"):
        print("Usage: struds <parse|check|staad|component|gen|version|"
              "group|apply|undo|review|binder|build|draw-dxf> [args]")
        return 0
    cmd = argv[0].lower()
    if cmd in CMDS:
        CMDS[cmd](argv[1:])
        return 0
    args = _build_parser().parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    raise SystemExit(main())
