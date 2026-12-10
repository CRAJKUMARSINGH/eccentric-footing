"""struds CLI. The gate lives here, not in the library."""
from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

from struds import parser, txn
from struds.ir import Beam, Column, Footing, Slab

DB = Path("struds.db")
OUT = Path("out")


def _load(path: Path) -> list:
    nodes = parser.parse(path.read_text())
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
            before = con.execute("SELECT data FROM element WHERE mark=?", (n.mark,)).fetchone()
            data = parser.__dict__ and __import__("json").dumps(
                {k: v for k, v in vars(n).items() if k != "flags"}, default=str)
            con.execute("INSERT OR REPLACE INTO element VALUES (?,?,?)", (n.mark, kind, data))
            ops.append(txn.Op("update" if before else "insert", "element", key,
                              {"data": before[0]} if before else None, {"data": data}))
    con.close()
    return ops


def _apply_ops(ops: list[txn.Op]) -> None:
    con = sqlite3.connect(DB)
    with con:
        con.execute("""CREATE TABLE IF NOT EXISTS element(
            mark TEXT PRIMARY KEY, kind TEXT, data TEXT)""")
        for o in reversed(ops):
            if o.kind == "delete":
                con.execute("DELETE FROM element WHERE mark=?", (o.key["mark"],))
            else:
                kind = "?"
                con.execute("INSERT OR REPLACE INTO element VALUES (?,?,?)",
                            (o.key["mark"], kind, (o.after or {}).get("data", "")))
    con.close()


def cmd_parse(a) -> int:
    nodes = _load(Path(a.file))
    for n in nodes:
        print(type(n).__name__, n.mark, n.line)
    return 0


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
    _apply_ops(j.reverse(a.txid))
    print(f"reverted {a.txid}")
    return 0


def cmd_check(a) -> int:
    from struds.gate import Gate
    from struds.rules import engine
    nodes = _load(Path(a.file))
    rep = engine.run(nodes, a.project, a.rev, a.ruleset.split(","))
    engine.write(rep, OUT / "checks")
    v = Gate(DB).record_check(a.project, a.rev, rep)
    print(rep.to_text())
    print("VERDICT", v)
    return 2 if v == "FAIL" and a.fail_on == "ERROR" else 0


def cmd_review(a) -> int:
    Gate(DB).set_review(a.project, a.rev, a.required, a.status)
    print(f"review {a.required} {a.status}")
    return 0


def cmd_build(a) -> int:
    from struds import pipeline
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
    res = pipeline.run(nodes, a.project, a.rev, a.title, a.approver, OUT,
                       codes=codes, pdfa=a.pdfa)
    for code in codes:
        r = res["binders"][code]
        print(f"BINDER-{code}: {r['binder']}  ({r['pages']} pages, {r['sheets']} sheets)")
    print(f"sheets: {len(res['sheets'])} rendered under {OUT / 'sheets'}")
    return 0


def cmd_binder(a) -> int:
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="struds")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("parse"); s.add_argument("file"); s.set_defaults(fn=cmd_parse)

    s = sub.add_parser("apply"); s.add_argument("file")
    s.add_argument("--dry-run", action="store_true"); s.add_argument("--note", default="")
    s.set_defaults(fn=cmd_apply)

    s = sub.add_parser("undo"); s.add_argument("txid"); s.set_defaults(fn=cmd_undo)

    s = sub.add_parser("check"); s.add_argument("file")
    s.add_argument("--project", required=True); s.add_argument("--rev", required=True)
    s.add_argument("--ruleset", default="IS456"); s.add_argument("--fail-on", default="ERROR")
    s.set_defaults(fn=cmd_check)

    s = sub.add_parser("review"); s.add_argument("--project", required=True)
    s.add_argument("--rev", required=True); s.add_argument("--required", default="PE_1")
    s.add_argument("--status", choices=["HOLD", "CLEAR"], default="HOLD")
    s.set_defaults(fn=cmd_review)

    s = sub.add_parser("binder"); s.add_argument("code", choices=["A", "B"])
    s.add_argument("file"); s.add_argument("--project", required=True)
    s.add_argument("--rev", required=True); s.add_argument("--title", required=True)
    s.add_argument("--approver", required=True); s.add_argument("--pdfa", default="2b")
    s.add_argument("--sheet", action="append", default=[])
    s.set_defaults(fn=cmd_binder)

    s = sub.add_parser("build"); s.add_argument("file")
    s.add_argument("--project", required=True); s.add_argument("--rev", required=True)
    s.add_argument("--title", required=True); s.add_argument("--approver", required=True)
    s.add_argument("--pdfa", default="2b"); s.add_argument("--code", default="AB")
    s.add_argument("--no-gate", action="store_true")
    s.set_defaults(fn=cmd_build)

    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())