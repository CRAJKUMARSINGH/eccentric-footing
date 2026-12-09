"""Basic smoke tests for the STRUDS instruction parser."""
import pytest
from struds.parser import parse, parse_safe
from lark import UnexpectedInput

VALID_LINES = [
    'COLUMN C1  size=230x300 grade=M25 steel=Fe415 from=+0.000 to=+3.000 grid=A1 group=CG-1 zone=Z3',
    'BEAM B1  size=230x450 grade=M25 steel=Fe415 from=A1 to=B1 load=UDL18 support=C1,C2 group=BG-1',
    'SLAB S1  type=2WAY span=3600x4200 thick=125 grade=M25 steel=Fe415 support=B1,B2,B1,B2 load=DL1.5,LL2.0 group=SG-1',
    'FOOTING F1  size=1500x1500x600 grade=M25 steel=Fe415 under=C1 sbc=250 depth=+1.800 group=FG-1',
    '@BINDER BUILD B project=P-1001 rev=R1 title="Test binder" sign=false',
]

@pytest.mark.parametrize("line", VALID_LINES)
def test_valid_line_parses(line):
    tree, err = parse_safe(line)
    assert err is None, f"Parse failed: {err}"
    assert tree is not None

def test_comment_ignored():
    tree, err = parse_safe("# this is a comment")
    assert err is None

def test_full_fixture(tmp_path):
    from pathlib import Path
    fixture = Path(__file__).parent.parent / "fixtures" / "sample_valid.txt"
    if fixture.exists():
        tree, err = parse_safe(fixture.read_text(encoding="utf-8"))
        assert err is None, f"Fixture parse failed: {err}"

def test_rajat_villa_fixture():
    from pathlib import Path
    fixture = Path(__file__).parent.parent / "fixtures" / "rajat_villa.txt"
    if fixture.exists():
        tree, err = parse_safe(fixture.read_text(encoding="utf-8"))
        assert err is None, f"Rajat villa fixture parse failed: {err}"

def test_transform_produces_nodes():
    from pathlib import Path
    from struds.ir import transform
    fixture = Path(__file__).parent.parent / "fixtures" / "sample_valid.txt"
    if not fixture.exists():
        pytest.skip("fixture missing")
    tree, err = parse_safe(fixture.read_text(encoding="utf-8"))
    assert err is None
    nodes = transform(tree)
    assert len(nodes) >= 5
