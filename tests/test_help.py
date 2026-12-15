
from tools import help as helper

SAMPLE = """
.DEFAULT_GOAL := help

help:  ## List targets
	@python tools/help.py

verify:  ## Format, lint, docs, prose, tests
	python tools/verify.py

bootstrap:
	python tools/bootstrap.py

x := 1
"""


def test_parses_names():
    assert [n for n, _ in helper.parse(SAMPLE)] == ["help", "verify", "bootstrap"]


def test_parses_descriptions():
    assert dict(helper.parse(SAMPLE))["verify"] == "Format, lint, docs, prose, tests"


def test_assignment_is_not_a_target():
    assert "x" not in dict(helper.parse(SAMPLE))


def test_missing_finds_undescribed():
    assert helper.missing(helper.parse(SAMPLE)) == ["bootstrap"]


def test_report_aligns(capsys):
    helper.report(helper.parse(SAMPLE))
    lines = capsys.readouterr().out.splitlines()
    columns = {line.index(line.split()[1]) for line in lines
               if len(line.split()) > 1}
    assert len(columns) == 1


def test_report_pads_short_names(capsys):
    helper.report([("a", "one"), ("bbbb", "two")])
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith("  a     one")


def test_main_fails_on_a_gap(tmp_path, monkeypatch, capsys):
    mf = tmp_path / "Makefile"
    mf.write_text("bootstrap:\n\tpython tools/bootstrap.py\n")
    monkeypatch.setattr(helper, "MAKEFILE", mf)
    assert helper.main([]) == 1
    assert "no description: bootstrap" in capsys.readouterr().err


def test_main_passes_on_a_clean_makefile(tmp_path, monkeypatch):
    mf = tmp_path / "Makefile"
    mf.write_text("verify:  ## everything\n\tpython tools/verify.py\n")
    monkeypatch.setattr(helper, "MAKEFILE", mf)
    assert helper.main([]) == 0


def test_the_real_makefile_is_clean():
    assert helper.main([]) == 0
