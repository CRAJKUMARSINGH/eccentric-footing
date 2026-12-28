"""Single-writer lock for the shared STRUDWIN session + atomic file writes.

Multiple agents drive the same ``strudwin.exe`` GUI and the same ``jinly*.bld``
files, so two drivers can race a single import/export.  :class:`SessionLock`
serialises GUI-driving work: the holder writes a small JSON file recording its
PID, owner label and timestamp, and other drivers refuse to start until it is
released (or is stale, i.e. its PID is gone or it is older than ``stale_after``).

``atomic_write_bytes`` writes to a temp file in the same directory then
``os.replace``s it into place, so a crashed import can never leave a 0-byte
``.bld`` behind (the repo hit a 0-byte ``jinly0.bld`` before).

CLI
    python struds_session.py status
    python struds_session.py release --force
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
import uuid
from pathlib import Path

DEFAULT_LOCK = Path(__file__).resolve().parent / "struds_session.lock"
DEFAULT_STALE_S = 1800.0        # 30 min without a refresh = stale


def _pid_alive(pid: int) -> bool:
    if not pid:
        return False
    try:
        import psutil

        return psutil.pid_exists(pid)
    except Exception:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


class SessionLock:
    """A cross-process advisory lock guarding the STRUDWIN GUI session."""

    def __init__(self, path=DEFAULT_LOCK, owner="agent", stale_after=DEFAULT_STALE_S):
        self.path = Path(path)
        self.owner = owner
        self.stale_after = stale_after

    # -- inspection --------------------------------------------------------
    def read(self) -> dict | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return None

    def is_stale(self, info: dict | None = None) -> bool:
        info = info if info is not None else self.read()
        if not info:
            return True
        if time.time() - float(info.get("ts", 0)) > self.stale_after:
            return True
        pid = int(info.get("pid", 0))
        if not _pid_alive(pid):
            return True
        # PID may have been reused by an unrelated process since the lock was
        # taken — the same refinement struds_preflight.check_instance uses.
        try:
            import psutil

            exe = psutil.Process(pid).exe()
            held = (info.get("exe") or "").lower()
            if held and exe and Path(exe).name.lower() != Path(held).name.lower():
                return True
        except Exception:
            pass
        return False

    # -- acquire / release -------------------------------------------------
    def acquire(self, block: bool = False, poll_s: float = 2.0, timeout_s: float = 0.0) -> dict:
        """Take the lock.  Returns ``{"acquired": bool, "holder": dict|None}``.

        With ``block`` the call polls until the lock is free or ``timeout_s``
        elapses.  A stale lock (dead PID or too old) is reclaimed.
        """
        deadline = time.monotonic() + timeout_s
        while True:
            info = self.read()
            if info is None or self.is_stale(info):
                self._write()
                return {"acquired": True, "holder": self.read()}
            if not block or (timeout_s and time.monotonic() > deadline):
                return {"acquired": False, "holder": info}
            time.sleep(poll_s)

    def release(self, force: bool = False) -> bool:
        """Drop the lock.  With ``force`` remove it regardless of owner."""
        info = self.read()
        if info is not None and not force and int(info.get("pid", -1)) != os.getpid():
            return False
        try:
            self.path.unlink()
            return True
        except FileNotFoundError:
            return True
        except Exception:
            return False

    def _write(self) -> None:
        exe = sys.executable
        try:
            import psutil

            exe = psutil.Process(os.getpid()).exe() or exe
        except Exception:
            pass
        payload = {
            "pid": os.getpid(),
            "owner": self.owner,
            "host": socket.gethostname(),
            "exe": exe,
            "ts": time.time(),
        }
        atomic_write_bytes(self.path, json.dumps(payload).encode("utf-8"))

    # -- context manager ---------------------------------------------------
    def __enter__(self):
        res = self.acquire(block=True)
        self._res = res
        return res

    def __exit__(self, *exc):
        self.release()
        return False


def atomic_write_bytes(path, data: bytes) -> None:
    """Write ``data`` to ``path`` atomically (temp file + ``os.replace``)."""
    path = Path(path)
    tmp = path.with_name(f".{path.name}.tmp{os.getpid()}")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def atomic_copy(src, dst) -> int:
    """Atomically copy ``src`` to ``dst``; returns the byte count."""
    data = Path(src).read_bytes()
    atomic_write_bytes(dst, data)
    return len(data)


def atomic_saveas(doc, path, attempts: int = 4, backoff: float = 0.25) -> None:
    """Save an ``ezdxf`` ``doc`` atomically: unique temp file, then ``os.replace``.

    ``os.replace`` can raise ``PermissionError`` on Windows while another handle
    (a reader, a search indexer, an AV scanner, or a concurrent verification
    pass that re-opens the DXF) still holds the destination open.  A bounded
    exponential retry covers the sub-second cases without masking a real,
    persistent failure: after ``attempts`` the last ``PermissionError`` is
    re-raised, so a genuinely locked or unwritable path still fails loudly.
    """
    path = Path(path)
    tmp = path.with_name(
        f".{path.stem}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp{path.suffix}")
    try:
        doc.saveas(str(tmp))
        for i in range(attempts):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if i == attempts - 1:
                    raise
                time.sleep(backoff * (2 ** i))
    finally:
        Path(tmp).unlink(missing_ok=True)


def _main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="STRUDWIN session lock")
    ap.add_argument("action", choices=("status", "release"))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--lock", default=str(DEFAULT_LOCK))
    args = ap.parse_args(argv)
    lock = SessionLock(args.lock)
    if args.action == "status":
        info = lock.read()
        if not info:
            print("free — no holder")
        else:
            stale = " (STALE)" if lock.is_stale(info) else ""
            print(f"held by pid={info.get('pid')} owner={info.get('owner')!r}{stale}")
        return 0
    print("released" if lock.release(force=args.force) else "not owner (use --force)")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
