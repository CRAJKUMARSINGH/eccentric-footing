"""Parse → IR. No I/O, no DB. Pure function so it is trivially testable."""
from __future__ import annotations

from pathlib import Path

from lark import Lark, Token, Tree, UnexpectedInput

from struds.ir import (
    Base,
    Beam,
    BinderOp,
    CheckOp,
    Codes,
    Column,
    Diag,
    Footing,
    GroupOp,
    IssueOp,
    OptOp,
    ReviewOp,
    Sev,
    SheetOp,
    Slab,
    UndoOp,
    dim2,
    dim3,
    level,
    mm,
    validate_beam,
    validate_column,
    validate_footing,
    validate_refs,
    validate_slab,
)

_GRAMMAR = (Path(__file__).parent / "grammar" / "instruction.lark").read_text(encoding="utf-8")
_PARSER = Lark(_GRAMMAR, parser="lalr", propagate_positions=True, lexer="contextual",
               keep_all_tokens=True)


class ParseError(Exception):
    def __init__(self, diag: Diag):
        super().__init__(str(diag))
        self.diag = diag


def _flags(t: Tree) -> dict[str, str | bool]:
    out: dict[str, str | bool] = {}
    for c in t.children:
        if isinstance(c, Tree) and c.data == "flag":
            tok = c.children[0]
            if isinstance(tok, Tree):                     # note: "--note=" ESCSTR
                out["note"] = str(tok.children[-1]).strip('"')
                continue
            name = tok.type.lower()
            out[name] = True
    return out


def _kv(t: Tree) -> dict[str, str]:
    """*_kv tree -> {key: raw value}. Children: [key, '=', v1, ',', v2, ...].
    Multi-value keys (support=C1,C2) are re-joined."""
    k = t.children[0]
    v = "".join(str(c) for c in t.children[2:] if isinstance(c, Token))
    return {str(k).lower(): str(v)}


def _collect_kv(t: Tree) -> tuple[dict[str, str], dict]:
    kv: dict[str, str] = {}
    for c in t.children:
        if isinstance(c, Tree) and c.data.endswith("_kv"):
            kv.update(_kv(c))
    return kv, _flags(t)


def _tok(t: Tree, ttype: str) -> Token:
    """First direct child token of the given type (keep_all_tokens is on)."""
    for c in t.children:
        if isinstance(c, Token) and c.type == ttype:
            return c
    raise ParseError(Diag("E_SYNTAX", Sev.ERROR, getattr(t, "meta", None) and t.meta.line or 0,
                          f"missing {ttype} token"))


def _mark(t: Tree) -> str:
    return str(_tok(t, "MARK"))


def _col(t: Tree, line: int) -> Column:
    kv, fl = _collect_kv(t)
    b, d = dim2(kv["size"])
    return Column(mark=_mark(t), line=line, flags=fl, b=b, d=d,
                  grade=kv["grade"].upper(), steel=kv["steel"],
                  level_from=level(kv["from"]), level_to=level(kv["to"]),
                  grid=kv["grid"], group=kv.get("group"), zone=kv.get("zone", "Z3"))


def _beam(t: Tree, line: int) -> Beam:
    kv, fl = _collect_kv(t)
    b, d = dim2(kv["size"])
    return Beam(mark=_mark(t), line=line, flags=fl, b=b, d=d,
                grade=kv["grade"].upper(), steel=kv["steel"],
                grid_from=kv["from"], grid_to=kv["to"],
                load_udl=float(kv["load"][3:]),
                support=[s.strip() for s in kv["support"].split(",")],
                group=kv.get("group"))


def _slab(t: Tree, line: int) -> Slab:
    kv, fl = _collect_kv(t)
    if "type" not in kv:
        fl["type_assumed"] = True
    a, b = (int(x) for x in kv["span"].split("x"))
    dl, ll = kv["load"].split(",")
    return Slab(mark=_mark(t), line=line, flags=fl, way=kv.get("type", "2WAY").upper(),
                span_a=a, span_b=b, thick=mm(kv["thick"]),
                grade=kv["grade"].upper(), steel=kv["steel"],
                support=[s.strip() for s in kv["support"].split(",")],
                dl=float(dl[2:]), ll=float(ll[2:]), group=kv.get("group"))


def _footing(t: Tree, line: int) -> Footing:
    kv, fl = _collect_kv(t)
    lft, w, dep = dim3(kv["size"])
    return Footing(mark=_mark(t), line=line, flags=fl, l=lft, w=w, depth=dep,
                   grade=kv["grade"].upper(), steel=kv["steel"],
                   under=kv["under"], sbc=mm(kv["sbc"]),
                   founding=level(kv["depth"]), group=kv.get("group"))


def _group(t: Tree, line: int) -> GroupOp:
    kv, fl = _collect_kv(t)
    kind = str(_tok(t, "GROUP_KIND")).upper()
    return GroupOp(mark=f"@GROUP:{kind}", line=line, flags=fl, kind=kind,
                   tol=mm(kv.get("tol", "0")),
                   maxspan=int(kv["maxspan"]) if "maxspan" in kv else None,
                   tiers=int(kv["tiers"]) if "tiers" in kv else None,
                   by=kv.get("by"), drift=float(kv["drift"]) if "drift" in kv else None,
                   sbc_band=int(kv["sbc_band"]) if "sbc_band" in kv else None,
                   target=kv.get("group"))


def _opt(t: Tree, line: int) -> OptOp:
    kv, fl = _collect_kv(t)
    tgt = next(c for c in t.children if isinstance(c, Tree) and c.data == "opt_target")
    ttoks = [c for c in tgt.children if isinstance(c, Token)]
    if any(c.type == "MARK" for c in ttoks):
        kind, target = "FOOTING", str(_tok(tgt, "MARK"))
    else:
        kind = str(_tok(tgt, "GROUP_KIND")).upper()
        target = str(ttoks[-1])
    return OptOp(mark=f"@OPTIMISE:{target}", line=line, flags=fl,
                 target_kind=kind, target=target,
                 objective=kv["objective"],
                 constraints=[c.strip() for c in kv.get("constraint", "").split(",") if c.strip()],
                 allow_thick_var=int(kv.get("allow_thick_var", "0")),
                 allow_grade_up=kv.get("allow_grade_up", "false").lower() == "true",
                 seed=int(kv.get("seed", "0")))


def _sheet(t: Tree, line: int) -> SheetOp:
    kv, fl = _collect_kv(t)
    verb = str(_tok(t, "SHEET_VERB")).upper()
    inc = tuple(x.strip() for x in kv.get("include_in", "A,B").split(","))
    return SheetOp(mark=f"@SHEET:{kv.get('type', '')}", line=line, flags=fl,
                   verb=verb, type=kv.get("type", "").upper(), scope=kv.get("scope", ""),
                   project=kv.get("project", ""), include_in=inc,
                   scale=kv.get("scale", "1:100"), after=kv.get("after"))


def _binder(t: Tree, line: int) -> BinderOp:
    kv, fl = _collect_kv(t)
    verb = str(_tok(t, "BINDER_VERB")).upper()
    code = ""
    for c in t.children:
        if isinstance(c, Tree) and c.data == "binder_kv":
            for tok in c.children:
                if isinstance(tok, Token) and str(tok).strip().upper() in ("A", "B"):
                    code = str(tok).strip().upper()
    return BinderOp(mark=f"@BINDER:{code}", line=line, flags=fl, verb=verb, code=code,
                    project=kv.get("project", ""), rev=kv.get("rev", ""),
                    title=kv.get("title", "").strip('"'),
                    pdfa=kv.get("pdfa", "2b").lower(),
                    sign=kv.get("sign", "true").lower() == "true")


def _check(t: Tree, line: int) -> CheckOp:
    kv, fl = _collect_kv(t)
    return CheckOp(mark="@CHECK", line=line, flags=fl, project=kv.get("project", ""),
                   ruleset=[r.strip() for r in kv.get("ruleset", "").split(",") if r.strip()],
                   fail_on=kv.get("fail_on", "ERROR"))


def _review(t: Tree, line: int) -> ReviewOp:
    kv, fl = _collect_kv(t)
    return ReviewOp(mark="@REVIEW", line=line, flags=fl, project=kv.get("project", ""),
                    required=kv.get("required", ""), status=kv.get("status", "HOLD"))


def _issue(t: Tree, line: int) -> IssueOp:
    kv, fl = _collect_kv(t)
    return IssueOp(mark="@ISSUE", line=line, flags=fl, project=kv.get("project", ""),
                   rev=kv.get("rev", ""), approver=kv.get("approver", "").strip('"'),
                   stamp=kv.get("stamp", "true").lower() == "true")


def _undo(t: Tree, line: int) -> UndoOp:
    return UndoOp(mark="@UNDO", line=line, flags=_flags(t), txid=str(_tok(t, "UNDOID")))


_BUILD = {"column": _col, "beam": _beam, "slab": _slab, "footing": _footing,
          "group": _group, "opt": _opt, "sheet": _sheet, "binder": _binder,
          "check": _check, "review": _review, "issue": _issue, "undo": _undo}


def parse(text: str) -> list[Base]:
    """Parse a whole instruction file. Raises ParseError on the first syntax fault."""
    try:
        tree = _PARSER.parse(text)
    except UnexpectedInput as e:
        raise ParseError(Diag("E_SYNTAX", Sev.ERROR, e.line or 1,
                              f"{e.get_context(text).strip()!r} — {type(e).__name__}")) from None

    out: list[Base] = []
    for line in tree.children:
        instr = line.children[0]
        if not isinstance(instr, Tree):
            continue                      # comment or blank line
        node = instr.children[0]
        while isinstance(node, Tree) and node.data not in _BUILD and len(node.children) == 1:
            node = node.children[0]          # unwrap elem -> column|beam|slab|footing
        if not isinstance(node, Tree):
            continue
        fn = _BUILD.get(node.data)
        if fn is None:
            raise ParseError(Diag("E_UNKNOWN_VERB", Sev.ERROR, node.meta.line, node.data))
        out.append(fn(node, node.meta.line))
    return out


def parse_file(path: str | Path) -> list[Base]:
    return parse(Path(path).read_text(encoding="utf-8"))


def parse_safe(text: str) -> tuple:
    """Returns (nodes, None) or (None, error_message)."""
    try:
        return parse(text), None
    except ParseError as e:
        return None, str(e)


def validate(nodes: list[Base]) -> list[Diag]:
    """Semantic pass: duplicates, cross-refs, code sanity. Errors block commit."""
    diags: list[Diag] = []
    index: dict[str, type] = {}
    for n in nodes:
        if isinstance(n, (Column, Beam, Slab, Footing)):
            if n.mark in index:
                diags.append(Diag(Codes.DUP_MARK, Sev.ERROR, n.line, f"duplicate mark {n.mark}"))
            index[n.mark] = type(n)
            if isinstance(n, Column):
                diags += validate_column(n)
            elif isinstance(n, Beam):
                diags += validate_beam(n)
            elif isinstance(n, Slab):
                diags += validate_slab(n)
            else:
                diags += validate_footing(n)
    diags += validate_refs(nodes, index)
    return diags
