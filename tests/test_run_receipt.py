from __future__ import annotations

import json

import pytest

from tools import run_receipt as rr


def test_a_complete_run_verifies(tmp_path):
    run = tmp_path / "r"
    (run / "LAUNCH").mkdir(parents=True)
    (run / "LAUNCH" / "log.txt").write_text("ok\n", encoding="utf-8")
    (run / "OPEN").mkdir()
    (run / "OPEN" / "log.txt").write_text("ok\n", encoding="utf-8")
    rr.write(run, declared=["LAUNCH", "OPEN"])
    assert rr.verify(run) == []


def test_a_missing_phase_fails_the_verdict(tmp_path):
    run = tmp_path / "r"
    (run / "LAUNCH").mkdir(parents=True)
    rr.write(run, declared=["LAUNCH", "ANALYSE"])
    assert json.loads((run / "manifest.json").read_text())["verdict"] == "fail"
    assert any("missing phases" in p for p in rr.verify(run))


def test_the_manifest_does_not_list_itself(tmp_path):
    run = tmp_path / "r"
    (run / "LAUNCH").mkdir(parents=True)
    rr.write(run, declared=["LAUNCH"])
    paths = [a["path"] for a in json.loads((run / "manifest.json").read_text())["artefacts"]]
    assert "manifest.json" not in paths


def test_an_unlisted_file_is_caught(tmp_path):
    run = tmp_path / "r"
    (run / "LAUNCH").mkdir(parents=True)
    rr.write(run, declared=["LAUNCH"])
    (run / "stray.txt").write_text("x", encoding="utf-8")
    assert any("unlisted" in p for p in rr.verify(run))


def test_a_changed_artefact_is_caught(tmp_path):
    run = tmp_path / "r"
    (run / "LAUNCH").mkdir(parents=True)
    f = run / "LAUNCH" / "log.txt"
    f.write_text("ok\n", encoding="utf-8")
    rr.write(run, declared=["LAUNCH"])
    f.write_text("changed\n", encoding="utf-8")
    assert any("changed" in p for p in rr.verify(run))


def test_a_plan_receipt_is_not_a_pass(tmp_path):
    run = tmp_path / "r"
    rr.plan(run, declared=["LAUNCH"])
    data = json.loads((run / "manifest.json").read_text())
    assert data["mode"] == "dry_run" and data["verdict"] == "planned"


def test_a_run_receipt_with_no_artefacts_is_caught(tmp_path):
    run = tmp_path / "r"
    run.mkdir()
    rr.write(run, declared=["LAUNCH"])
    assert any("no artefacts" in p for p in rr.verify(run))


@pytest.mark.parametrize("bad", ["LAUNCH,NOPE", "launch"])
def test_phase_parsing_rejects_bad_values(bad):
    if bad == "launch":
        assert rr._phases(bad) == ["LAUNCH"]
    else:
        with pytest.raises(Exception):
            rr._phases(bad)


def test_dry_run_writes_nothing(tmp_path):
    run = tmp_path / "r"
    before = sorted(p.relative_to(tmp_path).as_posix()
                    for p in tmp_path.rglob("*") if p.is_file())
    rr.plan(run, declared=["LAUNCH"])
    after = sorted(p.relative_to(tmp_path).as_posix()
                   for p in tmp_path.rglob("*") if p.is_file())
    assert after == before + ["r/manifest.json"]