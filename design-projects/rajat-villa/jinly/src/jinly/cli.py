"""jinly CLI — see VEN.txt Part H."""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from src.jinly.analyse.fingerprint import fingerprint
from src.jinly.review.rules import REGISTRY
from src.jinly.review.decide import decide

def main():
    ap = argparse.ArgumentParser(prog="jinly")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fingerprint"); p.add_argument("--in", dest="inp", required=True)
    p.add_argument("--out"); p.set_defaults(fn=lambda a: print(json.dumps(fingerprint(a.inp), indent=2)))
    p = sub.add_parser("review"); p.add_argument("--ir", required=True); p.set_defaults(fn=review)
    p = sub.add_parser("status"); p.add_argument("--root", default="."); p.set_defaults(fn=status)
    a = ap.parse_args(); a.fn(a)

def review(a):
    ir = json.loads(pathlib.Path(a.ir).read_text())
    cfg = {"seismic":{"zone_factor":0.16,"drift_limit":0.004},"materials":{"fck":25},"loads":{"ll_congregation_kNm2":5.0}}
    findings = []
    for rid, fn in REGISTRY.items():
        try:
            findings.extend(fn(ir, cfg))
        except Exception as e:
            from src.jinly.review.rules import Finding
            findings.append(Finding(rid, "MAJOR", "internal", rid,
                                    f"rule fault: {e}", "no fault", "fix rule"))
    conf = ir.get("provenance",{}).get("confidence",{}).get("geometry",1.0)
    out = decide(findings, conf, roundtrip_ok=True)
    out["findings"] = [f.to_dict() for f in findings]
    print(json.dumps(out, indent=2))

def status(a):
    root = pathlib.Path(a.root)
    for d in sorted(root.iterdir()):
        if d.is_dir(): print(f"{d.name}/  {len(list(d.iterdir()))} entries")

if __name__ == "__main__": main()
