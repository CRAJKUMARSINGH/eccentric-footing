"""Phase-0 solver availability probe.

Runs before any GUI interaction. Never opens a dialog. Every failure is a
typed, receipted abort with a stable exit code. See docs/PRODUCT.md#failure-codes.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

if IS_WINDOWS:
    import winreg

    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class Code(IntEnum):
    OK = 0
    NOT_INSTALLED = 10
    UNLICENSED = 11
    LAUNCH_FAIL = 12
    MODEL_BUILD_FAIL = 13
    DIALOG_HANG = 14
    MFC_ASSERT = 15
    ACCESS_DENIED = 16
    RESUME_MISMATCH = 17
    DESIGN_FAIL = 18
    INSTANCE_BUSY = 19
    INTERNAL = 20
    INTAKE_INVALID = 21
    SOLVER_UNPINNED = 22


EXE_NAMES = ("strudwin.exe", "design.exe", "STAAD.Pro.exe", "STAADPro.exe")

# ADAPT: order and contents to match your real install conventions.
KNOWN_ROOTS = (
    r"C:\STRUDWIN",
    r"C:\STRUDS2009",
    r"C:\Program Files\STRUDS 2009",
    r"C:\Program Files (x86)\STRUDS 2009",
    r"D:\STRUDS2009",
)
REGISTRY_KEYS = (
    (r"Software\STRUDS\2009", "InstallDir"),
    (r"Software\WOW6432Node\STRUDS\2009", "InstallDir"),
    (r"Software\Bentley\STAAD.Pro", "InstallDir"),
)

REMEDIATION = {
    Code.NOT_INSTALLED: "Install the solver or set STRUDS_EXE; "
                        "see docs/PRODUCT.md#solver-requirements",
    Code.UNLICENSED: "Check the licence/seat; solver launched but never "
                     "reached an idle window",
    Code.LAUNCH_FAIL: "Solver binary present but did not start cleanly; "
                      "run with --keep-open to inspect",
    Code.MODEL_BUILD_FAIL: "Model build produced no usable .bld; "
                           "check intake and solver output",
    Code.DIALOG_HANG: "A modal dialog did not resolve in time; "
                      "check evidence/*-evidence.json",
    Code.MFC_ASSERT: "MFC assertion dialog appeared; "
                     "see AUTOMATION_FAILURE_REGISTER.md",
    Code.RESUME_MISMATCH: "Run state failed resume validation R1-R6; "
                          "start a fresh run",
    Code.DESIGN_FAIL: "Design or check phase reported failure; "
                      "inspect check_report.json",
    Code.ACCESS_DENIED: "Run the live desktop automation from an elevated "
                        "Administrator shell and grant write access to the "
                        "project directory; avoid Program Files as a work root",
    Code.INSTANCE_BUSY: "Another run holds the machine lock, or an orphan "
                        "process is alive; see --force-unlock",
    Code.INTERNAL: "Preflight itself failed; attach the receipt and stderr",
    Code.INTAKE_INVALID: "Fix the intake payload; the receipt lists the problems",
    Code.SOLVER_UNPINNED: "Solver build differs from the pinned hash; "
                          "re-run tools/pin_solver.py after validating",
}


@dataclass
class Result:
    code: Code = Code.OK
    check: str = ""
    message: str = ""
    searched: list[str] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.code is Code.OK

    def as_receipt(self, run_id: str, phase: str = "preflight") -> dict:
        return {
            "run_id": run_id,
            "phase": phase,
            "code": int(self.code),
            "code_name": self.code.name,
            "check": self.check,
            "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "message": self.message,
            "searched": self.searched,
            "evidence": self.evidence,
            "warnings": self.warnings,
            "remediation": REMEDIATION.get(self.code, ""),
        }


# ---------------------------------------------------------------- primitives

def write_receipt(path: Path, payload: dict) -> None:
    """Atomic receipt write: tmp in same dir, fsync, replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".receipt.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _process_start_time(pid: int) -> int | None:
    if not IS_WINDOWS:
        return None

    class FILETIME(ctypes.Structure):
        _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]

    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        created, exited, kernel, user = (FILETIME() for _ in range(4))
        if not _kernel32.GetProcessTimes(
            handle, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel), ctypes.byref(user),
        ):
            return None
        # A terminated process object persists while handles remain open
        # (e.g. our own Popen child). STILL_ACTIVE == 259 means truly running.
        exit_code = ctypes.c_uint32(0)
        if not _kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return None
        if exit_code.value != 259:  # STILL_ACTIVE
            return None
        return (created.hi << 32) | created.lo
    finally:
        _kernel32.CloseHandle(handle)


def _process_image(pid: int) -> str | None:
    if not IS_WINDOWS:
        return None
    handle = _kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = ctypes.c_uint32(len(buf))
        if not _kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return None
        return buf.value
    finally:
        _kernel32.CloseHandle(handle)


def _visible_window_for(pid: int) -> int | None:
    """First visible, non-zero-area top-level window owned by pid."""
    if not IS_WINDOWS:
        return None
    found: list[int] = []

    def _cb(hwnd, _lparam):
        owner = ctypes.c_uint32()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value != pid or not _user32.IsWindowVisible(hwnd):
            return True

        class RECT(ctypes.Structure):
            _fields_ = [("l", ctypes.c_long), ("t", ctypes.c_long),
                        ("r", ctypes.c_long), ("b", ctypes.c_long)]

        rect = RECT()
        if _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            if rect.r - rect.l > 0 and rect.b - rect.t > 0:
                found.append(hwnd)
                return False
        return True

    _user32.EnumWindows(_WNDENUMPROC(_cb), 0)
    return found[0] if found else None


def _kill_tree(pid: int, grace: float = 5.0) -> str | None:
    """taskkill /T /F, then wait for the pid to disappear.

    Returns taskkill stderr on failure, else None. STRUDS/MFC processes can
    take several seconds to fully detach after /F — the caller should wait
    longer before declaring an orphan.
    """
    if not IS_WINDOWS:
        return None
    proc = subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"],
                          capture_output=True, text=True, timeout=grace + 15)
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline and _process_start_time(pid) is not None:
        time.sleep(0.1)
    if _process_start_time(pid) is not None:
        return (proc.stderr or proc.stdout or "taskkill failed").strip()
    return None


# ------------------------------------------------------------------- checks

def _exe_basename(value: str | os.PathLike) -> str:
    """Compare Windows executable names consistently on every host OS."""
    return str(value).replace("\\", "/").rsplit("/", 1)[-1].casefold()


def resolve_exe(override: str | None = None,
                names: tuple[str, ...] = EXE_NAMES) -> tuple[Path | None, list[str]]:
    """PF-01. Resolve only requested executable names; never raises.

    Search order is explicit override, STRUDS_EXE (only when its basename is
    requested), PATH, known installation roots, then the Windows registry.
    """
    searched: list[str] = []
    allowed = {str(name).casefold() for name in names if str(name).strip()}
    candidates: list[str] = []

    def add(value: str | os.PathLike | None) -> None:
        if value and _exe_basename(value) in allowed:
            text = str(value)
            if text not in candidates:
                candidates.append(text)

    add(override)
    add(os.environ.get("STRUDS_EXE"))
    for name in names:
        found = shutil.which(name)
        add(found)
    for root in KNOWN_ROOTS:
        for name in names:
            add(Path(root) / name)
    if IS_WINDOWS:
        for key, value in REGISTRY_KEYS:
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, key) as k:
                        install, _ = winreg.QueryValueEx(k, value)
                except OSError:
                    continue
                for name in names:
                    add(Path(install) / name)
    for cand in candidates:
        searched.append(cand)
        try:
            path = Path(cand)
            if path.is_file():
                return path, searched
        except (OSError, TypeError, ValueError):
            continue
    return None, searched


def _load_pin(pin_file: Path | None, name: str) -> dict | None:
    configured = pin_file or os.environ.get("STRUDS_PIN_FILE")
    if configured:
        path = Path(configured)
    else:
        repo_root = Path(os.environ.get("ECC_REPO_ROOT") or Path(__file__).resolve().parent)
        path = repo_root.resolve() / "solver_pins.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")).get(name)
    except (OSError, json.JSONDecodeError):
        return None


def check_binary(exe: Path, pin_file: Path | None = None,
                 require_pin: bool = False) -> Result:
    """PF-02/03. Size, PE header, hash, pin."""
    try:
        size = exe.stat().st_size
    except OSError as exc:
        return Result(Code.NOT_INSTALLED, "PF-02", f"cannot stat {exe}: {exc}")
    if size == 0:
        return Result(Code.NOT_INSTALLED, "PF-02", f"{exe} is 0 bytes")
    try:
        with exe.open("rb") as fh:
            head = fh.read(0x40)
            if head[:2] != b"MZ":
                return Result(Code.NOT_INSTALLED, "PF-02", f"{exe} has no MZ header")
            offset = int.from_bytes(head[0x3C:0x40], "little")
            fh.seek(offset)
            if fh.read(4) != b"PE\0\0":
                return Result(Code.NOT_INSTALLED, "PF-02", f"{exe} has no PE signature")
    except OSError as exc:
        return Result(Code.NOT_INSTALLED, "PF-02", f"cannot read {exe}: {exc}")

    digest = hashlib.sha256()
    with exe.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)

    pin = _load_pin(pin_file, exe.name)
    if pin:
        if pin.get("sha256", "").lower() != digest.hexdigest():
            return Result(Code.SOLVER_UNPINNED, "PF-03",
                          f"{exe.name} sha256 {digest.hexdigest()[:12]} != pinned "
                          f"{pin.get('sha256', '')[:12]}",
                          evidence={"exe": str(exe), "size": size,
                                    "sha256": digest.hexdigest()})
        result = Result(Code.OK, "PF-03", "binary present and pinned")
        result.evidence = {"exe": str(exe), "size": size,
                           "sha256": digest.hexdigest(), "pinned": True}
        return result
    if require_pin:
        return Result(Code.SOLVER_UNPINNED, "PF-03",
                      f"no pin for {exe.name} and --require-pin is set",
                      evidence={"exe": str(exe), "size": size,
                                "sha256": digest.hexdigest()})

    result = Result(Code.OK, "PF-03", "binary present")
    result.evidence = {"exe": str(exe), "size": size, "sha256": digest.hexdigest()}
    pinned = os.environ.get("STRUDS_EXE_SHA256")
    if pinned and pinned.lower() != digest.hexdigest():
        result.warnings.append(f"sha256 differs from pinned {pinned}")
    return result


def check_instance(run_dir: Path, force_unlock: bool = False) -> Result:
    """PF-04. Machine-level single-instance guard."""
    lock = run_dir / ".solver.lock"
    if force_unlock and lock.exists():
        lock.unlink(missing_ok=True)
    if not lock.exists():
        return Result(Code.OK, "PF-04", "no lock held")
    try:
        held = json.loads(lock.read_text(encoding="utf-8"))
        pid = int(held["pid"])
    except (OSError, ValueError, KeyError):
        lock.unlink(missing_ok=True)
        return Result(Code.OK, "PF-04", "stale/unreadable lock removed")

    if _process_start_time(pid) is None:
        lock.unlink(missing_ok=True)
        return Result(Code.OK, "PF-04", f"stale lock from dead pid {pid} removed")

    image = _process_image(pid)
    if image and held.get("exe") and Path(image).name.lower() != Path(held["exe"]).name.lower():
        return Result(Code.OK, "PF-04", f"pid {pid} reused by {image}, lock treated as stale")
    return Result(Code.INSTANCE_BUSY, "PF-04", f"pid {pid} alive holding {held.get('exe')}",
                  evidence={"pid": pid, "exe": image})


def claim_instance(run_dir: Path, exe: Path) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / ".solver.lock").write_text(
        json.dumps({"pid": os.getpid(), "exe": str(exe),
                    "ts": time.time()}), encoding="utf-8")


def check_writable(run_dir: Path) -> Result:
    """PF-07. Atomic-write smoke test in the project directory."""
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(run_dir), prefix=".pf.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as fh:
                fh.write(b"preflight")
                fh.flush()
                os.fsync(fh.fileno())
            final = Path(tmp).with_suffix(".probe")
            os.replace(tmp, final)
            if final.read_bytes() != b"preflight":
                return Result(Code.ACCESS_DENIED, "PF-07", "read-back mismatch")
            final.unlink()
        finally:
            Path(tmp).unlink(missing_ok=True)
    except OSError as exc:
        return Result(Code.ACCESS_DENIED, "PF-07", f"not writable: {exc}")
    return Result(Code.OK, "PF-07", "project dir writable")


def check_spawn(exe: Path, deadline: float = 60.0,
                keep_open: bool = False) -> tuple[Result, int | None]:
    """PF-05/06/08. Launch, reach idle window, tear down, confirm no orphan."""
    if not IS_WINDOWS:
        return Result(Code.OK, "PF-05", "skipped (non-Windows)",
                      warnings=["spawn probe skipped"]), None
    try:
        proc = subprocess.Popen([str(exe)], cwd=str(exe.parent),
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as exc:
        return Result(Code.LAUNCH_FAIL, "PF-05", f"cannot spawn: {exc}"), None

    start = time.monotonic()
    hwnd = None
    while time.monotonic() - start < deadline:
        if proc.poll() is not None:
            code = proc.returncode
            return Result(Code.LAUNCH_FAIL, "PF-05",
                          f"exited during startup with {code}",
                          evidence={"pid": proc.pid, "exit": code}), proc.pid
        hwnd = _visible_window_for(proc.pid)
        if hwnd:
            break
        time.sleep(0.25)

    if not hwnd:
        _kill_tree(proc.pid)
        return Result(Code.UNLICENSED, "PF-06",
                      f"no idle window within {deadline}s (licence or splash hang)",
                      evidence={"pid": proc.pid}), proc.pid

    result = Result(Code.OK, "PF-05", "solver reached idle window")
    result.evidence = {"pid": proc.pid, "hwnd": hwnd,
                       "startup_s": round(time.monotonic() - start, 2)}
    if keep_open:
        return result, proc.pid

    _user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    grace = time.monotonic() + 15
    while time.monotonic() < grace and proc.poll() is None:
        time.sleep(0.1)
    if proc.poll() is None:
        kill_err = _kill_tree(proc.pid, grace=10.0)
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass
        if kill_err:
            result.warnings.append(f"taskkill: {kill_err}")
        result.warnings.append("solver ignored WM_CLOSE; tree-killed")
    # MFC teardown can lag taskkill by seconds; give the pid time to vanish
    # before declaring an orphan. proc.poll() is authoritative for our child;
    # _process_start_time catches surviving grandchildren.
    deadline = time.monotonic() + 15
    while (_process_start_time(proc.pid) is not None
           and time.monotonic() < deadline):
        time.sleep(0.25)
    if _process_start_time(proc.pid) is not None:
        return Result(Code.LAUNCH_FAIL, "PF-08",
                      "orphan survived teardown",
                      evidence={"pid": proc.pid}), proc.pid
    return result, proc.pid


# --------------------------------------------------------------------- run

def run(run_dir: Path, *, exe_override: str | None = None, offline: bool = False,
        keep_open: bool = False, force_unlock: bool = False,
        spawn_deadline: float = 60.0, require_pin: bool = False,
        pin_file: Path | None = None) -> Result:
    run_id = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + os.urandom(2).hex()
    receipt = run_dir / "receipt.json"
    result = Result()

    try:
        exe, searched = resolve_exe(exe_override)
        if exe is None:
            result = Result(Code.NOT_INSTALLED, "PF-01",
                            "solver executable not found in any search root",
                            searched=searched)
            return result

        result = check_binary(exe, pin_file=pin_file, require_pin=require_pin)
        if not result.ok:
            result.searched = searched
            return result

        busy = check_instance(run_dir, force_unlock=force_unlock)
        if not busy.ok:
            return busy

        writable = check_writable(run_dir)
        if not writable.ok:
            return writable

        claim_instance(run_dir, exe)
        if not offline:
            spawned, _ = check_spawn(exe, deadline=spawn_deadline, keep_open=keep_open)
            if not spawned.ok:
                return spawned
            result.warnings.extend(spawned.warnings)
            result.evidence.update(spawned.evidence)
        return result
    except Exception as exc:  # preflight must never raise into the pipeline
        return Result(Code.INTERNAL, "PF-00", f"preflight crashed: {exc!r}")
    finally:
        if result.code is not Code.OK:
            try:
                write_receipt(receipt, result.as_receipt(run_id))
            except OSError:
                pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="STRUDS/STAAD preflight probe")
    ap.add_argument("--run-dir", default="runs/preflight")
    ap.add_argument("--exe")
    ap.add_argument("--offline", action="store_true", help="skip spawn/teardown")
    ap.add_argument("--keep-open", action="store_true")
    ap.add_argument("--force-unlock", action="store_true")
    ap.add_argument("--spawn-deadline", type=float, default=60.0)
    ap.add_argument("--require-pin", action="store_true",
                    help="fail if the solver build is not pinned")
    ap.add_argument("--pin-file", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    res = run(Path(args.run_dir), exe_override=args.exe, offline=args.offline,
              keep_open=args.keep_open, force_unlock=args.force_unlock,
              spawn_deadline=args.spawn_deadline, require_pin=args.require_pin,
              pin_file=args.pin_file)
    if args.json:
        print(json.dumps(res.as_receipt("cli"), indent=2))
    else:
        print(f"{'OK' if res.ok else 'FAIL'} [{int(res.code)}] {res.check}: {res.message}")
        for w in res.warnings:
            print(f"  warn: {w}")
        if not res.ok:
            print(f"  remediation: {REMEDIATION.get(res.code, '')}")
    return int(res.code)


if __name__ == "__main__":
    sys.exit(main())
