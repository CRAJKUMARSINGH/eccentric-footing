from pathlib import Path

import pytest

import app_server
import run_struds_pipeline as desktop

# Every test in this module mocks win32gui/win32process/subprocess; no live GUI.
pytestmark = pytest.mark.offline


def test_empty_staad_export_is_rejected(tmp_path):
    model = tmp_path / "model.std"
    model.write_text("JOINT COORDINATES\nMEMBER INCIDENCES\nSUPPORTS\nFINISH\n")
    assert not desktop.staad_export_has_geometry(model)

    def export(joints, members, supports):
        return (
            "STAAD SPACE\n"
            "JOINT COORDINATES\n"
            + "".join(f"{n} 0 0 0\n" for n in range(1, joints + 1))
            + "MEMBER INCIDENCES\n"
            + "".join(f"{n} {n} {n + 1}\n" for n in range(1, members + 1))
            + "SUPPORTS\n"
            + "".join(f"{n} FIXED\n" for n in range(1, supports + 1))
            + "FINISH\n"
        )

    # A header plus a handful of rows is still not a model.
    model.write_text(export(2, 1, 1))
    assert not desktop.staad_export_has_geometry(model)
    # A populated export (at least the real RAJAT row counts) is accepted.
    model.write_text(export(20, 20, 5))
    assert desktop.staad_export_has_geometry(model)


def test_active_hold_stops_desktop_phases_before_live_execution(monkeypatch):
    monkeypatch.setattr(desktop, "log_event", lambda *args, **kwargs: None)
    # While the hold is active, Design All / Footing New (phases 4-5) are blocked.
    # Selecting only the held phases leaves nothing runnable, so the run exits
    # before any live phase touches the desktop.
    monkeypatch.setattr(desktop, "ISSUE_HOLD", "surveyed plot-line offsets pending")
    # Reach the hold gate on any OS; nothing here touches a real desktop.
    monkeypatch.setattr("platform.system", lambda: "Windows")
    monkeypatch.setattr("tools.preflight.missing_modules", lambda: [])
    monkeypatch.setattr("tools.run_state.require_open",
                        lambda rid: {"agent": "test", "runbook_version": "1"})

    def unexpected(*args):
        pytest.fail("Blocked phase reached the live desktop")

    monkeypatch.setitem(desktop.PHASES, 4, unexpected)
    monkeypatch.setitem(desktop.PHASES, 5, unexpected)
    assert desktop.main(["--phase", "4-5", "--execute"]) == desktop.EXIT_PREFLIGHT_FAIL


def test_released_hold_does_not_block_desktop_phases(monkeypatch, capsys):
    # Hold released: selecting phases 4-5 must clear the gate. Without --execute
    # the offline preflight runs (exit 10 on a clean host) and nothing is
    # reported as blocked.
    monkeypatch.setattr(desktop, "hold_reason", lambda: None)
    assert not desktop.ISSUE_HOLD
    assert desktop.main(["--phase", "4-5"]) in (
        desktop.EXIT_PREFLIGHT_ONLY, desktop.EXIT_PREFLIGHT_FAIL)
    output = capsys.readouterr().out
    assert "Construction issue hold: released" in output
    assert "BLOCKED by the hold" not in output


def test_desktop_stops_after_failed_phase(monkeypatch, tmp_path):
    import struds_session
    from functools import partial
    monkeypatch.setattr(struds_session, "SessionLock",
                        partial(struds_session.SessionLock, path=tmp_path / "desktop.lock"))
    monkeypatch.setattr(desktop, "run_phase", lambda phase, body: (
        "OK" if body() else "INCOMPLETE", None))
    monkeypatch.setattr(desktop, "_state_path", lambda: tmp_path / "state.json")
    monkeypatch.setattr(desktop, "_dump_phase", lambda phase: None)
    monkeypatch.setattr(desktop, "log_event", lambda *args, **kwargs: None)
    monkeypatch.setattr(desktop, "BLD", str(tmp_path / "model.bld"))
    Path(desktop.BLD).write_bytes(b"0" * desktop.MIN_MODEL_SIZE)
    monkeypatch.setattr(desktop, "STRUDS", desktop.BLD)
    monkeypatch.setattr(desktop, "log", lambda message: None)
    monkeypatch.setattr("tools.run_state.require_open",
                        lambda rid: {"agent": "test", "runbook_version": "1"})
    monkeypatch.setitem(desktop.PHASES, 1, lambda: False)

    def unexpected():
        pytest.fail("A later phase ran after a failure")

    monkeypatch.setattr(desktop, "ensure_open", unexpected)
    if any(desktop.importlib.util.find_spec(name) is None for name in (
        "win32gui", "win32process", "pyautogui", "pywinauto"
    )):
        pytest.skip("Windows desktop dependencies are unavailable")
    assert desktop.main(["--phase", "1-3", "--execute"]) == 1


def test_report_console_blocks_unregistered_generation_and_serves_archived_binders(monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "OUT", tmp_path)
    monkeypatch.setattr(app_server, "FOOTING_HOLD", "")
    monkeypatch.setattr(app_server, "_run", lambda script: {"ok": True, "log": "stubbed"})
    archive = tmp_path / "BINDER_A_CALCULATIONS_20261210_1218.pdf"
    archive.write_bytes(b"%PDF-1.7\n")
    client = app_server.app.test_client()

    assert client.get("/").status_code == 200
    assert client.post("/parse", json={"text": 42}).status_code == 400
    for route in ("binder_a", "binder_b", "both"):
        response = client.post(f"/generate/{route}", json={"title": "Test"})
        assert response.status_code == 409
        assert response.json["status"] == "held"
    assert client.get("/status").json["pdfs"] == {archive.name: archive.stat().st_size}
    assert client.get(f"/download/{archive.name}").data == archive.read_bytes()
    assert client.get("/pyproject.toml").status_code == 404
    assert list(tmp_path.iterdir()) == [archive]


def test_footing_report_separates_column_loads_from_footing_totals():
    from parse_footings import DEFAULT_REPORT, parse_report

    footings = parse_report(DEFAULT_REPORT)
    assert set(footings) == {f"FG{number}" for number in range(1, 11)}
    fg1 = footings["FG1"]
    assert (fg1["Pw"], fg1["P_factored"]) == ("462.82", "694.23")
    assert (fg1["P1_working_total"], fg1["Pu1_ultimate_total"]) == ("509.10", "763.65")
    assert (fg1["WMx"], fg1["WMy"]) == ("4.89", "3.88")


def test_revised_project_basis_and_reference_grid():
    client = app_server.app.test_client()
    result = client.get("/project")
    assert result.status_code == 200
    project = result.json
    assert (project["net_sbc_kpa"], project["founding_depth_mm"]) == (250, 750)
    assert project["plot_mm"] == [7620, 15000]
    assert project["grid_mm"] == [7620, 12180]
    assert project["plot_minus_grid_mm"] == [0, 2820]
    assert [node["footing"] for node in project["nodes"] if node["position"] == "Corner"] == [
        "FG1", "FG3",
    ]
    assert project["nodes"][1]["grid_sides"] == ["Front"]
    assert project["reference_pads_deeper_than_founding_level"] == [
        "FG1", "FG2", "FG3", "FG4", "FG5", "FG6", "FG7", "FG9",
    ]
    sample = client.get("/sample-instructions")
    assert sample.status_code == 200
    assert client.post("/parse", json={"text": sample.get_data(as_text=True)}).json["ok"]


def test_collection_download_is_limited_to_published_files(monkeypatch, tmp_path):
    monkeypatch.setattr(app_server, "COLLECTIONS", tmp_path)
    allowed = tmp_path / "STRUDS DXF Print Binder.pdf"
    allowed.write_bytes(b"%PDF-1.7\n")
    (tmp_path / "private.pdf").write_bytes(b"%PDF-1.7\n")
    client = app_server.app.test_client()
    assert client.get("/collections/STRUDS%20DXF%20Print%20Binder.pdf").data == allowed.read_bytes()
    assert client.get("/collections/private.pdf").status_code == 404


def test_drafting_handoff_records_model_coordinates_and_rejects_mixed_floors():
    from io import BytesIO

    pymupdf = pytest.importorskip("pymupdf")
    with pymupdf.open() as drawing:
        drawing.new_page(width=600, height=500)
        pdf = drawing.tobytes()
    statements = """
SCALE 0,500 400,500 4000
NODEORIGIN 100 200
COLUMN C1 100,380 130,420
NODE 1 101 3.2 201
NODE 2 104 3.2 201
NODE 3 104 3.2 204
NODE 4 101 3.2 204
RECTSLAB S1 1 2 3 4
"""
    client = app_server.app.test_client()

    def handoff(text):
        return client.post("/drafting", data={
            "drawing": (BytesIO(pdf), "plan.pdf"),
            "action": "handoff",
            "instructions": text,
        })

    response = handoff(statements)
    assert response.status_code == 200
    assert response.json["coordinate_order"] == ["X", "Z"]
    assert response.json["elevation_y"] == 3.2
    assert response.json["review_state"] == "HOLD" and response.json["applied"] is False
    assert response.json["provenance"]["source"] == "pdf_drafting.geometry_handoff"
    assert response.json["centre_lines"] == response.json["inferred_centre_lines"]
    assert response.json["columns"] == [
        {"mark": "C1", "x_mm": 101150, "y_mm": 201000, "b_mm": 300, "l_mm": 400},
    ]
    assert {tuple(p) for p in response.json["marked_geometry"]["S1"]["points_xz"]} == {
        (101, 201), (104, 201), (104, 204), (101, 204),
    }
    assert response.json["drafting_statements"] == statements
    other_floor = """
NODE 5 101 6.4 201
NODE 6 104 6.4 201
NODE 7 104 6.4 204
NODE 8 101 6.4 204
RECTSLAB S2 5 6 7 8
"""
    response = handoff(statements + other_floor)
    assert response.status_code == 422
    assert "one floor" in response.json["error"]


def test_project_workbook_repeats_ground_and_preserves_override():
    from io import BytesIO

    openpyxl = pytest.importorskip("openpyxl")

    def upload(ground_width, floors):
        workbook = openpyxl.Workbook()
        workbook.active.title = "Ground"
        override = workbook.create_sheet("Override")
        for sheet, width in ((workbook.active, ground_width), (override, 3500)):
            for row in (("Node", "X", "Y", "Z"), (1, 0, 0, 0), (2, width, 0, 0),
                        (3, width, 0, 3000), (4, 0, 0, 3000),
                        ("Slab", "Node1", "Node2", "Node3", "Node4"), ("S1", 3, 1, 4, 2)):
                sheet.append(row)
        upload = BytesIO()
        workbook.save(upload)
        upload.seek(0)
        return app_server.app.test_client().post("/new-project", data={
            "name": "Sandbox", "brief": "Residential frame", "sbc": "15", "sbc_unit": "tf/m2",
            "workbook_unit": "mm", "floors": floors, "workbook": (upload, "floors.xlsx"),
        })

    floors = "Ground,0,Ground\nFirst,3.2,REPEAT\nSecond,6.4,Override"
    before = upload(4000, floors)
    after = upload(4500, floors)
    assert before.status_code == after.status_code == 200
    assert after.json["soil"]["kn_per_m2"] == pytest.approx(147.09975)
    assert before.json["floors"]["First"]["nodes_xyz_m"]["2"] == [4, 3.2, 0]
    assert after.json["floors"]["First"]["nodes_xyz_m"]["2"] == [4.5, 3.2, 0]
    assert after.json["floors"]["First"]["rectangular_slabs"]["S1"] == ["1", "2", "3", "4"]
    assert after.json["floors"]["Second"] == before.json["floors"]["Second"]
    assert upload(4000, floors.replace("Override", "Missing")).status_code == 422
    assert upload(4000, floors.replace("6.4", "3.2")).status_code == 422


def test_footing_dxf_accepts_only_closed_axis_aligned_rectangles():
    from io import BytesIO, StringIO

    ezdxf = pytest.importorskip("ezdxf")
    drawing = ezdxf.new()
    model = drawing.modelspace()
    model.add_lwpolyline([(0, 0), (4000, 0), (4000, 2500), (0, 2500)], close=True)
    model.add_polyline2d([(1900, 1100), (2300, 1100), (2300, 1400), (1900, 1400)], close=True)
    model.add_lwpolyline([(0, 0), (100, 100), (0, 100), (100, 0)], close=True)
    model.add_lwpolyline([(0, 0), (100, 0), (100, 100), (0, 100)])
    stream = StringIO()
    drawing.write(stream)
    client = app_server.app.test_client()
    response = client.post("/calculator/dxf", data={
        "drawing": (BytesIO(stream.getvalue().encode()), "sample.dxf")
    })
    assert response.status_code == 200
    assert [candidate["bounds"] for candidate in response.json["rectangles"]] == [
        [0, 0, 4000, 2500], [1900, 1100, 2300, 1400],
    ]
    invalid = client.post("/calculator/dxf", data={"drawing": (BytesIO(b"bad"), "sample.dxf")})
    assert invalid.status_code == 422


def test_struds_file_open_queues_modal_click_without_focus(monkeypatch, tmp_path):
    from types import SimpleNamespace

    model = tmp_path / "RAJAT.bld"
    calls = []
    # 13 is the folder SysListView32: it shares ctrl-id 1 with the Open
    # button and is enumerated first — the old ctrl(dlg, 1) lookup clicked
    # it and silently did nothing. The fix must pick the Button by class
    # and caption instead.
    classes = {11: "Edit", 12: "Button", 13: "SysListView32"}
    texts = {12: "&Open", 13: ""}
    gui = SimpleNamespace(
        GetClassName=lambda handle: classes.get(handle, ""),
        GetWindowText=lambda handle: texts.get(handle, ""),
        IsWindowVisible=lambda handle: True,
        IsWindowEnabled=lambda handle: True,
        EnumChildWindows=lambda handle, callback, data: [
            callback(c, data) for c in (11, 12, 13)
        ],
        SendMessageTimeout=lambda *args: calls.append(("set", *args)) or 1,
        PostMessage=lambda *args: calls.append(("post", *args)),
    )
    monkeypatch.setattr(desktop, "win32gui", gui, raising=False)
    monkeypatch.setattr(desktop, "BLD", str(model))
    monkeypatch.setattr(desktop, "dump_dialog", lambda *args: None)
    monkeypatch.setattr(desktop, "log", lambda *args: None)
    monkeypatch.setattr(desktop, "ctrl", lambda dialog, control: 12 if control == 1 else 0)

    assert desktop._open_file_dialog(10)
    assert calls == [
        ("set", 11, desktop.WM_SETTEXT, 0, str(model), desktop.SMTO_ABORTIFHUNG, 2000),
        ("post", 12, desktop.BM_CLICK, 0, 0),
    ]

    calls.clear()
    gui.SendMessageTimeout = lambda *args: 0
    assert not desktop._open_file_dialog(10)
    assert not calls


def test_struds_open_waits_when_main_window_is_temporarily_unavailable(monkeypatch):
    titles = iter(["STRUDS 2009", "STRUDS 2009", "", "STRUDS 2009 - RAJAT"])
    monkeypatch.setattr(desktop, "ensure_struds", lambda: True)
    monkeypatch.setattr(desktop, "hwnd", lambda: 10)
    monkeypatch.setattr(desktop, "doc_title", lambda: next(titles))
    monkeypatch.setattr(desktop, "find_dialog", lambda *args: 12)
    monkeypatch.setattr(desktop.time, "sleep", lambda *args: None)
    monkeypatch.setattr(desktop, "log", lambda *args: None)

    def window_unavailable():
        raise RuntimeError("STRUDS hwnd not found")

    monkeypatch.setattr(desktop, "struds_dialogs", window_unavailable)
    assert desktop.phase1_launch()


def test_project_exports_repeated_floor_joints_and_explicit_member(tmp_path):
    from io import BytesIO

    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Base"
    for row in (("Node", "X", "Y", "Z"), (1, 0, 0, 0), (2, 4, 0, 0),
                (3, 4, 0, 3), (4, 0, 0, 3),
                ("Slab", "Node1", "Node2", "Node3", "Node4"), ("S1", 1, 2, 3, 4)):
        sheet.append(row)
    members = book.create_sheet("Members")
    members.append(("Member", "Start Floor", "Start Node", "End Floor", "End Node"))
    members.append(("C1", "Ground", 1, "First", 1))
    supports = book.create_sheet("Supports")
    supports.append(("Floor", "Node", "Type"))
    supports.append(("Ground", 1, "FIXED"))
    loads = book.create_sheet("Joint Loads")
    loads.append(("Case", "Floor", "Node", "FX", "FY", "FZ", "MX", "MY", "MZ"))
    loads.append((1, "First", 1, None, -20, None, None, None, None))
    loads.append((2, "First", 1, None, -5, None, None, None, None))
    combinations = book.create_sheet("Load Combinations")
    combinations.append(("Combination", "Case", "Factor"))
    combinations.append((3, 1, 1.5))
    combinations.append((3, 2, 1.5))
    sections = book.create_sheet("Member Sections")
    sections.append(("Member", "YD mm", "ZD mm"))
    sections.append(("C1", 450, 230))
    thicknesses = book.create_sheet("Slab Thicknesses")
    thicknesses.append(("Floor", "Slab", "Thickness mm"))
    thicknesses.append(("Ground", "S1", 150))
    thicknesses.append(("First", "S1", 175))
    material = book.create_sheet("Material")
    material.append(("E MPa", "Poisson", "Density kN/m3"))
    material.append((22360, .2, 25))
    client = app_server.app.test_client()

    def submit():
        upload = BytesIO()
        book.save(upload)
        upload.seek(0)
        return client.post("/new-project", data={
            "name": "Sandbox", "brief": "Explicit frame members", "sbc": "200",
            "sbc_unit": "kPa", "workbook_unit": "m", "floors": "Ground,0,Base\nFirst,3.2,REPEAT",
            "workbook": (upload, "floors.xlsx"),
        })

    response = submit()
    assert response.status_code == 200, response.json
    result = response.json
    assert result["analysis_ready"] is False
    text = result["staad_geometry_std"]
    assert "5 0 3.2 0" in text
    assert "MEMBER INCIDENCES\n1 1 5\nELEMENT INCIDENCES SHELL\n2 1 2 3 4\n3 5 6 7 8\n" in text
    assert "PERFORM ANALYSIS" not in text
    assert result["analysis_input_missing"] == []
    assert result["staad_analysis_input_std"].endswith(
        "PERFORM ANALYSIS\nPRINT SUPPORT REACTION\nFINISH\n"
    )
    supports.delete_rows(2)
    incomplete = submit()
    assert incomplete.status_code == 200
    assert incomplete.json["staad_analysis_input_std"] is None
    assert incomplete.json["analysis_input_missing"] == ["supports"]
    supports.append(("Ground", 1, "FIXED"))
    assert "MEMBER PROPERTY\n1 PRIS YD 0.45 ZD 0.23\n" in text
    assert "ELEMENT PROPERTY\n2 THICKNESS 0.15\n3 THICKNESS 0.175\n" in text
    assert "CONSTANTS\nE 22360000 ALL\nPOISSON 0.2 ALL\nDENSITY 25 ALL\n" in text
    thicknesses.cell(row=3, column=3, value=0)
    invalid = submit()
    assert invalid.status_code == 422
    assert "Slab Thicknesses row 3" in invalid.json["error"]
    thicknesses.cell(row=3, column=3, value=175)
    assert "SUPPORTS\n1 FIXED\n" in text
    assert "JOINT LOAD\n5 FY -20\n" in text
    assert "LOAD COMBINATION 3\n1 1.5 2 1.5\n" in text
    combinations.cell(row=2, column=2, value=99)
    invalid = submit()
    assert invalid.status_code == 422
    assert "existing primary case" in invalid.json["error"]
    combinations.cell(row=2, column=2, value=1)
    members.cell(row=2, column=5, value=99)
    invalid = submit()
    assert invalid.status_code == 422
    assert "Unknown floor-node pair" in invalid.json["error"]


def test_struds_only_acknowledges_the_known_excel_driver_warning(monkeypatch):
    from types import SimpleNamespace

    captions = {
        10: "design",
        11: ("Database error: Specified driver could not be loaded due to "
             "system error  126 (Driver do Microsoft Excel(*.xls)).\n"),
        12: "OK",
    }
    clicks = []
    open_windows = {10}

    def is_window(handle):
        return handle in open_windows

    def post_message(handle, message, wparam, lparam):
        # Clicking the OK button is what actually closes the dialog.
        clicks.append((handle, message, wparam, lparam))
        if handle == 12:
            open_windows.discard(10)

    gui = SimpleNamespace(
        GetWindowText=captions.__getitem__,
        IsWindow=is_window,
        IsWindowEnabled=lambda handle: True,
        PostMessage=post_message,
    )
    monkeypatch.setattr(desktop, "win32gui", gui, raising=False)
    monkeypatch.setattr(desktop, "ctrl", lambda dialog, id: {65535: 11, 2: 12}.get(id))
    monkeypatch.setattr(desktop, "log", lambda *args: None)

    assert desktop.acknowledge_excel_driver_warning(10)
    assert clicks == [(12, desktop.BM_CLICK, 0, 0)]
    clicks.clear()

    # A dialog left open whose message is not the known driver warning is not
    # acknowledged (matching is on the stable phrases, not the error number).
    open_windows.add(10)
    captions[11] = "Database error: The specified table does not exist.\n"
    assert not desktop.acknowledge_excel_driver_warning(10)

    # ...nor is an unrelated window that happens to own the same control ids.
    captions[11] = ("Database error: Specified driver could not be loaded due to "
                    "system error  126 (Driver do Microsoft Excel(*.xls)).\n")
    captions[10] = "Other application"
    assert not desktop.acknowledge_excel_driver_warning(10)
    assert not clicks


def test_footing_dialog_is_not_a_completed_native_design(monkeypatch):
    from types import SimpleNamespace

    posted = []
    inspected = []
    # phase5_footing snapshots open dialogs once (to record "existing"), then
    # polls in a loop until it sees a new dialog from the same PID.
    # Provide: call 0 → pre-command snapshot; calls 1+ → post-command snapshot
    # (the Footing dialog is now visible).  Using a counter avoids StopIteration
    # when the production loop polls more than twice.
    _call_count = [0]
    _snapshots = [
        [(8, "Old dialog", None)],
        [(8, "Old dialog", None), (9, "Unrelated dialog", None), (10, "Footing", None)],
    ]

    def _dialogs():
        idx = min(_call_count[0], len(_snapshots) - 1)
        _call_count[0] += 1
        return _snapshots[idx]

    # Expire the footing-wait deadline immediately after the first full poll cycle
    # so the loop returns False without sleeping 30 s.
    # Call sequence:
    #   call 1: deadline = monotonic() + 30  → returns _t0 → deadline = _t0 + 30
    #   call 2: while monotonic() < deadline → returns _t0      (enter loop)
    #   call 3: while monotonic() < deadline → returns _t0 + 31 (exit loop)
    _mono_calls = [0]
    _t0 = __import__("time").monotonic()

    def _fast_monotonic():
        _mono_calls[0] += 1
        # Calls 1 and 2 are before/inside the first iteration; call 3 exits.
        return _t0 if _mono_calls[0] <= 2 else _t0 + 31.0

    monkeypatch.setattr(desktop, "rcc_window", lambda timeout=0: 2)
    monkeypatch.setattr(desktop, "s", SimpleNamespace(dialogs=_dialogs), raising=False)
    monkeypatch.setattr(desktop, "win32process", SimpleNamespace(
        GetWindowThreadProcessId=lambda handle: (0, {2: 2, 9: 9, 10: 2}[handle]),
    ), raising=False)
    monkeypatch.setattr(desktop, "win32gui", SimpleNamespace(
        PostMessage=lambda *args: posted.append(args),
    ), raising=False)
    monkeypatch.setattr(desktop, "sep", lambda *args: None)
    monkeypatch.setattr(desktop, "log", lambda *args: None)
    monkeypatch.setattr(desktop, "log_event", lambda *a, **k: None)
    monkeypatch.setattr(desktop, "dump_dialog", lambda handle, _: inspected.append(handle))
    import time as _time_mod
    monkeypatch.setattr(_time_mod, "monotonic", _fast_monotonic)

    assert desktop.phase5_footing() is False
    assert posted == [(2, desktop.WM_COMMAND, desktop.ID_FOOT_NEW, 0)]
    assert inspected == [10]


def test_struds_reads_native_bond_check_values(monkeypatch):
    import sys
    from decimal import Decimal
    from types import SimpleNamespace

    captions = {10: "Bond Check for column bars in tension fails for FG1 ",
                11: "752.188", 12: "560"}
    gui = SimpleNamespace(GetWindowText=captions.__getitem__)
    pywinauto = SimpleNamespace(Desktop=lambda **_: SimpleNamespace(
        window=lambda handle: SimpleNamespace(window_text=lambda: captions[handle])))
    monkeypatch.setitem(sys.modules, "pywinauto", pywinauto)
    monkeypatch.setattr(desktop, "win32gui", gui, raising=False)
    monkeypatch.setattr(desktop, "ctrl", lambda dialog, id: {5607: 10, 5572: 11, 5011: 12}.get(id))

    group, required, available = desktop.read_footing_bond_failure(1)
    assert group == "FG1"
    assert required - available == Decimal("192.188")
    captions[11] = "NaN"
    with pytest.raises(ValueError, match="invalid"):
        desktop.read_footing_bond_failure(1)


def test_staad_batch_requires_completed_reaction_and_checks_benchmark(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from struds import staad_openstaad as staad

    engine = tmp_path / "STAAD" / "SProStaad" / "SProStaad.exe"
    engine.parent.mkdir(parents=True)
    engine.touch()
    monkeypatch.setattr(staad, "STAAD_ROOT", tmp_path)
    model = tmp_path / "cantilever.std"
    original = "STAAD SPACE\nSUPPORTS\n1 FIXED\nFINISH\n"
    model.write_text(original)
    report = """
    SUPPORT REACTIONS -UNIT KN  METER    STRUCTURE TYPE = SPACE
     JOINT LOAD FORCE-X FORCE-Y FORCE-Z MOM-X MOM-Y MOM Z
       1    1     0.00   20.00   0.00   0.00  0.00  0.00
            2*    0.00   30.00   0.00   0.00  0.00  0.00
    ************** END OF LATEST ANALYSIS RESULT **************
    """

    def fake_batch(args, **options):
        copy = Path(args[2])
        assert copy != model and args[1] == "STAAD" and args[3] == "/s"
        copy.with_suffix(".ANL").write_text(report, encoding="ascii")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(staad.subprocess, "run", fake_batch)
    data = staad.run_batch(model, loadcases=(1, 2))
    assert [r["FY"] for r in data["reactions"]] == [20., 30.]
    args = ["--model", str(model), "--batch", "--expect-fy", "1", "1"]
    assert staad.main([*args, "20"]) == 0
    assert staad.main([*args, "21"]) == 3
    assert model.read_text() == original
    with pytest.raises(staad.StaadError, match="No completed"):
        staad.parse_batch_reactions(report.split("END OF LATEST")[0])

    monkeypatch.setattr(staad.subprocess, "run", lambda *a, **kw:
                        SimpleNamespace(returncode=0, stdout="", stderr=""))
    with pytest.raises(staad.StaadError, match="no nonempty .ANL"):
        staad.run_batch(model)
