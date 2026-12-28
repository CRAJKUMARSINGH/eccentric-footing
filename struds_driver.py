"""Real STRUDS driver for pipeline.py.

Bridges the pipeline Driver protocol onto the repo's existing automation
primitives: ``struds_ui`` (window acquisition, ModalWatcher, settle_reacquire,
handle_mfc_assertion), ``struds_dialogs`` (label-based dismissal) and
``struds_session.SessionLock``.

Phase hooks (``build_model``/``solve``/``postprocess``/``draw``) delegate to
the proven GUI sequences in ``run_struds_pipeline.py`` via
``PHASE_DELEGATION`` (P3) rather than reimplementing them; wire one phase at a
time, live-proven.  A missing delegation target aborts typed + receipted
instead of hanging.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import struds_dialogs as _dialogs
import struds_ui as ui
from pipeline import (
    IntakeInvalid,
    ModelBuildFailed,
    PhaseTimeout,
    SolverGone,
    SolverUnavailable,
)

#: Processes whose dialogs belong to the run (Patch 011 E1).  design.exe is the
#: RCC design module STRUDS spawns for phase 4.
SOLVER_IMAGES = frozenset({"strudwin.exe", "design.exe"})


def _owner_image(hwnd: int) -> str | None:
    """Lower-case image name of the process owning ``hwnd``; None if unknown."""
    try:
        import psutil
        import win32process

        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        return (psutil.Process(pid).name() or "").lower() or None
    except Exception:
        return None


class _Dialog:
    def __init__(self, hwnd: int, kind: str, text: str):
        self.hwnd = hwnd
        self.kind = kind
        self.text = text


def _ezdxf_missing(exc: BaseException) -> bool:
    """True when ``exc`` is ezdxf being absent, not a drafting defect.

    Drafting imports ezdxf lazily, so a missing build surfaces as an
    ImportError at draw() time; that is a *typed hold*, not a failure.
    """
    seen: BaseException | None = exc
    while seen is not None:
        if isinstance(seen, ImportError) and "ezdxf" in str(seen).lower():
            return True
        seen = seen.__cause__ or seen.__context__
    return False


class StrudsWatcher:
    """poll()/dismiss() view over the live dialog list.

    Unlike ``struds_ui.ModalWatcher`` (which answers dialogs on a thread),
    this lets pipeline.py own the abort decision per dialog kind.
    """

    def __init__(self, pid: int | None = None):
        self.pid = pid
        self._seen: set[int] = set()
        self._drained: list[dict] = []

    def poll(self):
        try:
            wins = ui.dialogs()
        except Exception:
            return None
        for hwnd, title, _ in wins:
            if hwnd in self._seen:
                continue
            self._seen.add(hwnd)
            # Patch 011 E1.  A dialog owned by another program is recorded as
            # evidence but is not the solver's: it must not abort the run.
            # An owner that cannot be determined stays in scope (fail closed).
            image = _owner_image(hwnd)
            if image is not None and image not in SOLVER_IMAGES:
                self._drained.append({"hwnd": hwnd, "title": title,
                                      "kind": "foreign", "image": image})
                continue
            # classify() returns a (pattern, labels, action) rule or None; the
            # old code compared that tuple to strings, so every recognised
            # dialog fell through to "unknown" and aborted with DIALOG_HANG.
            if _dialogs.is_assertion(title):
                kind = "mfc_assert"
            elif _dialogs.classify(title) is not None:
                kind = "modal"
            else:
                kind = "unknown"
            self._drained.append({"hwnd": hwnd, "title": title, "kind": kind})
            return _Dialog(hwnd, kind, title)
        return None

    def dismiss(self, dialog: _Dialog) -> None:
        if dialog.kind == "mfc_assert":
            ui.handle_mfc_assertion(dialog.hwnd)
        else:
            _dialogs.handle_dialogs(self.pid)

    def drain(self):
        return list(self._drained)


class StrudsDriver:
    def __init__(self, exe, log=None, project=None, building=None, version=None,
                 sections=None, intake=None):
        self.exe = Path(exe)
        self.log = log or (lambda *_: None)
        self.project = project
        self.building = building
        self.version = version
        self.sections = sections        # (beam_section, column_section) from intake
        self.intake = intake or {}      # raw intake payload (Patch 007 A1.1)
        self.proc: subprocess.Popen | None = None
        self.session = None
        self._rsp = None

    # ---------------------------------------------------------- protocol --
    def launch(self, exe):
        # Patch 011 E5: a machine without the desktop stack gets a typed
        # NOT_INSTALLED receipt here, before anything is spawned.
        if not ui.WINDOWS_AUTOMATION:
            raise SolverUnavailable(
                "desktop automation unavailable on this machine "
                f"({ui._IMPORT_ERROR or 'Windows + pywin32/pywinauto/pyautogui required'})")
        self.proc = subprocess.Popen([str(exe)], cwd=str(exe.parent))
        deadline = time.monotonic() + 60
        hwnd = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise SolverGone(f"solver exited during launch ({self.proc.returncode})")
            hwnd = ui.get_strudwin_main_hwnd(retries=1, log=self.log)
            if hwnd:
                break
            time.sleep(0.5)
        if not hwnd:
            raise SolverGone("solver never reached an idle window")
        self.session = SimpleNamespace(pid=self.proc.pid, hwnd=hwnd,
                                      proc=self.proc)
        return self.session

    def find_window(self, session) -> int:
        hwnd = ui.get_strudwin_main_hwnd(retries=4, log=self.log)
        if not hwnd:
            raise SolverGone("main STRUDS window lost")
        session.hwnd = hwnd
        return hwnd

    def press(self, session, label: str) -> None:
        """Click a dialog button by label (never by coordinates/id)."""
        hwnd = session.hwnd or ui.get_strudwin_main_hwnd(log=self.log)
        if not _dialogs.click_button_by_label(hwnd, label):
            raise SolverGone(f"button {label!r} not found")

    def watcher(self) -> StrudsWatcher:
        return StrudsWatcher(pid=self.proc.pid if self.proc else None)

    def kill(self, session) -> None:
        if self.proc and self.proc.poll() is None:
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                           capture_output=True, timeout=15)
        self.session = None

    def settle_reacquire(self, session):
        hwnd = ui.settle_reacquire(log=self.log)
        if not hwnd:
            raise SolverGone("window never recovered after settle")
        session.hwnd = hwnd
        return session

    def is_alive(self, session) -> bool:
        """Hung-window probe: False when the solver's UI thread is wedged."""
        return not _dialogs.is_hung(getattr(session, "hwnd", None))

    # ------------------------------------------------------------- hooks --
    # P3 (Patch 004): delegate to run_struds_pipeline's proven GUI phases
    # THROUGH rsp.run_phase() so the owner stack's budget + stall handling
    # actually govern (Patch 003 called fn() directly, making the budget
    # line decorative).  Then harvest the artifacts the phase leaves in
    # PROJ into staging.
    # ``fn`` takes no args — the owner phases act on module globals — except
    # phase2_repair, which accepts the (beam, column) section tuple from intake.
    DELEGATIONS = {
        "build_model": {"fn": "phase2_repair", "index": 2,
                        "artifacts": {"model.bld": "BLD"}},
        "solve":       {"fn": "phase3_analyse", "index": 3,
                        "artifacts": {"analysis.esr": "ESR", "analysis.fds": "FDS"}},
        "postprocess": {"fn": "phase4_design", "index": 4,
                        "artifacts": {"design.fds": "FDS"}},   # phase 4 updates FDS
        # "draw" is intentionally absent: drafting runs OFFLINE from
        # harvested artifacts (footing_dxf / drawings / lift_drafting) and
        # never drives the STRUDS GUI.  See StrudsDriver.draw().
    }

    def _rsp_mod(self):
        """Import + configure the owner stack for THIS run's project. Once.

        ``configure`` is an optional hook: the real run_struds_pipeline owns
        it, but a test double may omit it — the delegation must not require it.
        """
        if self._rsp is None:
            import run_struds_pipeline as rsp
            configure = getattr(rsp, "configure", None)
            if callable(configure):
                configure(project=self.project, building=self.building,
                          version=self.version)
            self._rsp = rsp
        return self._rsp

    def _phase_callable(self, rsp, spec):
        fn = getattr(rsp, spec["fn"], None)
        if fn is None:
            raise ModelBuildFailed(f"delegation target {spec['fn']!r} missing")
        if spec["fn"] == "phase2_repair" and self.sections:
            beam, col = self.sections
            return lambda: fn(sections=(beam, col))
        return fn

    def _delegate(self, hook, session, staging: Path, remaining):
        rsp = self._rsp_mod()
        spec = self.DELEGATIONS[hook]
        body = self._phase_callable(rsp, spec)

        # Genuinely read now: rsp.run_phase() does PHASE_TIMEOUTS.get(index)
        # and runs `body` under that budget with stall diagnostics.
        budget = min(rsp.PHASE_TIMEOUTS.get(spec["index"], rsp.PHASE_TIMEOUT_DEFAULT),
                     remaining())
        if budget <= 0:
            raise PhaseTimeout(f"{hook}: no budget remaining")
        rsp.PHASE_TIMEOUTS[spec["index"]] = budget

        sources = {dest: Path(getattr(rsp, var))
                   for dest, var in spec["artifacts"].items()}
        started = time.monotonic()
        status, detail = rsp.run_phase(spec["index"], body, modal_pump=True)
        self.log(f"delegate {hook} -> {spec['fn']} {status} in "
                 f"{time.monotonic() - started:.1f}s")

        if status == "STALL":
            raise PhaseTimeout(f"{hook}: {detail}", detail={"stalled": True})
        if status == "ERROR":
            exc = detail if isinstance(detail, BaseException) else None
            raise ModelBuildFailed(f"{hook}: {spec['fn']} raised {exc!r}") from exc
        if status != "OK":
            raise ModelBuildFailed(f"{hook}: phase reported {status}")

        for dest, src in sources.items():
            if not src.is_file() or src.stat().st_size == 0:
                raise ModelBuildFailed(
                    f"{hook}: {spec['fn']} ran but artifact {src.name} missing/empty")
            shutil.copy2(src, staging / dest)

    def build_model(self, session, target: Path, remaining):
        # pipeline_phases.model_build passes staging/model.bld as `target`;
        # the harvest copies BLD -> that exact path, satisfying its check.
        self._delegate("build_model", session, target.parent, remaining)

    def solve(self, session, staging: Path, remaining):
        self._delegate("solve", session, staging, remaining)

    def postprocess(self, session, staging: Path, remaining):
        self._delegate("postprocess", session, staging, remaining)

    def draw(self, session, staging: Path, remaining):
        """Drafting runs OFFLINE from harvested analysis/design artifacts.

        footing_dxf / drawings / lift_drafting draft from staging inputs
        directly into staging — no STRUDS GUI, no solver seat, so the DRAWINGS
        phase's DXF/SVG/PDF post-condition passes on its own.

        When ezdxf is unavailable this is a *typed hold* (Patch 007 A2.2):
        write ``draft_hold.json`` with the reason and return — never a silent
        skip. The DRAWINGS phase accepts the hold only if intake declared
        drafting optional.
        """
        try:
            import drawings as _drw

            brief = {}
            brief_path = staging / "design_brief.json"
            if brief_path.is_file():
                try:
                    brief = json.loads(brief_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    brief = {}
            # Footing rows: prefer a harvested schedule; empty list is fine —
            # ga_frame_plan + foundation_plan still produce a DXF.
            footing_rows: list = []
            rows_path = staging / "footing_rows.json"
            if rows_path.is_file():
                try:
                    footing_rows = json.loads(rows_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    footing_rows = []

            # write_drawings() emits to <outdir>/07_drawings; the post-condition
            # scans staging top-level, so draft straight into staging instead.
            _drw.ga_frame_plan(brief, staging / "ga_frame_plan.dxf")
            _drw.foundation_plan(brief, footing_rows,
                                 staging / "foundation_plan.dxf")
            ok_row = next((r for r in footing_rows if r.get("ok")), None)
            if ok_row:
                mark = str(ok_row.get("mark") or "1")
                _drw.foundation_section(
                    ok_row, staging / f"foundation_section_{mark}.dxf")
        except Exception as exc:
            if _ezdxf_missing(exc):
                (staging / "draft_hold.json").write_text(
                    json.dumps({"hold": True,
                                "reason": f"ezdxf unavailable: {exc}"}),
                    encoding="utf-8")
                return
            raise ModelBuildFailed(f"offline drafting failed: {exc!r}") from exc


# ------------------------------------------------------------------ lanes --
# Patch 007 A1: make the delegated lane reachable, gated and visible.
#   "fake"      (default) — today's behavior, byte-for-byte
#   "shadow"    — build the delegated driver but still execute with the fake,
#                 logging what the delegated lane WOULD have done
#   "delegated" — the real lane
LANE = os.environ.get("ECC_LANE", "fake")


def driver_from_intake(run_dir, exe, log=None) -> StrudsDriver:
    """Production entry point for the delegated lane (Patch 007 A1.1).

    Resolves the solver, gates it through preflight (pin now mandatory), then
    builds a StrudsDriver from ``run_dir/intake.json``. A missing member
    schedule is IntakeInvalid — the lane never falls back to RAJAT defaults.
    """
    import struds_preflight as pf

    exe_path, searched = pf.resolve_exe(str(exe) if exe else None)
    if exe_path is None:
        raise SolverGone(
            f"PF-01: no solver executable; searched {len(searched)} candidates")
    result = pf.check_binary(exe_path, require_pin=True)
    if not result.ok:
        raise SolverGone(f"PF-03: {result.message}")
    payload = json.loads(
        (Path(run_dir) / "intake.json").read_text(encoding="utf-8"))
    schedule = payload.get("member_schedule") or {}
    beam, col = schedule.get("beam_section"), schedule.get("column_section")
    if not (beam and col):
        raise IntakeInvalid(
            "intake.json lacks member_schedule beam/column sections; "
            "the delegated lane refuses RAJAT defaults")
    return StrudsDriver(exe_path, log=log, project=payload.get("project"),
                        building=payload.get("building"),
                        version=payload.get("version"),
                        sections=(beam, col), intake=payload)


def select_driver(run_dir, exe, log=None):
    """The single production seam (Patch 007 A1.2).

    ``fake`` (default) keeps today's behavior; ``shadow`` builds the delegated
    driver for validation but still returns the fake; ``delegated`` returns the
    real lane.  Greppable: ``grep -rn "StrudsDriver(" --include='*.py' | grep -v tests/``
    must find this module.
    """
    log = log or (lambda *_: None)
    if LANE == "delegated":
        return driver_from_intake(run_dir, exe, log=log)
    from tests.fakes.fake_solver import FakeDriver  # the offline lane's driver
    fake = FakeDriver()
    if LANE == "shadow":
        try:
            drv = driver_from_intake(run_dir, exe, log=log)
            log(f"LANE=shadow: delegated driver would be {drv!r}; "
                f"sections={drv.sections}, hooks={sorted(drv.DELEGATIONS)}")
        except Exception as exc:
            log(f"LANE=shadow: delegated lane would abort: {exc!r}")
    return fake
