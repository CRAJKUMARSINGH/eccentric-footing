"""Resolve the blocked RAJAT 'Maximum percentage error' column dialog.

Compliant with docs/RCC-MEMBER-REVISION.md section 4/5:
  - Never raise the ceiling to pass a rounded display (4.0093% > 4.0% is a fail).
  - If actual > ceiling, resize the group via the shared trial order.
  - If software limit < project ceiling and actual <= ceiling, set limit to the
    ceiling for ONE group only.
Targets the RAJAT design.exe session (PID 9544) exclusively.
"""
from pathlib import Path
import sys, os, time, ctypes

sys.path.insert(0, str(Path.cwd()))
import win32gui as g, win32process as w
import struds_ui as ui
import run_struds_pipeline as p
from tools import preflight, run_state
from struds_session import SessionLock

os.environ["PATH"] = r"C:\STRUDWIN;" + os.environ["PATH"]
preflight.require_live()
RUN_ID = "20261221T065525Z"
run_state.require_open(RUN_ID)

p.win32gui = g
p.win32process = w
p.s = ui

journal = Path("output/runs") / RUN_ID / "column_resolve.log"
out = journal.open("a", buffering=1)
def say(*a):
    line = " ".join(str(x) for x in a)
    print(line)
    out.write(line + "\n")

lock = SessionLock(owner="trae:RAJAT column resolve")
res = lock.acquire()
say(time.ctime(), "lock acquired:", res.get("acquired"), res.get("holder"))

try:
    h = p.find_rcc_window()
    assert h and w.GetWindowThreadProcessId(h)[1] == 9544, (h, "not RAJAT")
    say("RAJAT rcc window", h)

    def dialogs():
        return [(d, t) for d, t, _ in ui.dialogs()
                if t and w.GetWindowThreadProcessId(d)[1] == 9544]

    def c(d, i):
        return g.GetDlgItem(d, i)

    def read(d, i):
        b = ctypes.create_unicode_buffer(512)
        g.SendMessage(c(d, i), 13, 512, ctypes.addressof(b))
        return b.value

    def click(d, i):
        assert g.IsWindowEnabled(c(d, i)), f"ctrl {i} disabled"
        p._click_dialog_button(c(d, i))
        time.sleep(0.4)

    def checked(d, i):
        return g.SendMessage(c(d, i), 240, 0, 0)

    from beam_shear import section_trials

    expected = None
    for _ in range(40):
        ds = [a for a, t in dialogs() if t == "Maximum percentage error"]
        if len(ds) != 1:
            say("no single column-percentage dialog remains:", dialogs())
            break
        d = ds[0]
        assert p.find_rcc_window() == h, "RAJAT window changed"
        dims = int(read(d, 1095)), int(read(d, 1096))
        limit = float(read(d, 1099))
        actual = float(read(d, 1100))
        biax = read(d, 1106)
        say(time.ctime(), "dialog", d, "dims", dims, "limit", limit,
            "actual", actual, "|", biax)

        if limit > 4 or actual <= 0:
            say("limit above ceiling or no actual steel; stopping")
            break
        if limit < 4 and actual <= 4:
            click(d, 1098)                       # change max % for ONE group
            g.SendMessage(c(d, 1099), 12, 0, "4")
            assert float(read(d, 1099)) == 4
            say("set software limit to project ceiling 4% for one group")
        elif actual > 4:
            if expected != dims:
                trials = section_trials(*dims)
            target = next(trials)
            if target[0] > 450 or target[1] > 750:
                say("trial order exhausted at", target, "-> escalate")
                break
            click(d, 1085)                       # Change size (pushbutton)
            for i, v in zip((1095, 1096), target):
                assert g.IsWindowEnabled(c(d, i))
                assert g.SendMessage(c(d, i), 12, 0, str(v))
            now = int(read(d, 1095)), int(read(d, 1096))
            say("after Change size: fields", now, "en(1095,1096)=",
                g.IsWindowEnabled(c(d, 1095)), g.IsWindowEnabled(c(d, 1096)))
            assert now == target, (now, target)
            assert float(read(d, 1099)) <= 4
            say("resized group", dims, "->", target)
            expected = target
        else:
            say("no compliant action for", dims, limit, actual)
            break

        if not g.IsWindow(d):
            say("dialog closed after action")
            break
        click(d, 1030)                           # Redesign
        time.sleep(1.5)
        say("after Redesign: dialog open =", g.IsWindow(d))

    say("remaining RAJAT dialogs:", dialogs())
finally:
    lock.release(force=True)
    say(time.ctime(), "lock released")
    out.close()
