"""Runtime configuration: the construction hold is data, not a source edit."""
import json

import pytest

import rajat_project


def test_hold_comes_from_the_basis_file(tmp_path, monkeypatch):
    basis = tmp_path / "project_basis.json"
    basis.write_text(json.dumps({"issue_hold": "awaiting survey"}),
                     encoding="utf-8")
    monkeypatch.setattr(rajat_project, "BASIS", basis)
    monkeypatch.delenv("STRUDS_ISSUE_HOLD", raising=False)
    monkeypatch.setattr(rajat_project, "ISSUE_HOLD", False)
    assert rajat_project.hold_reason() == "awaiting survey"
    assert rajat_project.is_held()


def test_env_overrides_the_file(tmp_path, monkeypatch):
    basis = tmp_path / "project_basis.json"
    basis.write_text(json.dumps({"issue_hold": "awaiting survey"}),
                     encoding="utf-8")
    monkeypatch.setattr(rajat_project, "BASIS", basis)
    monkeypatch.setenv("STRUDS_ISSUE_HOLD", "")
    assert rajat_project.hold_reason() is None


def test_missing_basis_is_released(tmp_path, monkeypatch):
    monkeypatch.setattr(rajat_project, "BASIS", tmp_path / "absent.json")
    monkeypatch.delenv("STRUDS_ISSUE_HOLD", raising=False)
    monkeypatch.setattr(rajat_project, "ISSUE_HOLD", False)
    assert rajat_project.hold_reason() is None


def test_env_text_holds_without_a_file(tmp_path, monkeypatch):
    monkeypatch.setattr(rajat_project, "BASIS", tmp_path / "absent.json")
    monkeypatch.setenv("STRUDS_ISSUE_HOLD", "awaiting surveyed offsets")
    assert rajat_project.hold_reason() == "awaiting surveyed offsets"
