"""Tests for the single-writer session lock + atomic writes."""
import json
import os
import time

import struds_session as ss


def test_acquire_on_free_lock(tmp_path):
    lock = ss.SessionLock(tmp_path / "s.lock", owner="t1")
    res = lock.acquire()
    assert res["acquired"] is True
    assert res["holder"]["owner"] == "t1"
    assert lock.path.exists()


def test_second_acquire_is_blocked(tmp_path):
    lock = ss.SessionLock(tmp_path / "s.lock", owner="t1")
    lock.acquire()
    other = ss.SessionLock(tmp_path / "s.lock", owner="t2")
    res = other.acquire(block=False)
    assert res["acquired"] is False
    assert res["holder"]["owner"] == "t1"


def test_stale_lock_is_reclaimed(tmp_path):
    path = tmp_path / "s.lock"
    path.write_text(json.dumps({"pid": 0, "owner": "dead", "ts": 0.0}))
    lock = ss.SessionLock(path, owner="live")
    assert lock.is_stale() is True
    res = lock.acquire()
    assert res["acquired"] is True
    assert res["holder"]["owner"] == "live"


def test_release_only_by_owner(tmp_path):
    path = tmp_path / "s.lock"
    # A lock held by a *foreign* (different) pid.
    path.write_text(json.dumps({"pid": os.getpid() + 1, "owner": "other", "ts": time.time()}))
    lock = ss.SessionLock(path, owner="me")
    assert lock.release() is False            # not our pid -> refuse
    assert path.exists()


def test_force_release(tmp_path):
    path = tmp_path / "s.lock"
    path.write_text(json.dumps({"pid": os.getpid() + 1, "owner": "other", "ts": time.time()}))
    lock = ss.SessionLock(path, owner="me")
    assert lock.release(force=True) is True
    assert not path.exists()


def test_atomic_write_bytes_leaves_no_tmp(tmp_path):
    dst = tmp_path / "out.bin"
    ss.atomic_write_bytes(dst, b"\x85\xeb\xd1\x3f" + b"rest")
    assert dst.read_bytes().startswith(b"\x85\xeb\xd1\x3f")
    leftovers = [p.name for p in tmp_path.iterdir() if p.name != "out.bin"]
    assert leftovers == []


def test_atomic_copy_roundtrip(tmp_path):
    src = tmp_path / "a.bld"
    src.write_bytes(b"x" * 1234)
    n = ss.atomic_copy(src, tmp_path / "b.bld")
    assert n == 1234
    assert (tmp_path / "b.bld").read_bytes() == b"x" * 1234


def test_context_manager(tmp_path):
    lock = ss.SessionLock(tmp_path / "s.lock", owner="ctx")
    with lock as res:
        assert res["acquired"] is True
        assert lock.path.exists()
    assert not lock.path.exists()
