"""G3 migration: canonical twin of struds-design-automation/tests/unit/test_projects.py."""
from __future__ import annotations

import pytest

from struds.projects.model import Project, Revision, Status
from struds.projects.store import ProjectError, Projects


def test_bad_id_rejected(tmp_path):
    with pytest.raises(ProjectError):
        Projects(tmp_path / "p.db").add(Project("X1", "n", "c"))


def test_status_is_draft_without_check(tmp_path):
    s = Projects(tmp_path / "p.db")
    s.add(Project("P-1", "n", "c"))
    s.add_revision("P-1", "R1", 12)
    assert s.load("P-1").status(None, []) is Status.DRAFT


def test_status_failed_on_fail(tmp_path):
    s = Projects(tmp_path / "p.db")
    s.add(Project("P-1", "n", "c"))
    s.add_revision("P-1", "R1", 12)
    assert s.load("P-1").status("FAIL", []) is Status.FAILED


def test_archive_wins(tmp_path):
    s = Projects(tmp_path / "p.db")
    s.add(Project("P-1", "n", "c"))
    s.add_revision("P-1", "R1", 12)
    s.archive("P-1")
    assert s.load("P-1").status("PASS", []) is Status.ARCHIVED


def test_portfolio_counts(tmp_path):
    s = Projects(tmp_path / "p.db")
    for pid in ("P-1", "P-2"):
        s.add(Project(pid, "n", "c"))
        s.add_revision(pid, "R1", 5)
    port = s.portfolio()
    assert port.counts() == {"DRAFT": 2}
