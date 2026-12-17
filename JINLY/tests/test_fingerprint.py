import pathlib
from src.jinly.analyse.fingerprint import fingerprint, classify, signature, tokenize

STD = pathlib.Path("01_source_frozen/JINLY0.STD")

def test_classify():
    assert classify("123") == "INT"
    assert classify("1.5") == "FLOAT"
    assert classify("JOINT") == "KEY"
    assert classify("abc") == "ALPHA"

def test_fingerprint_real_file():
    fp = fingerprint(str(STD))
    assert fp["lines"] > 100
    assert fp["templates"]
    assert any("JOINT" in t["keyword_hits"] or "MEMBER" in t["keyword_hits"]
               for t in fp["templates"])
