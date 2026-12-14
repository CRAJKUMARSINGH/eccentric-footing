import shutil, sys
from pathlib import Path
root = Path(__file__).parent
sys.path.insert(0, str(root / "src"))
from struds import parser, pipeline
nodes = parser.parse((root.parent / "fixtures" / "rajat_villa.txt").read_text(encoding="utf-8"))
out = root / "_probe_out"
shutil.rmtree(out, ignore_errors=True)
res = pipeline.run(nodes, "RV", "RP", "probe", "A. Singh", out, codes=("A",), pdfa="none")
lines = [f"status={res['optimisation']['status']}",
         f"sheets={res['sheets']}",
         f"binderA={res['binders']['A']['binder']}",
         f"pagesA={res['binders']['A']['pages']}"]
rep = res["optimisation"].get("report")
if rep and Path(rep).is_file():
    lines += ["--- report ---"] + Path(rep).read_text(encoding="utf-8").splitlines()
(root / "_optstatus.txt").write_text("\n".join(lines), encoding="utf-8")
print("ok")
