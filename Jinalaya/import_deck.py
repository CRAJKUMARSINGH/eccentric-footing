"""File-first .std -> .bld importer (VEN 1912 seam).

``file_first_import.gui_import`` delegates here. The wrapper:

  1. refuses to run while another STRUDS desktop session holds the lock
     (``struds_session.SessionLock`` / ``struds_session.lock``) — two agents
     driving strudwin.exe concurrently is how .bld files end up half-written;
  2. runs ``import_jinly.py <deck> --redo`` as a SUBPROCESS — never an
     in-process import, because ``import_jinly`` resolves its target from
     ``sys.argv`` at module import time and exits early when a .bld exists;
  3. verifies the result on disk: ``<stem>.bld`` must exist, be at least
     ``SIZE_FLOOR`` bytes and carry the STRUDS building magic
     ``85 EB D1 3F``. Anything less raises ``ImportFailed`` so the caller
     can fall back to evidence-based verification instead of trusting a
     silent no-op.

Exit contract mirrors ``file_first_import``: raise on failure, return the
``.bld`` path on success.
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
IMPORT_JINLY = HERE / "import_jinly.py"

MAGIC = bytes.fromhex("85EBD13F")
SIZE_FLOOR = 5000          # keep in sync with run_struds_pipeline.MIN_MODEL_SIZE
DEFAULT_TIMEOUT = 460.0    # import_jinly's own main loop is 420 s + settle
POLL_S = 2.0


class ImportFailed(RuntimeError):
    pass


def _session_held() -> bool:
    """True when a live (non-stale) STRUDS session lock is present."""
    try:
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        import struds_session
        lock = struds_session.SessionLock(struds_session.DEFAULT_LOCK)
        info = lock.read()
        return bool(info) and not lock.is_stale(info)
    except Exception:
        return False


def _wait_for_lock_free(timeout: float) -> None:
    deadline = time.time() + timeout
    while _session_held():
        if time.time() > deadline:
            raise ImportFailed("STRUDS session lock still held after "
                               f"{timeout:.0f} s — another agent owns strudwin.exe")
        time.sleep(POLL_S)


def import_deck(deck, timeout: float = DEFAULT_TIMEOUT, redo: bool = True):
    """Import ``deck`` (.std) into STRUDS, verify the .bld on disk.

    Returns the ``.bld`` Path. Raises ``ImportFailed`` on refusal, timeout,
    non-zero exit or an artifact that fails the size/magic checks.
    """
    deck = Path(deck).resolve()
    if not deck.exists():
        raise FileNotFoundError(deck)
    _wait_for_lock_free(min(timeout, 60.0))

    cmd = [sys.executable, str(IMPORT_JINLY), str(deck)]
    if redo:
        cmd.append("--redo")
    try:
        proc = subprocess.run(cmd, cwd=str(ROOT), timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ImportFailed(f"import_jinly timed out after {timeout:.0f} s "
                           f"for {deck.name}") from None
    if proc.returncode != 0:
        raise ImportFailed(f"import_jinly exited {proc.returncode} for {deck.name}")

    bld = deck.with_suffix(".bld")
    if not bld.exists() or bld.stat().st_size < SIZE_FLOOR:
        raise ImportFailed(f"no usable .bld for {deck.name} "
                           f"({'missing' if not bld.exists() else str(bld.stat().st_size) + ' B'})")
    head = bld.read_bytes()[:4]
    if head != MAGIC:
        raise ImportFailed(f"{bld.name} magic {head.hex(' ').upper()} != "
                           f"{MAGIC.hex(' ').upper()} — not a STRUDS building")
    return bld


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("deck", type=Path)
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    ap.add_argument("--no-redo", action="store_true",
                    help="keep an existing .bld (import_jinly skips)")
    a = ap.parse_args(argv)
    try:
        bld = import_deck(a.deck, timeout=a.timeout, redo=not a.no_redo)
    except Exception as exc:
        print(f"IMPORT-FAILED: {exc}", file=sys.stderr)
        return 1
    print(f"OK: {bld} ({bld.stat().st_size} B)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
