from pathlib import Path

import pytest

from tools import help as helper

MAKEFILE = Path(__file__).resolve().parent.parent / "Makefile"


@pytest.fixture(scope="module")
def text():
    return MAKEFILE.read_text(encoding="utf-8")


def targets(text):
    return [n for n, _ in helper.parse(text)]


def test_help_is_the_default(text):
    assert ".DEFAULT_GOAL := help" in text


def test_help_exists(text):
    assert "help" in targets(text)


def test_every_description_is_non_empty(text):
    assert not helper.missing(helper.parse(text))


def test_every_target_is_phony(text):
    phony = None
    for line in text.splitlines():
        if line.startswith(".PHONY:"):
            phony = line.split(":", 1)[1].split()
            break
    declared = set(phony or [])
    assert set(targets(text)) <= declared
