"""Smoke test for tasks 4.1 and 4.2 — generate_all / verify_outputs."""
import sys, tempfile, os, json
sys.path.insert(0, r"E:\Rajkumar\eccentric-footing")

try:
    import ezdxf
except ImportError:
    print("ezdxf absent - SKIP")
    sys.exit(0)

from footing_drafting import generate_all, REQUIRED_FIELDS

def make_rec(name, pos):
    return {
        "name": name, "pos": pos,
        "L": 2.2, "B": 2.2, "D": 0.85,
        "xp": 0.0, "yp": 0.0,
        "l": 0.23, "b": 0.45,
        "bars_x": {"dia_mm": 12, "count": 10, "spacing_mm": 200},
        "bars_y": {"dia_mm": 12, "count": 10, "spacing_mm": 200},
        "straps": [], "ok_all": True, "infeasible": False,
    }

records = [make_rec("FG2", "center"), make_rec("FG9", "center")]

with tempfile.TemporaryDirectory() as td:
    report = generate_all(records, td)
    dxf_dir = os.path.join(td, "DXF")

    rpt_path = os.path.join(dxf_dir, "verification_report.json")
    assert os.path.exists(rpt_path), "verification_report.json missing"
    rpt = json.loads(open(rpt_path).read())
    assert rpt["status"] == "PASS", f"report status: {rpt['status']}"

    layout = os.path.join(dxf_dir, "FOOTING_LAYOUT.dxf")
    assert os.path.exists(layout), "FOOTING_LAYOUT.dxf missing"

    tmps = [f for f in os.listdir(dxf_dir) if f.endswith(".tmp")]
    assert tmps == [], f"staged files remain: {tmps}"

    assert os.path.exists(os.path.join(dxf_dir, "FOOTING_BBS.csv")), "BBS CSV missing"

    assert "bar_row_count" in report and report["bar_row_count"] > 0, \
        f"bar_row_count missing or zero: {report.get('bar_row_count')}"

    print("generate_all OK - outputs:", sorted(os.listdir(dxf_dir)))
    print("bar_row_count:", report["bar_row_count"])
    print("record_count:", rpt.get("record_count"))
    print("status:", rpt["status"])
