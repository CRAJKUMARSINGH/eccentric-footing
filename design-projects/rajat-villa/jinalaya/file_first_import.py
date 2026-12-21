#!/usr/bin/env python3
"""Import a JINALAYA deck into STRUDS by file evidence, not dialogs.

STRUDS 2009 has no headless importer, so exactly one GUI interaction remains:
handing the deck to File>Import. Everything around it is file-based:

  gate      deck_gate.py must pass -- no dialog is opened otherwise
  snapshot  every existing .bld is copied aside first (jinly0.bld was once
            truncated to 0 bytes by a dead import attempt)
  import    one call, one deck, nothing else posted
  verify    magic 85 EB D1 3F, size >= 5000 B, .CTL/.STB present
  promote   <stem>s.bld -> <stem>.bld, atomic, never a downgrade
  phases    analysis onward with the snapshot gate, so Attach Section never
            opens and the afxwin2.inl assertion cannot fire

Dialog text is a progress hint, never an assertion target.

Exit: 0 done or already done, 1 gate fail, 2 usage, 3 import failed,
      4 verification failed, 5 desktop unavailable.

NOTE: this script must run at the same integrity level as strudwin.exe or
every PostMessage will fail with error(5). Run from an Administrator or
user session matching strudwin.exe -- not an elevated UAC prompt unless
strudwin.exe is also elevated.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import deck_gate  # noqa: E402

MAGIC = bytes.fromhex("85EBD13F")
SIZE_FLOOR = 5000  # keep in sync with run_struds_pipeline.py phase0_recover
LEDGER = HERE / "import_ledger.json"
SNAPSHOTS = HERE / ".snapshots"
IMPORT_TIMEOUT = 180.0

EXIT_OK, EXIT_GATE, EXIT_USAGE, EXIT_IMPORT, EXIT_VERIFY, EXIT_DESKTOP = 0, 1, 2, 3, 4, 5


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def artifact_for(deck: Path) -> Path:
    """``jinly2s.std`` -> ``jinly2s.bld`` (STRUDS names the pair after the deck)."""
    return deck.with_suffix(".bld")


def ledger_load() -> dict:
    if LEDGER.exists():
        try:
            return json.loads(LEDGER.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"attempts": []}


def ledger_add(entry: dict) -> None:
    data = ledger_load()
    data["attempts"].append(entry)
    data["attempts"] = data["attempts"][-200:]
    LEDGER.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def verify_artifact(bld: Path) -> list[str]:
    """Reasons the artifact is not usable. Empty means good."""
    problems = []
    if not bld.exists():
        return [f"{bld.name} not created"]
    if bld.stat().st_size < SIZE_FLOOR:
        problems.append(f"{bld.name} is {bld.stat().st_size} B (< {SIZE_FLOOR}) -- truncated")
        return problems
    if bld.read_bytes()[:4] != MAGIC:
        problems.append(f"{bld.name} has no STRUDWIN magic")
    for ext in (".CTL", ".STB"):
        if not bld.with_suffix(ext).exists():
            problems.append(f"companion {bld.stem}{ext} missing")
    return problems


def snapshot(paths) -> dict[Path, Path]:
    """Copy each artifact aside. Returns original -> snapshot."""
    SNAPSHOTS.mkdir(exist_ok=True)
    made = {}
    stamp = time.strftime("%Y%m%dT%H%M%S")
    for path in paths:
        if path.exists() and path.stat().st_size:
            dest = SNAPSHOTS / f"{path.name}.{stamp}.bak"
            shutil.copy2(path, dest)
            made[path] = dest
    return made


def restore(snaps: dict[Path, Path]) -> None:
    for path, bak in snaps.items():
        if not path.exists() or path.stat().st_size < SIZE_FLOOR:
            shutil.copy2(bak, path)
            print(f"  restored {path.name} from snapshot")


# --------------------------------------------------------------------------- #
# the one desktop seam
# --------------------------------------------------------------------------- #
class DesktopUnavailable(RuntimeError):
    pass


class ImportFailed(RuntimeError):
    pass


def gui_import(deck: Path, timeout: float = IMPORT_TIMEOUT) -> None:
    """Hand ``deck`` to STRUDS' importer. The only desktop-dependent step.

    Delegates to ``import_deck.import_deck`` which runs ``import_jinly.py``
    as a subprocess with ``--redo`` and verifies the .bld artifact (size +
    magic). Raises ``ImportFailed``/``DesktopUnavailable`` on refusal.
    """
    try:
        import import_deck
    except ImportError as exc:
        raise DesktopUnavailable(f"import_deck unavailable: {exc}") from exc
    try:
        import_deck.import_deck(deck, timeout=max(timeout, import_deck.DEFAULT_TIMEOUT))
    except import_deck.ImportFailed as exc:
        raise ImportFailed(str(exc)) from exc
    except FileNotFoundError as exc:
        raise ImportFailed(str(exc)) from exc


# --------------------------------------------------------------------------- #
# flow
# --------------------------------------------------------------------------- #
@dataclass
class Outcome:
    deck: str
    status: str
    problems: list[str] = field(default_factory=list)
    promoted: str | None = None


def _promotion_target(deck: Path) -> Path:
    """``jinly2s.std`` -> ``jinly2.bld``.

    Only strips trailing ``s`` when the stem ends with it and the result is
    different. A deck named ``cases.std`` would otherwise become ``case.bld``,
    which is wrong. Guard: only strip when stem > 1 char.
    """
    stem = deck.stem
    if stem.endswith("s") and len(stem) > 1:
        target_stem = stem[:-1]
    else:
        target_stem = stem
    return deck.with_name(target_stem + ".bld")


def run(deck: Path, *, force: bool = False, verify_only: bool = False,
        promote: bool = True) -> Outcome:
    deck = deck.resolve()
    if not deck.exists():
        return Outcome(deck.name, "usage", [f"{deck} not found"])

    # 1. gate
    findings = deck_gate.gate(deck)
    errors = [f.msg for f in findings if f.severity == "ERROR"]
    if errors:
        return Outcome(deck.name, "gate", errors)

    artifact = artifact_for(deck)
    digest = sha256(deck)

    # 2. already done?
    prior = [a for a in ledger_load()["attempts"]
             if a.get("deck") == deck.name and a.get("sha256") == digest
             and a.get("status") == "verified"]
    if prior and not force:
        problems = verify_artifact(artifact)
        if not problems:
            return Outcome(deck.name, "already-done", promoted=str(artifact.name))
        print(f"  ledger says imported but artifact fails verify: {problems}")

    if verify_only:
        problems = verify_artifact(artifact)
        return Outcome(deck.name, "verify" if problems else "verified", problems)

    # 3. snapshot every artifact, then import
    peers = list(deck.parent.glob("*.bld"))
    snaps = snapshot(peers)
    started = time.time()
    try:
        gui_import(deck)
    except DesktopUnavailable as exc:
        ledger_add({"deck": deck.name, "sha256": digest, "status": "desktop-unavailable",
                    "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "detail": str(exc)})
        return Outcome(deck.name, "desktop-unavailable", [str(exc)])
    except Exception as exc:  # noqa: BLE001 - driver failure is data, not a crash
        restore(snaps)
        ledger_add({"deck": deck.name, "sha256": digest, "status": "import-failed",
                    "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "detail": f"{type(exc).__name__}: {exc}"})
        return Outcome(deck.name, "import-failed", [f"{type(exc).__name__}: {exc}"])

    # 4. verify by evidence, never by what a dialog said
    problems = verify_artifact(artifact)
    elapsed = round(time.time() - started, 1)
    if problems:
        restore(snaps)
        ledger_add({"deck": deck.name, "sha256": digest, "status": "verify-failed",
                    "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "seconds": elapsed,
                    "problems": problems})
        return Outcome(deck.name, "verify-failed", problems)

    entry = {"deck": deck.name, "sha256": digest, "status": "verified",
             "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "seconds": elapsed,
             "bytes": artifact.stat().st_size, "magic": artifact.read_bytes()[:4].hex()}
    promoted = None

    # 5. promote, atomically, never downgrade a verified artifact
    if promote:
        target = _promotion_target(deck)
        if target != artifact:
            keep_existing = (target.exists() and not force
                             and target.stat().st_size > artifact.stat().st_size
                             and not verify_artifact(target))
            if keep_existing:
                promoted = f"{target.name} kept ({target.stat().st_size} B > {artifact.stat().st_size} B)"
            else:
                tmp = target.with_suffix(".bld.tmp")
                shutil.copy2(artifact, tmp)
                tmp.replace(target)
                promoted = target.name
                entry["promoted"] = promoted

    ledger_add(entry)
    return Outcome(deck.name, "verified", promoted=promoted)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decks", nargs="+", help="STRUDS-dialect decks (<stem>s.std)")
    ap.add_argument("--force", action="store_true", help="re-import even if done")
    ap.add_argument("--verify-only", action="store_true", help="no desktop")
    ap.add_argument("--no-promote", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    results, code = [], EXIT_OK
    for name in args.decks:
        print(f"── {name}", file=sys.stderr, flush=True)
        out = run(Path(name), force=args.force, verify_only=args.verify_only,
                  promote=not args.no_promote)
        results.append(asdict(out))
        if out.status in {"usage", "gate"}:
            code = max(code, EXIT_GATE if out.status == "gate" else EXIT_USAGE)
        elif out.status == "import-failed":
            code = max(code, EXIT_IMPORT)
        elif out.status == "verify-failed":
            code = max(code, EXIT_VERIFY)
        elif out.status == "desktop-unavailable":
            code = max(code, EXIT_DESKTOP)

    if args.json:
        print(json.dumps(results, indent=2))
    for r in results:
        print(f"{r['deck']}: {r['status']}"
              + (f" -> {r['promoted']}" if r["promoted"] else ""))
        for problem in r["problems"]:
            print(f"  {problem}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
