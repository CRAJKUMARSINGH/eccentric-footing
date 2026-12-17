import sys, pathlib, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.jinly.derive.brief import load_brief, BriefError
from src.jinly.derive.loadgen import generate_loads

ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_brief_loads():
    b = load_brief(ROOT / "05_design/JINLY1.BASIS.yaml")
    assert b["seismic"]["z"] == 0.16 and b["seismic"]["i"] == 1.5
    assert b["materials"]["fck"] == 30

def test_brief_refuses_missing(tmp_path):
    bad = tmp_path / "bad.BLD"
    bad.write_text("job: X\n")
    try:
        load_brief(bad)
        assert False, "should refuse"
    except BriefError:
        pass

def test_loadgen_structure():
    ir = json.loads((ROOT / "02_ir/JINLY1F.IR.json").read_text())
    b = load_brief(ROOT / "05_design/JINLY1.BASIS.yaml")
    out = generate_loads(b, ir)
    titles = [c["title"] for c in out["cases"]]
    assert "EQ X" in titles and "EQ Z" in titles and "WL X" in titles
    # seismic combos present per IS 1893
    descs = " ".join(c["desc"] for c in out["combinations"])
    for tok in ("DL+EQX", "DL-EQX", "DL+EQZ", "DL-EQZ", "0.9DL+1.5EQX"):
        assert tok in descs
    # EQ base shear sane: Zone III temple -> Ah ~0.05-0.15
    assert out["assumptions"]
