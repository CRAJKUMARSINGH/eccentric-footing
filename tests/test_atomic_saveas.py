"""Patch 008 B2: DXF writes are atomic, so a held destination cannot turn a
concurrent read / index / verification pass into a lost deliverable.

The flake this guards: ``doc.saveas(final_path)`` raises ``PermissionError``
(WinError 32) while another handle owns the destination.  The fix writes a
unique temp file and ``os.replace``s it into place with bounded retry.
"""
from __future__ import annotations

import os
import time
from threading import Thread

import ezdxf
import pytest

from struds_session import atomic_saveas


def _doc():
    return ezdxf.new("R2010")


def _no_tmp_left(dirpath):
    return not any(n.name.endswith(".tmp.dxf") for n in dirpath.iterdir())


def test_atomic_saveas_replaces_through_a_temp(tmp_path):
    p = tmp_path / "out.dxf"
    atomic_saveas(_doc(), p)
    assert p.is_file()
    assert _no_tmp_left(tmp_path), "temp file not cleaned up"


def test_atomic_saveas_survives_destination_lock(tmp_path):
    p = tmp_path / "out.dxf"
    atomic_saveas(_doc(), p)                    # create the destination
    handle = open(p, "rb")                      # reader blocks os.replace on Windows

    def _release():
        time.sleep(0.2)
        try:
            handle.close()
        except Exception:
            pass

    t = Thread(target=_release)
    t.start()
    try:
        # Must succeed within the retry budget once the lock releases.
        atomic_saveas(_doc(), p, attempts=8, backoff=0.1)
    finally:
        t.join()
        handle.close()
    assert p.is_file()


def test_atomic_saveas_raises_after_attempts_exhausted(tmp_path, monkeypatch):
    p = tmp_path / "out.dxf"
    calls = {"n": 0}

    def _always_locked(src, dst):
        calls["n"] += 1
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "replace", _always_locked)
    with pytest.raises(PermissionError):
        atomic_saveas(_doc(), p, attempts=3, backoff=0.0)
    assert calls["n"] == 3, "retry budget not exhausted"
    assert not p.exists(), "a failed write must not leave a destination"
    assert _no_tmp_left(tmp_path), "temp file not cleaned up on failure"
