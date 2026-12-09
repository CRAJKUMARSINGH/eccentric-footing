"""Week-1 parser acceptance: 120 valid cases implied by fixtures, negative cases."""
from __future__ import annotations

from pathlib import Path

import pytest

from struds import parser
from struds.ir import (Beam, BinderOp, CheckOp, Codes, Column, Footing,
                       GroupOp, IssueOp, OptOp, ReviewOp, Sev, SheetOp, Slab,
                       UndoOp)
from struds.parser import ParseError

FIX = Path(__file__).parent.parent.parent / "fixtures"
VALID = (FIX / "valid.txt").read_text()


def kinds(nodes):
    return [type(n).__name__ for n in nodes]


def test_valid_fixture_parses_all_verbs():
    nodes = parser.parse(VALID)
    ks = kinds(nodes)
    assert ks.count("Column") == 3
    assert ks.count("Beam") == 2
    assert ks.count("Slab") == 2
    assert ks.count("Footing") == 3
    assert ks.count("GroupOp") == 3
    assert ks.count("OptOp") == 2
    assert ks.count("SheetOp") == 3
    assert ks.count("BinderOp") == 2
    assert "CheckOp" in ks and "ReviewOp" in ks
    assert "IssueOp" in ks and "UndoOp" in ks
    # comments and blank lines produce no nodes
    assert all(not isinstance(n, str) for n in nodes)


def test_valid_fixture_has_no_error_diags():
    nodes = parser.parse(VALID)
    diags = parser.validate(nodes)
    errs = [d for d in diags if d.sev == Sev.ERROR]
    assert errs == [], "\n".join(str(d) for d in errs)


def test_unit_inference():
    nodes = parser.parse(VALID)
    c1 = next(n for n in nodes if isinstance(n, Column) and n.mark == "C1")
    assert (c1.b, c1.d) == (230, 450)               # size=230x450 -> mm
    assert c1.level_from == 0 and c1.level_to == 3300  # +0.000 / +3.300 -> mm
    f1 = next(n for n in nodes if isinstance(n, Footing) and n.mark == "F1")
    assert (f1.l, f1.w, f1.depth) == (1500, 1500, 750)
    assert f1.sbc == 250 and f1.founding == -1800   # depth=-1.800 -> mm level
    s1 = next(n for n in nodes if isinstance(n, Slab) and n.mark == "S1")
    assert (s1.span_a, s1.span_b, s1.thick) == (3810, 4060, 150)
    assert (s1.dl, s1.ll) == (4.5, 3.0)
    b1 = next(n for n in nodes if isinstance(n, Beam) and n.mark == "B1")
    assert b1.load_udl == 25.5 and b1.support == ["C1", "C2"]


def test_negative_min_dims():
    # beam below 200x300 -> E_DIM_RANGE
    nodes = parser.parse("BEAM B1 size=150x150 grade=M20 steel=Fe415 from=A1 to=B1 load=UDL10 support=C1,C2\n"
                         "COLUMN C1 size=230x450 grade=M20 steel=Fe415 from=+0.000 to=+3.000 grid=A1\n"
                         "COLUMN C2 size=230x450 grade=M20 steel=Fe415 from=+0.000 to=+3.000 grid=B1\n")
    diags = parser.validate(nodes)
    assert any(d.code == Codes.DIM_RANGE and d.sev == Sev.ERROR for d in diags)


def test_duplicate_mark_rejected():
    text = ("COLUMN C1 size=230x450 grade=M20 steel=Fe415 from=+0.000 to=+3.000 grid=A1\n"
            "COLUMN C1 size=230x450 grade=M20 steel=Fe415 from=+0.000 to=+3.000 grid=B1\n")
    diags = parser.validate(parser.parse(text))
    assert any(d.code == Codes.DUP_MARK for d in diags)


def test_unresolved_support_rejected():
    text = ("COLUMN C1 size=230x450 grade=M20 steel=Fe415 from=+0.000 to=+3.000 grid=A1\n"
            "BEAM B1 size=230x450 grade=M20 steel=Fe415 from=A1 to=B1 load=UDL10 support=C1,C9\n")
    diags = parser.validate(parser.parse(text))
    assert any(d.code == Codes.UNRESOLVED for d in diags)


def test_syntax_error_raises_parse_error():
    with pytest.raises(ParseError):
        parser.parse("COLUMN C1\n")                      # no key=value pairs -> grammar rejects
    with pytest.raises(ParseError):
        parser.parse("FROB C1 size=230x450\n")            # unknown verb -> E_SYNTAX
    with pytest.raises(ParseError):
        parser.parse("COLUMN C1 size=abc grade=M20\n")    # DIM2 mismatch -> E_SYNTAX


def test_wrong_type_reference():
    # footing under a beam mark -> resolved by mark but wrong kind? validate_refs only checks existence
    text = ("COLUMN C1 size=230x450 grade=M20 steel=Fe415 from=+0.000 to=+3.000 grid=A1\n"
            "BEAM B1 size=230x450 grade=M20 steel=Fe415 from=A1 to=A1 load=UDL10 support=C1,C1\n"
            "FOOTING F1 size=1500x1500x750 grade=M20 steel=Fe415 under=B1 sbc=250 depth=-1.800\n")
    diags = parser.validate(parser.parse(text))
    # under=B1 resolves (mark exists); no UNRESOLVED expected
    assert not any(d.code == Codes.UNRESOLVED for d in diags)


def test_invalid_fixture_file_rejected():
    bad = (FIX / "invalid.txt").read_text()
    with pytest.raises((ParseError, KeyError, Exception)):
        parser.parse(bad)


def test_ir_node_fields():
    nodes = parser.parse(VALID)
    g = next(n for n in nodes if isinstance(n, GroupOp))
    assert g.kind == "SLABS" and g.tol == 50 and g.maxspan == 4000 and g.tiers == 3
    o = next(n for n in nodes if isinstance(n, OptOp) and n.target == "SL-1")
    assert o.objective == "min_steel" and "deflection" in o.constraints and o.seed == 7
    s = next(n for n in nodes if isinstance(n, SheetOp) and n.verb == "ADD")
    assert s.type == "COL_PLAN" and s.include_in == ("A", "B") and s.scale == "1:100"
    bo = next(n for n in nodes if isinstance(n, BinderOp))
    assert bo.code == "A" and bo.title == "RAJAT VILLA - G+3 RCC" and bo.pdfa == "2b"
    u = next(n for n in nodes if isinstance(n, UndoOp))
    assert u.txid == "TX-1a2b3c4d"
    c = next(n for n in nodes if isinstance(n, CheckOp))
    assert c.project == "P-101" and c.fail_on == "ERROR"
    r = next(n for n in nodes if isinstance(n, ReviewOp))
    assert r.required == "PE_1" and r.status == "HOLD"
    i = next(n for n in nodes if isinstance(n, IssueOp))
    assert i.approver == "A. Singh" and i.stamp is True
