"""Exercise strap schedule integration without writing project outputs."""
import contextlib
import csv
import hashlib
import io
import itertools
import math
from pathlib import Path

import pytest

from scripts import generate_edge_footing_designs as generator


# ---------------------------------------------------------------------------
# Real RAJAT VILLA strap fixtures (tasks 5.1 / 5.2)
#
# The STRAPS map in the module produces 10 straps.  There is NO "FG9 -> FG2"
# strap and NO span > STRAP_SPAN_MAX, so torsion_review is False for every
# real record (the spec's torsion example is covered synthetically in
# test_strap_check_props.py).  Until 2026-12-14 the six corner/edge-source
# straps failed anchorage (shallow pads D = 525-875 mm vs Ld ~ 1081 mm,
# hook-reduced ~724 mm) and the FG8/FG10 straps also failed shear
# (sv = 300 mm > sv_max = 286.5 mm).  Strap-endpoint pads now carry a
# 0.80 m depth floor (STRAP_ANCHOR_D_MIN) and strap_design caps stirrup
# spacing at 0.75·d, so every real strap passes — the expected flag
# pattern below is the REAL computed output, encoded as fixture expectations.
# ---------------------------------------------------------------------------

# (flex_ok, shear_ok, anch_near_ok, anch_far_ok, sd_ok, ok_all)
# All-True since 2026-12-14: strap-endpoint pads carry a 0.80 m depth floor
# (STRAP_ANCHOR_D_MIN, hook development length) and strap_design caps stirrup
# spacing at 0.75·d — anchorage and shear now pass on every RAJAT strap.
EXPECTED_FLAGS = {
    "FG1 → FG4":  (True,  True,  True,  True,  True,  True),
    "FG3 → FG5":  (True,  True,  True,  True,  True,  True),
    "FG4 → FG2":  (True,  True,  True,  True,  True,  True),
    "FG5 → FG2":  (True,  True,  True,  True,  True,  True),
    "FG6 → FG2":  (True,  True,  True,  True,  True,  True),
    "FG7 → FG2":  (True,  True,  True,  True,  True,  True),
    "FG8 → FG6":  (True,  True,  True,  True,  True,  True),
    "FG8 → FG9":  (True,  True,  True,  True,  True,  True),
    "FG10 → FG7": (True,  True,  True,  True,  True,  True),
    "FG10 → FG9": (True,  True,  True,  True,  True,  True),
}

REQUIRED_KEYS = {
    "Ast_req_mm2", "Ast_min_mm2", "flex_ok", "flex_shortfall_mm2",
    "shear_ok", "sv_max_mm", "Ld_mm", "anch_near_ok", "anch_far_ok",
    "anch_hook_note", "ld_ratio", "ld_perm", "sd_ok",
    "torsion_review", "void_warning", "ok_all", "checks_skipped",
}

EXPECTED_CSV_HEADER = [
    "name", "axis", "e_mm", "Mu", "Vu", "b_mm", "D_mm", "d_mm",
    "Ast_req", "Ast_prov", "flex_ok", "shear_ok", "sv_max_mm", "Ld_mm",
    "anch_near_ok", "anch_far_ok", "ld_ratio", "ld_perm", "sd_ok",
    "torsion_review", "void_warning", "ok_all",
]


@pytest.fixture(scope="module")
def rajat_pads():
    """Run design_pad() for every FOOTINGS entry plus FG2 (task 5.1)."""
    pads = []
    with contextlib.redirect_stdout(io.StringIO()):
        for name, l, b, P1, WMx, WMy, pos in generator.FOOTINGS:
            pads.append(generator.design_pad(
                name, l, b, P1, WMx, WMy, pos, generator.STRAPS.get(name, [])))
        n2, l2, b2, P1_2, WMx2, WMy2, mode2 = generator.FG2
        pads.append(generator.design_pad(n2, l2, b2, P1_2, WMx2, WMy2, mode2, []))
    return pads


@pytest.fixture(scope="module")
def rajat_rows(rajat_pads):
    """checked_strap_rows() output for the real RAJAT pad records."""
    return generator.checked_strap_rows(rajat_pads)


@pytest.fixture(scope="module")
def rajat_strap_meta(rajat_pads):
    """Per-strap anchorage pad depths (D_near, D_far) from the FG records."""
    by_name = {p["name"]: p for p in rajat_pads}
    meta = []
    for pad in rajat_pads:
        for s in pad.get("straps", []):
            meta.append({
                "name": f"{pad['name']} → {s['target']}",
                "D_near": pad["D"],
                "D_far": by_name[s["target"]]["D"],
            })
    return meta


def _fixture_row(rajat_rows, rajat_strap_meta, name):
    row = next(r for r in rajat_rows if r["name"] == name)
    meta = next(m for m in rajat_strap_meta if m["name"] == name)
    return row, meta["D_near"], meta["D_far"]


# ---------------------------------------------------------------------------
# Pre-existing tests (kept passing)
# ---------------------------------------------------------------------------

def test_missing_pad_depth_does_not_hide_other_strap_checks(tmp_path):
    strap = generator.strap_design(72, 4, .4) | {"dir": "X", "e": .2, "span": 4}
    pads = [
        {"name": "A", "D": .7, "straps": [
            {**strap, "target": "Missing"}, {**strap, "target": "B"},
        ]},
        {"name": "B", "D": .8},
    ]
    missing, checked = generator.checked_strap_rows(pads)
    assert not missing["ok_all"] and "both pad depths" in missing["check_error"]
    assert checked["name"] == "A → B" and checked["Ld_mm"] > 0
    assert "flex_ok" in checked and "shear_ok" in checked
    html = generator.write_strap_html([missing, checked], tmp_path / "straps.html")
    csv_path = generator.write_strap_csv([missing, checked], tmp_path / "straps.csv")
    assert "Incomplete verification" in html.read_text(encoding="utf-8")
    with csv_path.open(encoding="utf-8", newline="") as handle:
        next(handle)
        rows = list(csv.DictReader(handle))
    assert rows[0]["name"] == "A → Missing" and rows[0]["ok_all"] == "False"
    assert rows[0]["Ld_mm"] == ""  # skipped checks leave cells empty
    assert rows[1]["name"] == checked["name"]
    assert rows[1]["Ast_prov"] and float(rows[1]["Ast_prov"]) > 0


def test_rajat_report_runner_writes_both_strap_schedules(tmp_path, monkeypatch):
    monkeypatch.setattr(generator, "OUT_DIR", tmp_path)
    generator._generate_reports()
    with (tmp_path / "STRAP_BEAM_DESIGN.csv").open(encoding="utf-8", newline="") as handle:
        next(handle)
        rows = list(csv.DictReader(handle))
    html = (tmp_path / "STRAP_BEAM_DESIGN.html").read_text(encoding="utf-8")
    assert len(rows) == sum(len(targets) for targets in generator.STRAPS.values())
    assert all(row["name"] in html for row in rows)
    assert all(row["flex_ok"] and row["shear_ok"] and row["Ld_mm"] for row in rows)
    assert (tmp_path / "FOOTING_DESIGN_SUMMARY.html").is_file()


# ---------------------------------------------------------------------------
# Task 5.2 — example tests on all 10 real RAJAT straps
# ---------------------------------------------------------------------------

def test_all_ten_rajat_straps_have_required_keys_and_real_flag_pattern(rajat_rows):
    assert len(rajat_rows) == 10
    assert {r["name"] for r in rajat_rows} == set(EXPECTED_FLAGS)
    for row in rajat_rows:
        assert REQUIRED_KEYS <= set(row), f"{row['name']} missing keys"
        assert row["checks_skipped"] == []
        assert row["void_warning"] is True
        # Real spans are 3.81 m / 4.0633 m — all below STRAP_SPAN_MAX.
        assert row["torsion_review"] is False
        assert row["Ld_mm"] == pytest.approx(
            (generator.FY / (4.0 * generator.TAU_BD_TENSION)) * 20.0, abs=0.5)
        # ok_all equals the conjunction of the five computed checks.
        expected_ok = all(row[k] for k in (
            "flex_ok", "shear_ok", "anch_near_ok", "anch_far_ok", "sd_ok"))
        assert row["ok_all"] == expected_ok
        # Encode the REAL computed pass/fail pattern (see module docstring).
        flags = (row["flex_ok"], row["shear_ok"], row["anch_near_ok"],
                 row["anch_far_ok"], row["sd_ok"], row["ok_all"])
        assert flags == EXPECTED_FLAGS[row["name"]]


def test_strap_html_and_csv_outputs_match_real_rows(rajat_rows, tmp_path):
    rows = list(rajat_rows)
    html_path = generator.write_strap_html(rows, tmp_path / "STRAP_BEAM_DESIGN.html")
    csv_path = generator.write_strap_csv(rows, tmp_path / "STRAP_BEAM_DESIGN.csv")
    assert html_path == tmp_path / "STRAP_BEAM_DESIGN.html"
    assert csv_path == tmp_path / "STRAP_BEAM_DESIGN.csv"
    assert not list(tmp_path.glob("*.tmp"))  # staged files renamed away

    html = html_path.read_text(encoding="utf-8")
    # Void note (Requirement 6.1); failure banner (Requirement 7.3) is absent
    # now that every real strap passes — verify it still fires on a failure.
    assert "100 mm compressible void" in html
    assert "strap(s) have failing checks" not in html
    bad = dict(rows[0]); bad["flex_ok"] = False; bad["ok_all"] = False
    html_bad = generator.write_strap_html(
        rows + [bad], tmp_path / "STRAP_FAIL.html").read_text(encoding="utf-8")
    assert "strap(s) have failing checks" in html_bad
    for row in rows:
        assert row["name"] in html
    # One header <tr> + one data <tr> per strap.
    assert html.count("<tr>") == 1 + len(rows)

    with csv_path.open(encoding="utf-8", newline="") as handle:
        comment = next(handle)
        assert comment.startswith("#") and "100mm void" in comment
        reader = csv.DictReader(handle)
        assert reader.fieldnames == EXPECTED_CSV_HEADER
        assert len(EXPECTED_CSV_HEADER) == 22
        data = list(reader)
    assert len(data) == len(rows) == 10
    assert {r["name"] for r in data} == set(EXPECTED_FLAGS)
    for record, row in zip(data, rows):
        assert record["name"] == row["name"]
        assert record["ok_all"] == str(row["ok_all"])
        assert record["flex_ok"] == str(row["flex_ok"])
        assert record["torsion_review"] == "False"  # no real span > 6 m


# ---------------------------------------------------------------------------
# Tasks 5.3–5.7 — edge cases on real strap records
# ---------------------------------------------------------------------------

def test_flexure_fails_when_main_steel_reduced(rajat_rows, rajat_strap_meta):
    """5.3 — drop one T20 bar on FG8→FG9 (smallest steel margin)."""
    row, dn, df = _fixture_row(rajat_rows, rajat_strap_meta, "FG8 → FG9")
    a20 = math.pi * (generator.STRAP_BAR * 1000) ** 2 / 4.0  # mm² per T20
    mutated = dict(row)
    mutated["nt"] = row["nt"] - 1
    mutated["aprov"] = mutated["nt"] * a20
    res = generator.strap_check(mutated, dn, df)
    assert res["flex_ok"] is False
    assert res["flex_shortfall_mm2"] > 0
    assert res["ok_all"] is False


def test_shear_fails_when_stirrup_spacing_exceeds_limit(rajat_rows, rajat_strap_meta):
    """5.4 — sv beyond min(0.75 d, 300) fails shear even with demand OK."""
    row, dn, df = _fixture_row(rajat_rows, rajat_strap_meta, "FG4 → FG2")
    sv_max = min(0.75 * row["d"] * 1000.0, 300.0)
    mutated = dict(row)
    mutated["sv"] = int(sv_max) + 10
    res = generator.strap_check(mutated, dn, df)
    assert res["shear_ok"] is False
    assert res["ok_all"] is False


def test_anchorage_hook_note_and_failure_at_shallow_pad(rajat_rows, rajat_strap_meta):
    """5.5 — straight anchorage 1 mm short triggers the hook note.

    Spec deviation (documented): strap_check re-evaluates anchorage with the
    IS 456 Cl 26.2.2 90-degree hook (0.67 x Ld) per Requirement 3.3, so
    anch_near_ok stays True while avail >= 0.67*Ld; it only goes False when
    the hook length is also insufficient.  Both regimes are asserted.
    """
    row, dn, df = _fixture_row(rajat_rows, rajat_strap_meta, "FG1 → FG4")
    Ld = row["Ld_mm"]
    # avail = D*1000 - 50 = Ld - 1  ->  straight fails, hook (0.67*Ld) passes.
    d_shallow = (Ld + 50.0 - 1.0) / 1000.0
    res = generator.strap_check(row, d_shallow, df)
    assert res["anch_hook_note"] is not None
    assert "near pad" in res["anch_hook_note"]
    assert "hook OK" in res["anch_hook_note"]
    assert res["anch_near_ok"] is True   # hook re-evaluation per Req 3.3
    # Hook also short: avail = 0.67*Ld - 1 mm -> anchorage FAILS.  Derive the
    # depth from Ld rather than hard-coding it, so the check tracks the basis
    # (M25/Fe415: tau_bd = 2.24 -> Ld ~ 926 mm, not the old M20 1081 mm).
    d_fail = (0.67 * Ld + 50.0 - 1.0) / 1000.0
    res2 = generator.strap_check(row, d_fail, df)
    assert res2["anch_near_ok"] is False
    assert "hook also insufficient" in res2["anch_hook_note"]
    assert res2["ok_all"] is False


def test_span_depth_fails_just_above_permissible_ratio(rajat_rows, rajat_strap_meta):
    """5.6 — span = ld_perm * d + 0.1 -> sd_ok False."""
    row, dn, df = _fixture_row(rajat_rows, rajat_strap_meta, "FG4 → FG2")
    mt = generator.mod_factor_mt(row["aprov"], row["bw"], row["d"])
    ld_perm = 20.0 * mt
    mutated = dict(row)
    mutated["span"] = ld_perm * row["d"] + 0.1
    res = generator.strap_check(mutated, dn, df)
    assert res["sd_ok"] is False
    assert res["ld_ratio"] > res["ld_perm"]
    assert res["ok_all"] is False
    # Torsion flag is independent of ok_all (Requirement 5.2).
    assert res["torsion_review"] is True  # new span >> 6 m


def test_missing_bw_skips_dependent_checks_but_not_anchorage(rajat_rows, rajat_strap_meta):
    """5.7 — bw=None -> flexure/shear/span-depth SKIP, anchorage still runs."""
    row, dn, df = _fixture_row(rajat_rows, rajat_strap_meta, "FG4 → FG2")
    mutated = dict(row)
    mutated["bw"] = None
    res = generator.strap_check(mutated, dn, df)
    assert res["checks_skipped"] == ["flexure", "shear", "span_depth"]
    assert res["flex_ok"] is None
    assert res["shear_ok"] is None
    assert res["sd_ok"] is None
    assert res["anch_near_ok"] is True and res["anch_far_ok"] is True
    # Skipped checks are excluded from ok_all; the remaining check passes.
    assert res["ok_all"] is True


def test_ok_all_conjunction_all_32_combinations(monkeypatch):
    """5.8 — exhaustive 2^5 sweep of the five check flags.

    Each flag is controlled independently: flex via aprov vs Ast_min,
    shear via sv vs sv_max (tv <= tc so demand always OK), anchorage via
    pad depth D, span-depth via span with mod_factor_mt pinned to 2.0.
    """
    monkeypatch.setattr(generator, "mod_factor_mt", lambda *a, **k: 2.0)
    # anchorage: avail = D*1000-50; Ld=1080.7, hook=724.1
    D_PASS, D_FAIL = 2.0, 0.5      # 1950 mm vs 450 mm available
    combos = list(itertools.product([False, True], repeat=5))
    assert len(combos) == 32
    for flex, shear, an, af, sd_ok in combos:
        sd = {
            "name": "combo", "Mu": 1.0, "bw": 0.4, "d": 0.5,
            "aprov": 2000.0 if flex else 100.0,   # Ast_min ~ 409.6 mm2
            "nt": 7, "tv": 0.0, "tc": 1000.0,     # tv < tc -> demand OK
            "sv": 100 if shear else 400,          # sv_max = 300 mm
            "span": 10.0 if sd_ok else 30.0,      # ld_perm = 40, d = 0.5
        }
        res = generator.strap_check(sd, D_PASS if an else D_FAIL,
                                    D_PASS if af else D_FAIL)
        assert res["checks_skipped"] == []
        # Controls produce the intended individual flags.
        assert res["flex_ok"] is flex
        assert res["shear_ok"] is shear
        assert res["anch_near_ok"] is an
        assert res["anch_far_ok"] is af
        assert res["sd_ok"] is sd_ok
        assert res["ok_all"] == (flex and shear and an and af and sd_ok)


# ---------------------------------------------------------------------------
# Task 5.9 — per-strap exception becomes a check_error row
# (spec deviation: there is no failed_ids list; see tasks.md Notes)
# ---------------------------------------------------------------------------

def test_exception_in_one_strap_does_not_stop_others(rajat_pads, tmp_path, monkeypatch):
    original = generator.strap_check

    def flaky(sd, near, far):
        if sd.get("name") == "FG1 → FG4":
            raise ValueError("injected boom")
        return original(sd, near, far)

    monkeypatch.setattr(generator, "strap_check", flaky)
    rows = generator.checked_strap_rows(rajat_pads)

    assert len(rows) == 10
    bad = next(r for r in rows if r["name"] == "FG1 → FG4")
    assert bad["ok_all"] is False
    assert "boom" in bad["check_error"]
    good = [r for r in rows if r["name"] != "FG1 → FG4"]
    assert all(r.get("check_error") is None for r in good)
    assert all("flex_ok" in r and "shear_ok" in r for r in good)

    html_path = generator.write_strap_html(rows, tmp_path / "STRAP_BEAM_DESIGN.html")
    csv_path = generator.write_strap_csv(rows, tmp_path / "STRAP_BEAM_DESIGN.csv")
    assert html_path.is_file() and csv_path.is_file()
    html = html_path.read_text(encoding="utf-8")
    assert "Incomplete verification" in html
    assert "FG1 → FG4" in html
    with csv_path.open(encoding="utf-8", newline="") as handle:
        next(handle)
        data = {r["name"]: r for r in csv.DictReader(handle)}
    assert data["FG1 → FG4"]["ok_all"] == "False"
    assert data["FG4 → FG2"]["ok_all"] == "True"  # unaffected strap still passes


# ---------------------------------------------------------------------------
# Task 5.10 — integration: _generate_reports() in temp dirs
# ---------------------------------------------------------------------------

def _checksums(directory):
    return {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(directory).iterdir()) if p.is_file()
    }


def test_generate_reports_writes_strap_schedules_and_preserves_footing_outputs(
        tmp_path, monkeypatch):
    run1, run2 = tmp_path / "run1", tmp_path / "run2"
    for out in (run1, run2):
        monkeypatch.setattr(generator, "OUT_DIR", out)
        with contextlib.redirect_stdout(io.StringIO()):
            generator._generate_reports()

    # Strap schedules written by the new writers.
    for out in (run1, run2):
        assert (out / "STRAP_BEAM_DESIGN.html").is_file()
        assert (out / "STRAP_BEAM_DESIGN.csv").is_file()

    c1, c2 = _checksums(run1), _checksums(run2)
    assert c1.keys() == c2.keys()
    footing_names = {n for n in c1
                     if n.startswith("FG") or n in (
                         "FOOTING_DESIGN_SUMMARY.html", "edge_corner_summary.csv")}
    assert footing_names, "expected footing outputs missing"
    # Footing outputs are byte-identical across independent runs.
    for name in footing_names:
        assert c1[name] == c2[name], f"footing output changed: {name}"
    # Strap schedules are also deterministic across runs.
    for name in ("STRAP_BEAM_DESIGN.html", "STRAP_BEAM_DESIGN.csv"):
        assert c1[name] == c2[name]
