"""The Windows no-`make` runner reads the Makefile and runs its recipes."""

from tools import run_task

SAMPLE = (
    "help:  ## list\n"
    "\t@python tools/help.py\n"
    "\n"
    "wall-confirm:  ## confirm\n"
    "\tpython wall_marks.py review $(foreach m,$(ACCEPT),--accept $(m))\n"
    "\n"
    "release:  ## tag\n"
    "\tpython tools/release.py $(VERSION)\n"
)


def test_parse_keeps_recipe_lines():
    recipes = run_task.parse(SAMPLE)
    assert recipes["help"] == ["@python tools/help.py"]
    assert recipes["wall-confirm"] == [
        "python wall_marks.py review $(foreach m,$(ACCEPT),--accept $(m))"]


def test_parse_drops_targets_without_a_recipe():
    assert "x" not in run_task.parse("x:\ny:\n\tpython -c pass\n")


def test_expand_foreach():
    line = "python a.py $(foreach m,$(ACCEPT),--accept $(m))"
    assert run_task.expand(line, {"ACCEPT": "W-01 W-03"}) == (
        "python a.py --accept W-01 --accept W-03")


def test_expand_plain_variable():
    assert run_task.expand("python r.py $(VERSION)", {"VERSION": "0.9"}) == "python r.py 0.9"


def test_missing_variable_expands_to_nothing():
    assert run_task.expand("python a.py $(NOPE)", {}) == "python a.py "


def test_mkdir_runs_under_the_repo_root(tmp_path, monkeypatch):
    monkeypatch.setattr(run_task, "ROOT", tmp_path)
    assert run_task._execute("mkdir -p a/b") == 0
    assert (tmp_path / "a" / "b").is_dir()


def test_test_s_missing_file_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(run_task, "ROOT", tmp_path)
    assert run_task._execute("test -s nope.md") == 1


def test_the_real_makefile_parses_with_the_core_targets():
    recipes = run_task.parse(run_task.MAKEFILE.read_text(encoding="utf-8"))
    assert {"help", "preflight", "struds", "verify"} <= set(recipes)
