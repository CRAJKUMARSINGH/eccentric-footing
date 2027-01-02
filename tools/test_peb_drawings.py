#!/usr/bin/env python3
"""Full drawing-sheet test: every project against the full drawing catalogue.
Run:  python tools/test_peb_drawings.py
Exit: 0 all pass, 1 any failure.
"""
import re
import sys
import traceback

sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent.parent))

from peb.drawing_catalog import CATALOG, CORE, resolve_selection
from peb.drawings import all_sheets
from peb.generator import geometry, loads_kn_per_m, seismic, wind_pressure
from peb.staad_inputs import collect_inputs, load_example

# Full catalogue size; the applicable set per project varies with the gates
# (e.g. the crane runway sheet needs a >= 20 kN crane).
EXPECTED_SHEETS = len(CATALOG)


def _expected_for(m):
    """Number of sheets the 'all' selection resolves to for this project."""
    return len(resolve_selection(m, "all")[0])


def check_project(m):
    errors = []
    warnings = []

    # --- generate ---
    try:
        sheets = all_sheets(m, "all")
    except Exception as exc:
        return [f"all_sheets() raised: {exc}\n{traceback.format_exc()}"], []

    # --- sheet count ---
    expected = _expected_for(m)
    if len(sheets) != expected:
        errors.append(f"Expected {expected} sheets, got {len(sheets)}")
    missing_core = set(CORE) - {s.get("slug") for s in sheets}
    if missing_core:
        errors.append(f"core sheets missing: {sorted(missing_core)}")

    # --- per-sheet ---
    for i, s in enumerate(sheets):
        title = s.get("title", "")
        svg = s.get("svg", "")
        slug = s.get("slug", "")
        tag = f"Sheet {i+1} ({title})"

        if not title:
            errors.append(f"{tag}: missing title")
        if not slug or " " in slug:
            errors.append(f"{tag}: bad slug {slug!r}")
        if not svg.startswith("<svg"):
            errors.append(f"{tag}: SVG does not start with <svg")
        if not svg.rstrip().endswith("</svg>"):
            errors.append(f"{tag}: SVG does not end with </svg>")
        if len(svg) < 400:
            errors.append(f"{tag}: SVG suspiciously small ({len(svg)} bytes)")
        if m.name not in svg:
            warnings.append(f"{tag}: project name not in SVG")
        if "SCREENING" not in svg and "VERIFY" not in svg:
            errors.append(f"{tag}: mandatory screening notice missing")
        for bad in ("Traceback", "AttributeError", "KeyError", "TypeError", "NameError"):
            if bad in svg:
                errors.append(f"{tag}: exception text in SVG: {bad}")
        # Standalone tokens only — a bare `(?:nan|inf)` also trips the
        # substring inside legitimate words like "Reinforcement".
        bad_nums = re.findall(r"\b(?:nan|inf(?:inity)?)\b", svg, re.IGNORECASE)
        if bad_nums:
            errors.append(f"{tag}: NaN/inf in SVG ({len(bad_nums)} occurrences)")
        open_tags = svg.count("<svg")
        close_tags = svg.count("</svg>")
        if open_tags != 1:
            errors.append(f"{tag}: unexpected svg open-tag count {open_tags}")
        if close_tags != 1:
            errors.append(f"{tag}: unexpected svg close-tag count {close_tags}")

    # --- physics sanity ---
    g = geometry(m)
    wp = wind_pressure(m)
    eq = seismic(m)
    ld = loads_kn_per_m(m)

    if g["rise"] <= 0:
        errors.append(f"rise <= 0: {g['rise']}")
    if wp["pz"] <= 0:
        errors.append(f"wind pressure pz <= 0: {wp['pz']}")
    if eq["base_shear_kn"] <= 0:
        errors.append(f"base shear <= 0: {eq['base_shear_kn']}")
    if ld["dead"] <= 0 or ld["live"] <= 0:
        errors.append(f"dead/live load zero or negative: dead={ld['dead']} live={ld['live']}")
    if m.crane.bracket_height >= m.eave_height:
        errors.append(
            f"bracket_height >= eave_height: {m.crane.bracket_height} >= {m.eave_height}"
        )

    return errors, warnings


def main():
    projects = []
    for path in collect_inputs():
        try:
            projects.append(load_example(path))
        except Exception as exc:
            print(f"LOAD ERROR {path}: {exc}")
            sys.exit(1)

    pass_count = 0
    fail_count = 0
    sep = "=" * 70

    print(sep)
    print(f"PEB DRAWING TEST REPORT   {len(projects)} projects × catalogue {EXPECTED_SHEETS}")
    print(sep)

    for m in projects:
        errors, warnings = check_project(m)
        ok = len(errors) == 0
        status = "PASS" if ok else "FAIL"
        print(f"  {status}  {m.name:<32s}  span={m.span:4.0f}m  eave={m.eave_height:4.0f}m"
              f"  crane={m.crane.capacity_kn:5.0f}kN")
        for e in errors:
            print(f"         ERROR : {e}")
        for w in warnings:
            print(f"         WARN  : {w}")
        if ok:
            pass_count += 1
        else:
            fail_count += 1

    print(sep)
    # --- Flask API round-trip test ---
    print("Flask API round-trip …")
    try:
        import app_server
        app = app_server.app
        with app.test_client() as c:
            # check /api/peb/drawings/<name> for first and last project
            for m in (projects[0], projects[-1]):
                r = c.get(f"/api/peb/drawings/{m.name}")
                assert r.status_code == 200, f"HTTP {r.status_code} for {m.name}"
                data = r.get_json()
                expected = _expected_for(m)
                assert data["n_sheets"] == expected, \
                    f"{m.name}: API returned {data['n_sheets']} sheets (expected {expected})"
                for s in data["sheets"]:
                    assert s["svg"].startswith("<svg"), \
                        f"{m.name}/{s['title']}: bad SVG from API"
            # check drawing page serves HTML
            rp = c.get("/peb/drawings")
            assert rp.status_code == 200, f"/peb/drawings returned {rp.status_code}"
            assert b"PEB Detailed Drawings" in rp.data, "/peb/drawings missing page title"
        print("  Flask API: PASS")
    except Exception as exc:
        print(f"  Flask API: FAIL — {exc}")
        fail_count += 1

    print(sep)
    if fail_count == 0:
        print(f"VERDICT: ALL {pass_count} PROJECTS PASS — zero errors detected.")
    else:
        print(f"VERDICT: {fail_count} FAILURE(S) — {pass_count} passed, {fail_count} failed.")
    print(sep)
    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
