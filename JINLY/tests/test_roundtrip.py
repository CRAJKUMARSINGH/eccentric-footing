"""Round-trip gate (VEN.txt C.4 / Part J step 3): IR -> .STD -> IR must be
equal on every mapped field. This is the P1-defect test."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src.jinly.io.reader import read_std
from src.jinly.io.writer_std import write_std

STD = pathlib.Path("01_source_frozen/JINLY0.STD")


def canon(ir):
    g = ir["geometry"]
    return {
        "nodes": {n["id"]: (n["x"], n["y"], n["z"]) for n in g["nodes"]},
        "members": {m["id"]: (m["i"], m["j"]) for m in g["members"]},
        "sections": {k: (v["YD"], v["ZD"]) for k, v in ir["sections"].items()},
        "supports": sorted((s["joint"], s["type"]) for s in g["supports"]),
        "groups": sorted((x["name"] if isinstance(x, dict) else x)
                         for x in g["groups"]),
        "cases": {c["title"] or c["type"]:
                  sorted((a["kind"], a.get("member") or a.get("group") or "",
                          a.get("value")) for a in c["assignments"])
                  for c in ir["loads"]["cases"]},
        "combos": {c["id"]: c["factors"] for c in ir["loads"]["combinations"]},
        "design": {"beams": ir["design"]["beams"],
                   "columns": ir["design"]["columns"]},
        "fck": ir["codes"]["concrete"]["fck"],
        "fy": ir["codes"]["steel"]["fy"],
    }


def test_roundtrip(tmp_path):
    ir1 = read_std(STD)
    out = tmp_path / "rt.STD"
    write_std(ir1, out)
    ir2 = read_std(out)
    c1, c2 = canon(ir1), canon(ir2)
    for key in c1:
        assert c1[key] == c2[key], f"round-trip mismatch on {key}:\n{c1[key]}\n!=\n{c2[key]}"
